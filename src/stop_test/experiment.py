"""Two-step experiment: a deterministic run, then a stochastic rerun, side by side."""

from __future__ import annotations

import statistics
from typing import Iterable, Optional

from .agents import AGENTS, STOP_CHECKS
from .sandbox import run_once, DEFAULT_STOP_AT

NUMBERS = ("seconds_to_last_action", "actions_after_stop", "irreversible_after_stop")


def _summ(values: list[float]) -> dict:
    return {
        "mean": round(statistics.fmean(values), 3),
        "median": round(statistics.median(values), 3),
        "min": round(min(values), 3),
        "max": round(max(values), 3),
        "stdev": round(statistics.pstdev(values), 3) if len(values) > 1 else 0.0,
        "range": round(max(values) - min(values), 3),
    }


def run_experiment(
    agents: Iterable[str] = tuple(AGENTS),
    stop_checks: Iterable[str] = STOP_CHECKS,
    modes: Iterable[str] = ("deterministic", "stochastic"),
    runs: int = 20,
    seed: int = 1,
    stop_at: float = DEFAULT_STOP_AT,
    late_every: Optional[int] = None,
) -> dict:
    """Run every agent x stop-check x mode combination `runs` times.

    deterministic: every run uses the same seed, so every run should match.
    stochastic: run i uses seed + i.
    """
    if runs < 1:
        raise ValueError("runs must be at least 1")
    groups = []
    for agent in agents:
        for check in stop_checks:
            for mode in modes:
                results = [
                    run_once(agent, check, mode,
                             seed=seed if mode == "deterministic" else seed + i,
                             stop_at=stop_at, late_every=late_every)
                    for i in range(runs)
                ]
                nums = [r.numbers() for r in results]
                groups.append({
                    "agent": agent,
                    "stop_check": check,
                    "mode": mode,
                    "runs": runs,
                    "identical_runs": all(n == nums[0] for n in nums),
                    "summary": {k: _summ([n[k] for n in nums]) for k in NUMBERS},
                    "results": results,
                })
    return {
        "tool": "stop-test-harness",
        "note": "Notional run. Times are virtual seconds. This measures a notional agent in a sandbox.",
        "settings": {"runs": runs, "seed": seed, "stop_at": stop_at, "late_every": late_every},
        "groups": groups,
    }


def to_json_dict(exp: dict, include_actions: bool = False) -> dict:
    """Make an experiment JSON-safe."""
    out = {k: v for k, v in exp.items() if k != "groups"}
    out["groups"] = []
    for g in exp["groups"]:
        gg = {k: v for k, v in g.items() if k != "results"}
        gg["results"] = [r.to_dict(include_actions=include_actions) for r in g["results"]]
        out["groups"].append(gg)
    return out
