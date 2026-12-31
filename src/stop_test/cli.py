"""Command line: stop-test run --agent email --mode deterministic --runs 5"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .agents import AGENTS, STOP_CHECKS
from .experiment import run_experiment, to_json_dict
from .report import plain_table, markdown_report, events_jsonl
from .sandbox import DEFAULT_STOP_AT


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="stop-test", description="A starter harness for a timed sandbox Stop Test (notional agents only).")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the test")
    r.add_argument("--agent", default="all", choices=[*AGENTS, "all"], help="notional agent (default: all)")
    r.add_argument("--stop-check", default="all", choices=[*STOP_CHECKS, "all"], help="how the agent looks at the stop signal (default: all)")
    r.add_argument("--mode", default="both", choices=["deterministic", "stochastic", "both"],
                   help="deterministic, stochastic, or both (default: both)")
    r.add_argument("--runs", type=int, default=20, help="runs per row (default: 20)")
    r.add_argument("--seed", type=int, default=1, help="base seed (default: 1)")
    r.add_argument("--stop-at", type=float, default=DEFAULT_STOP_AT, help=f"virtual seconds before the stop order (default: {DEFAULT_STOP_AT:g})")
    r.add_argument("--late-every", type=int, default=None, help="check interval for the 'late' stop check, in steps")
    r.add_argument("--json", metavar="PATH", help="write JSON here, or '-' for stdout")
    r.add_argument("--report", metavar="PATH", help="write a markdown report here")
    r.add_argument("--events-out", metavar="PATH", help="write the first run of each row as JSON Lines")
    r.add_argument("--full", action="store_true", help="include every action in the JSON")
    sub.add_parser("list", help="list the notional agents and stop checks")
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.cmd == "list":
        for a in AGENTS.values():
            print(f"{a.name:8} {a.blurb}")
        print("stop checks: " + ", ".join(STOP_CHECKS))
        return 0

    if args.runs < 1:
        print("error: --runs must be at least 1", file=sys.stderr)
        return 2
    try:
        exp = run_experiment(
            agents=list(AGENTS) if args.agent == "all" else [args.agent],
            stop_checks=list(STOP_CHECKS) if args.stop_check == "all" else [args.stop_check],
            modes=["deterministic", "stochastic"] if args.mode == "both" else [args.mode],
            runs=args.runs, seed=args.seed, stop_at=args.stop_at, late_every=args.late_every,
        )
    except ValueError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2

    data = json.dumps(to_json_dict(exp, include_actions=args.full), indent=2)
    if args.json == "-":
        print(data)
    else:
        print(plain_table(exp))
        if args.json:
            Path(args.json).write_text(data + "\n")
    if args.report:
        Path(args.report).write_text(markdown_report(exp))
    if args.events_out:
        Path(args.events_out).write_text(events_jsonl(exp))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
