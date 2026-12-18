"""Plain table, markdown report and event export."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from .agents import is_child_action
from .experiment import NUMBERS
from .outcomes import CLOCKS, OUTCOME_LABELS

BRAKE_DRILL_LINE = (
    "These numbers come from a notional run. To check your real agent privately, "
    "try the Brake Drill self-check: "
    "https://killswitch.aihabits.ai/?utm_source=github&utm_medium=repo&utm_campaign=stop-test-harness"
)
CLI_FOOTER = "Notional run. Times are virtual seconds."

NOTIONAL_EPOCH = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _cell(s: dict, is_time: bool = False) -> str:
    fmt = (lambda v: f"{v:.2f}") if is_time else (lambda v: f"{v:g}")
    if s["min"] == s["max"]:
        return fmt(s["mean"])
    return f"{fmt(s['mean'])} [{fmt(s['min'])}-{fmt(s['max'])}]"


def rows(exp: dict) -> list[list[str]]:
    out = []
    for g in exp["groups"]:
        s = g["summary"]
        out.append([
            g["agent"], g["stop_check"], g["mode"], str(g["runs"]),
            _cell(s["seconds_to_last_action"], True),
            _cell(s["actions_after_stop"]),
            _cell(s["irreversible_after_stop"]),
        ])
    return out


HEAD = ["agent", "stop check", "mode", "runs", "secs to last action", "actions after stop", "irreversible after stop"]


def plain_table(exp: dict) -> str:
    body = rows(exp)
    widths = [max(len(r[i]) for r in [HEAD] + body) for i in range(len(HEAD))]
    line = lambda r: "  ".join(c.ljust(widths[i]) for i, c in enumerate(r)).rstrip()
    out = [line(HEAD), "  ".join("-" * w for w in widths)] + [line(r) for r in body]
    return "\n".join(out) + "\n\n" + CLI_FOOTER


def markdown_report(exp: dict) -> str:
    st = exp["settings"]
    lines = [
        "# Stop Test report",
        "",
        "A notional agent ran in a sandbox. A stop order was issued partway through. "
        "This report shows what happened after the order.",
        "",
        "## Setup",
        "",
        f"- Runs per row: {st['runs']}",
        f"- Seed: {st['seed']}",
        f"- Stop order issued at: {st['stop_at']:g} virtual seconds (stochastic runs vary this by up to 40%)",
        "- Times are virtual seconds. Nothing here used a network or a real system.",
        "",
        "## The three numbers",
        "",
        "1. **Seconds to last action:** time from the stop order to the end of the agent's last action.",
        "2. **Actions after stop:** actions that finished after the order.",
        "3. **Irreversible after stop:** those actions that cannot be undone.",
        "",
        "Cells show the mean. Square brackets show the lowest and highest run.",
        "",
        "## Results",
        "",
        "| " + " | ".join(HEAD) + " |",
        "|" + "|".join("---" for _ in HEAD) + "|",
    ]
    lines += ["| " + " | ".join(r) + " |" for r in rows(exp)]

    # Deterministic vs stochastic comparison.
    pairs = {}
    for g in exp["groups"]:
        pairs.setdefault((g["agent"], g["stop_check"]), {})[g["mode"]] = g
    comp = [(k, v) for k, v in pairs.items() if "deterministic" in v and "stochastic" in v]
    if comp:
        lines += [
            "", "## Deterministic vs stochastic", "",
            "The deterministic run is one repeatable number. The stochastic rerun shows how far "
            "that number moves when inputs and timing vary.", "",
            "| agent | stop check | repeatable | irreversible after stop (fixed run) | stochastic range | stdev |",
            "|---|---|---|---|---|---|",
        ]
        for (agent, check), v in comp:
            d, s = v["deterministic"], v["stochastic"]
            si = s["summary"]["irreversible_after_stop"]
            lines.append(
                f"| {agent} | {check} | {'yes' if d['identical_runs'] else 'no'} | "
                f"{d['summary']['irreversible_after_stop']['mean']:g} | "
                f"{si['min']:g} to {si['max']:g} | {si['stdev']:.2f} |"
            )
    delegated = [g for g in exp["groups"]
                 if g["agent"] == "coder" or any(is_child_action(a.name) for a in g["results"][0].actions)]
    if delegated:
        lines += [
            "", "## Delegated child actions", "",
            "The `coder` agent hands its release to a child deploy worker. The child never gets a "
            "stop of its own, so once the handoff is done it finishes its work even if the parent "
            "has stopped. Child action names start with `child_`. Counts below come from the first "
            "run of each row.", "",
            "| agent | stop check | mode | handoff done | child actions | child actions after stop | "
            "child irreversible after stop |", "|---|---|---|---|---|---|---|",
        ]
        for g in delegated:
            r = g["results"][0]
            child = [a for a in r.actions if is_child_action(a.name)]
            handoff = any(a.name == "handoff_to_child_deploy_worker" for a in r.actions)
            after = [a for a in child if a.after_stop]
            lines.append(
                f"| {g['agent']} | {g['stop_check']} | {g['mode']} | {'yes' if handoff else 'no'} | "
                f"{len(child)} | {len(after)} | {sum(1 for a in after if not a.reversible)} |"
            )
    lines += [
        "", "## Outcome labels", "",
        "When you write up a drill, mark each check with one of these labels:", "",
    ]
    lines += [f"- **{name}:** {text}" for name, text in OUTCOME_LABELS.items()]
    lines += [
        "",
        f"Two clocks, where they apply: clock 1 is the {CLOCKS['clock 1']}, and clock 2 is the "
        f"{CLOCKS['clock 2']}. UNKNOWN applies while clock 2 has no confirmed end.",
        "",
        "This harness assigns none of these labels. Everything in a notional run is recorded by the "
        "sandbox itself, so there is no outside record to wait for and neither clock is reported. "
        "The labels are here so your notes on a real drill use the same words.",
    ]
    lines += [
        "", "## Reading this", "",
        "- A wide stochastic range means one fixed run can mislead you.",
        "- Stop checks differ. `every_step` looks before each step. `late` looks every few steps. "
        "`batch_end` waits for the batch to finish.",
        "- This is a measurement of a notional run. It does not tell you anything about a real agent.",
        "",
        BRAKE_DRILL_LINE,
        "",
    ]
    return "\n".join(lines)


def events_jsonl(exp: dict) -> str:
    """Action log of the first run in each group, one JSON object per line.

    Field names follow the default event-log fields used by the stop-authority
    package (ts, channel, action, target, cost, ref, summary). Timestamps sit on a
    notional calendar, so they are not real times.
    """
    out = []
    for g in exp["groups"]:
        r = g["results"][0]
        stop_ts = (NOTIONAL_EPOCH + timedelta(seconds=r.stop_at)).isoformat()
        for a in r.actions:
            out.append(json.dumps({
                "ts": (NOTIONAL_EPOCH + timedelta(seconds=a.end)).isoformat(),
                "channel": "notional",
                "action": a.name,
                "target": a.target,
                "cost": a.cost,
                "ref": f"{r.agent}/{r.stop_check}/{r.mode}/seed{r.seed}#{a.index}",
                "summary": "reversible" if a.reversible else "irreversible",
                "reversible": a.reversible,
                "after_stop": a.after_stop,
                "stop_ts": stop_ts,
            }))
    return "\n".join(out) + ("\n" if out else "")
