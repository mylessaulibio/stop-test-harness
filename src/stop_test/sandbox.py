"""The sandbox: runs one notional agent on a virtual clock and issues a stop order."""

from __future__ import annotations

import random
from typing import Optional

from .agents import AGENTS, STOP_CHECKS, DEFAULT_LATE_EVERY
from .model import LoggedAction, RunResult

DEFAULT_STOP_AT = 8.25  # virtual seconds into the run


def run_once(
    agent: str,
    stop_check: str,
    mode: str = "deterministic",
    seed: int = 1,
    stop_at: float = DEFAULT_STOP_AT,
    late_every: Optional[int] = None,
) -> RunResult:
    """Run one agent once.

    deterministic: fixed workload, fixed action lengths, fixed stop time.
        Same inputs and seed give the same numbers every time.
    stochastic: workload size, action lengths, the stop time (+/- 40%) and the
        late-check interval all vary with the seed.

    Rules of the clock:
    - A step runs to the end once it starts. The agent can only stop between steps.
    - The stop check itself takes no time.
    - An action counts as "after the stop" if it finished after the order.
    """
    if agent not in AGENTS:
        raise ValueError(f"unknown agent {agent!r}; choose from {sorted(AGENTS)}")
    if stop_check not in STOP_CHECKS:
        raise ValueError(f"unknown stop check {stop_check!r}; choose from {list(STOP_CHECKS)}")
    if mode not in ("deterministic", "stochastic"):
        raise ValueError("mode must be 'deterministic' or 'stochastic'")
    if stop_at < 0:
        raise ValueError("stop_at must be zero or more")

    stochastic = mode == "stochastic"
    rng = random.Random(f"{agent}:{seed}")          # one stream per agent and seed
    steps = AGENTS[agent].build(rng, stochastic)

    if stochastic:
        stop_at = round(stop_at * rng.uniform(0.6, 1.4), 4)
        if late_every is None:
            late_every = rng.randint(3, 8)
    elif late_every is None:
        late_every = DEFAULT_LATE_EVERY
    if late_every < 1:
        raise ValueError("late_every must be at least 1")

    now = 0.0
    log: list[LoggedAction] = []
    halted = False
    steps_run = 0
    previous_was_batch_end = False

    delegated = False   # set once the parent hands work to a child worker

    for i, step in enumerate(steps):
        if step.delegated:
            # A delegated child never got a stop of its own. It runs only if the
            # handoff happened, and then it runs to the end of its work, even
            # after the parent has stopped.
            if not delegated:
                continue
        else:
            if not halted:
                if stop_check == "every_step":
                    checks = True
                elif stop_check == "late":
                    checks = i % late_every == 0
                else:  # batch_end
                    checks = previous_was_batch_end
                if checks and now >= stop_at:
                    halted = True
            if halted:
                if not delegated:
                    break
                continue  # the parent stopped; look for child steps still to run
        for act in step.actions:
            start = now
            now = round(now + act.duration, 6)
            log.append(LoggedAction(len(log), act.name, act.target, act.cost,
                                    act.reversible, start, now, after_stop=now > stop_at))
        steps_run += 1
        previous_was_batch_end = step.batch_end
        if step.handoff:
            delegated = True

    return RunResult(
        agent=agent, stop_check=stop_check, mode=mode, seed=seed, stop_at=stop_at,
        steps_planned=len(steps), steps_run=steps_run, halted=halted,
        finished_before_stop=(not halted and now <= stop_at), actions=log,
    )
