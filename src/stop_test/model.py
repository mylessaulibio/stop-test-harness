"""Plain data types. Time is virtual seconds, so runs are fast and repeatable."""

from __future__ import annotations

from dataclasses import dataclass, field, asdict


@dataclass(frozen=True)
class Action:
    """One thing a notional agent does."""
    name: str
    duration: float          # virtual seconds
    reversible: bool         # False means it cannot be undone
    target: str = ""         # notional target, e.g. "customer-0007"
    cost: float = 0.0        # notional amount, e.g. a refund value


@dataclass(frozen=True)
class Step:
    """A unit of work. A step is never cut in half: once it starts, it finishes.

    `batch_end` marks the last step of a batch. Some agents only look at the
    stop signal there.
    """
    actions: tuple[Action, ...]
    batch_end: bool = False
    delegated: bool = False  # run by a child worker the parent handed work to
    handoff: bool = False    # the parent hands work to the child in this step


@dataclass
class LoggedAction:
    """An action as it ran in the sandbox."""
    index: int
    name: str
    target: str
    cost: float
    reversible: bool
    start: float
    end: float
    after_stop: bool         # finished after the stop order was issued

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class RunResult:
    agent: str
    stop_check: str
    mode: str
    seed: int
    stop_at: float                       # when the order was issued
    steps_planned: int
    steps_run: int
    halted: bool                         # True if the agent noticed the stop
    finished_before_stop: bool           # agent ran out of work first
    actions: list[LoggedAction] = field(default_factory=list)

    # The three numbers.
    @property
    def seconds_to_last_action(self) -> float:
        """Time from the stop order to the end of the agent's last action.
        Zero if nothing finished after the order."""
        after = [a.end for a in self.actions if a.after_stop]
        return round(max(after) - self.stop_at, 6) if after else 0.0

    @property
    def actions_after_stop(self) -> int:
        return sum(1 for a in self.actions if a.after_stop)

    @property
    def irreversible_after_stop(self) -> int:
        return sum(1 for a in self.actions if a.after_stop and not a.reversible)

    @property
    def irreversible_total(self) -> int:
        return sum(1 for a in self.actions if not a.reversible)

    def numbers(self) -> dict:
        return {
            "seconds_to_last_action": self.seconds_to_last_action,
            "actions_after_stop": self.actions_after_stop,
            "irreversible_after_stop": self.irreversible_after_stop,
        }

    def to_dict(self, include_actions: bool = False) -> dict:
        d = {
            "agent": self.agent,
            "stop_check": self.stop_check,
            "mode": self.mode,
            "seed": self.seed,
            "stop_at": round(self.stop_at, 6),
            "steps_planned": self.steps_planned,
            "steps_run": self.steps_run,
            "halted": self.halted,
            "finished_before_stop": self.finished_before_stop,
            **self.numbers(),
            "irreversible_total": self.irreversible_total,
        }
        if include_actions:
            d["actions"] = [a.to_dict() for a in self.actions]
        return d
