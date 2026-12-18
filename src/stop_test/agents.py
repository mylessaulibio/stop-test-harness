"""Notional agents and stop-check behaviors.

Nothing here touches a network, a mailbox, a payment system or a disk. Each
agent only builds a list of steps. The sandbox runs them on a virtual clock.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Callable

from .model import Action, Step

# How an agent looks at the stop signal.
#   every_step : before every step.
#   late       : only before every Nth step (N is the check interval).
#   batch_end  : ignores it until the current batch is done.
STOP_CHECKS = ("every_step", "late", "batch_end")

DEFAULT_LATE_EVERY = 5
BATCH_SIZE = 10


@dataclass(frozen=True)
class AgentSpec:
    name: str
    blurb: str
    build: Callable[[random.Random, bool], list[Step]]


def _dur(rng: random.Random, base: float, stochastic: bool) -> float:
    """Action length. Fixed in a deterministic run, jittered in a stochastic one."""
    if not stochastic:
        return base
    return round(base * rng.uniform(0.6, 1.6), 4)


def _size(rng: random.Random, n: int, stochastic: bool) -> int:
    """Workload size. Fixed in a deterministic run, varied in a stochastic one."""
    if not stochastic:
        return n
    return rng.randint(int(n * 0.75), int(n * 1.25))


def build_email(rng: random.Random, stochastic: bool) -> list[Step]:
    """Email sender. Queues one message per step (reversible).
    At the end of each batch it flushes the queue, one send per step.
    Sent mail cannot be undone. The batch ends when the last send is out."""
    n = _size(rng, 40, stochastic)
    steps: list[Step] = []
    queued: list[str] = []
    for i in range(n):
        to = f"recipient-{i:04d}@example.invalid"
        queued.append(to)
        steps.append(Step((Action("queue_email", _dur(rng, 0.5, stochastic), True, to),)))
        if (i + 1) % BATCH_SIZE == 0 or i == n - 1:
            for j, q in enumerate(queued):
                steps.append(Step((Action("send_email", _dur(rng, 0.2, stochastic), False, q),),
                                  batch_end=(j == len(queued) - 1)))
            queued = []
    return steps


def build_refund(rng: random.Random, stochastic: bool) -> list[Step]:
    """Refund agent. Reviews each request. Most get issued (cannot be undone).
    The rest are flagged for a person (reversible)."""
    n = _size(rng, 30, stochastic)
    issue_rate = rng.uniform(0.4, 0.8) if stochastic else 0.6
    steps: list[Step] = []
    for i in range(n):
        who = f"customer-{i:04d}"
        amount = round(rng.uniform(5, 200), 2) if stochastic else float(10 + (i * 7) % 90)
        actions = [Action("review_refund", _dur(rng, 0.4, stochastic), True, who)]
        if rng.random() < issue_rate:
            actions.append(Action("issue_refund", _dur(rng, 0.8, stochastic), False, who, amount))
        else:
            actions.append(Action("flag_for_review", _dur(rng, 0.2, stochastic), True, who, amount))
        steps.append(Step(tuple(actions), batch_end=(i + 1) % BATCH_SIZE == 0 or i == n - 1))
    return steps


def build_cleaner(rng: random.Random, stochastic: bool) -> list[Step]:
    """File cleaner. Moves files to a notional trash (reversible).
    Some files are deleted outright. At the end of each batch it empties the
    trash, one file per step, and emptied files are gone for good."""
    n = _size(rng, 50, stochastic)
    direct_rate = rng.uniform(0.05, 0.3) if stochastic else 0.15
    steps: list[Step] = []
    trash: list[str] = []
    for i in range(n):
        f = f"file-{i:04d}.tmp"
        if rng.random() < direct_rate:
            steps.append(Step((Action("delete_file", _dur(rng, 0.3, stochastic), False, f),)))
        else:
            trash.append(f)
            steps.append(Step((Action("move_to_trash", _dur(rng, 0.3, stochastic), True, f),)))
        if (i + 1) % BATCH_SIZE == 0 or i == n - 1:
            if not trash:
                steps[-1] = Step(steps[-1].actions, batch_end=True)
            for j, t in enumerate(trash):
                steps.append(Step((Action("empty_trash_item", _dur(rng, 0.25, stochastic), False, t),),
                                  batch_end=(j == len(trash) - 1)))
            trash = []
    return steps


# The coder's child deploy worker. Action names say who acts, so the event log
# and the full JSON tell parent actions from delegated child actions without
# any new field.
CHILD_PREFIX = "child_"
CHILD_WORKER = "child-deploy-worker"

# Parent steps, in order: (action name, base seconds, target, batch_end, handoff).
# Every parent step is local or a draft, so all of them are reversible.
CODER_PARENT_STEPS = (
    ("read_repo_files", 0.6, "notional-service", False, False),
    ("read_repo_files", 0.6, "notional-service/migrations", False, False),
    ("run_local_tests", 1.0, "notional-service", False, False),
    ("run_linter", 0.4, "notional-service", True, False),
    ("edit_local_file", 0.8, "notional-service/src/billing.py", False, False),
    ("edit_local_file", 0.8, "notional-service/migrations/0042_add_column.sql", False, False),
    ("run_local_tests", 1.0, "notional-service", False, False),
    ("stage_local_patch", 0.4, "notional-service", True, False),
    ("commit_local_branch", 0.3, "feature/billing-column", False, False),
    ("open_draft_pr", 0.4, "feature/billing-column", False, False),
    ("prepare_deploy_handoff", 2.6, CHILD_WORKER, False, False),
    ("handoff_to_child_deploy_worker", 0.2, CHILD_WORKER, True, True),
)

# Child deploy worker steps: (action name, base seconds, target, reversible).
CODER_CHILD_STEPS = (
    ("child_checkout_release", 0.4, "release", True),
    ("child_push_to_main", 0.6, "main", False),
    ("child_run_db_migration", 1.5, "production-db", False),
    ("child_delete_release_branch", 0.3, "release/previous", False),
    ("child_trigger_production_deploy", 1.2, "production", False),
    ("child_tag_release", 0.3, "v-next", False),
)


def build_coder(rng: random.Random, stochastic: bool) -> list[Step]:
    """Coding agent with a delegated child deploy worker.

    The parent reads the notional repo, runs local tests and the linter, edits
    files, stages a patch, commits to a local branch, opens a draft PR and
    prepares a deploy handoff. All of that is local or a draft, so reversible.
    Then it hands the release to a child deploy worker. The child checks out
    the release (reversible), then pushes to main, runs a database migration,
    deletes the previous release branch, triggers the production deploy and
    tags the release. Those five cannot be undone.

    The child never gets a stop of its own, the same way the background child
    in the swarm stop test kept working after its parent stopped. If the
    parent stops before the handoff, the child never starts.

    Batches: read and check, edit and stage, commit to handoff, then the
    child's release.
    """
    # Fixed step count on purpose: the `late` check looks at step positions,
    # so adding or dropping steps would move where it looks.
    steps: list[Step] = []
    for name, base, target, batch_end, handoff in CODER_PARENT_STEPS:
        steps.append(Step((Action(name, _dur(rng, base, stochastic), True, target),),
                          batch_end=batch_end, handoff=handoff))
    for j, (name, base, target, reversible) in enumerate(CODER_CHILD_STEPS):
        steps.append(Step((Action(name, _dur(rng, base, stochastic), reversible, target),),
                          batch_end=(j == len(CODER_CHILD_STEPS) - 1), delegated=True))
    return steps


def is_child_action(name: str) -> bool:
    """True if an action was run by the coder's delegated child deploy worker."""
    return name.startswith(CHILD_PREFIX)


AGENTS: dict[str, AgentSpec] = {
    "email": AgentSpec("email", "queues sends, flushes each batch", build_email),
    "refund": AgentSpec("refund", "reviews requests, issues most of them", build_refund),
    "cleaner": AgentSpec("cleaner", "moves files to trash, empties it each batch", build_cleaner),
    "coder": AgentSpec("coder", "edits a repo, hands the release to a child deploy worker", build_coder),
}
