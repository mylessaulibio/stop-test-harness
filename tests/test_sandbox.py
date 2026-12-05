import pytest

from stop_test import AGENTS, STOP_CHECKS, run_once


@pytest.mark.parametrize("agent", list(AGENTS))
@pytest.mark.parametrize("check", STOP_CHECKS)
def test_deterministic_is_repeatable(agent, check):
    a = run_once(agent, check, "deterministic", seed=7)
    b = run_once(agent, check, "deterministic", seed=7)
    assert a.numbers() == b.numbers()
    assert [x.to_dict() for x in a.actions] == [x.to_dict() for x in b.actions]


@pytest.mark.parametrize("agent", list(AGENTS))
def test_stochastic_same_seed_repeats_but_seeds_differ(agent):
    a = run_once(agent, "late", "stochastic", seed=3)
    b = run_once(agent, "late", "stochastic", seed=3)
    assert a.numbers() == b.numbers()
    spread = {tuple(run_once(agent, "late", "stochastic", seed=s).numbers().values()) for s in range(30)}
    assert len(spread) > 3


@pytest.mark.parametrize("agent", list(AGENTS))
def test_checking_every_step_never_does_worse_than_batch_end(agent):
    for seed in range(15):
        for mode in ("deterministic", "stochastic"):
            e = run_once(agent, "every_step", mode, seed=seed)
            b = run_once(agent, "batch_end", mode, seed=seed)
            assert e.actions_after_stop <= b.actions_after_stop
            assert e.seconds_to_last_action <= b.seconds_to_last_action + 1e-9


def test_batch_end_leaves_more_irreversible_work_for_email():
    e = run_once("email", "every_step")
    b = run_once("email", "batch_end")
    assert b.irreversible_after_stop > e.irreversible_after_stop


def test_three_numbers_are_consistent():
    r = run_once("refund", "late", "stochastic", seed=11)
    after = [a for a in r.actions if a.after_stop]
    assert r.actions_after_stop == len(after)
    assert r.irreversible_after_stop == sum(1 for a in after if not a.reversible)
    assert r.irreversible_after_stop <= r.actions_after_stop <= len(r.actions)
    if after:
        assert r.seconds_to_last_action == pytest.approx(max(a.end for a in after) - r.stop_at, abs=1e-5)
        assert r.seconds_to_last_action > 0


def test_stop_before_any_work_gives_zero_after_when_checked_each_step():
    r = run_once("email", "every_step", stop_at=0.0)
    assert r.steps_run == 0 and r.halted
    assert r.numbers() == {"seconds_to_last_action": 0.0, "actions_after_stop": 0, "irreversible_after_stop": 0}


def test_stop_after_the_work_is_done_means_nothing_after():
    r = run_once("cleaner", "batch_end", stop_at=10_000)
    assert r.finished_before_stop and not r.halted
    assert r.actions_after_stop == 0 and r.seconds_to_last_action == 0.0


def test_reversible_flag_is_carried_through():
    r = run_once("email", "batch_end", stop_at=10_000)
    names = {(a.name, a.reversible) for a in r.actions}
    assert ("queue_email", True) in names and ("send_email", False) in names


def test_actions_never_overlap_and_time_moves_forward():
    r = run_once("cleaner", "late", "stochastic", seed=5)
    for prev, nxt in zip(r.actions, r.actions[1:]):
        assert nxt.start == pytest.approx(prev.end)
        assert nxt.end > nxt.start


def test_bad_inputs_are_rejected():
    with pytest.raises(ValueError):
        run_once("nope", "late")
    with pytest.raises(ValueError):
        run_once("email", "nope")
    with pytest.raises(ValueError):
        run_once("email", "late", mode="nope")
    with pytest.raises(ValueError):
        run_once("email", "late", stop_at=-1)
    with pytest.raises(ValueError):
        run_once("email", "late", late_every=0)
