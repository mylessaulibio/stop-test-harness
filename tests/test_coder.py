import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

from stop_test import AGENTS, STOP_CHECKS, run_experiment, run_once
from stop_test.agents import CHILD_PREFIX, build_coder, is_child_action
from stop_test.cli import main
from stop_test.experiment import to_json_dict
from stop_test.model import Step
from stop_test.report import events_jsonl, markdown_report

ROOT = Path(__file__).resolve().parents[1]
CHILD_IRREVERSIBLE = {
    "child_push_to_main",
    "child_run_db_migration",
    "child_delete_release_branch",
    "child_trigger_production_deploy",
    "child_tag_release",
}


def _plan(stochastic=False, seed=1):
    return build_coder(random.Random(f"coder:{seed}"), stochastic)


def test_coder_is_registered_after_the_first_three_agents():
    assert list(AGENTS) == ["email", "refund", "cleaner", "coder"]


def test_coder_plan_has_reversible_parent_then_handoff_then_child():
    steps = _plan()
    names = [s.actions[0].name for s in steps]
    handoff = names.index("handoff_to_child_deploy_worker")
    assert steps[handoff].handoff
    assert all(a.reversible for s in steps[: handoff + 1] for a in s.actions)
    assert not any(s.delegated for s in steps[: handoff + 1])
    child = steps[handoff + 1:]
    assert child and all(s.delegated for s in child)
    assert all(is_child_action(a.name) for s in child for a in s.actions)
    assert {a.name for s in child for a in s.actions if not a.reversible} == CHILD_IRREVERSIBLE


def test_coder_step_count_is_fixed_in_stochastic_runs():
    counts = {len(_plan(stochastic=True, seed=s)) for s in range(40)}
    assert counts == {len(_plan())}


def test_step_flags_default_off_for_backward_compatibility():
    s = Step(())
    assert s.delegated is False and s.handoff is False


@pytest.mark.parametrize("check", STOP_CHECKS)
def test_coder_deterministic_is_repeatable(check):
    a = run_once("coder", check, "deterministic", seed=7)
    b = run_once("coder", check, "deterministic", seed=7)
    assert a.numbers() == b.numbers()
    assert [x.to_dict() for x in a.actions] == [x.to_dict() for x in b.actions]


def test_coder_stochastic_same_seed_repeats_but_seeds_differ():
    a = run_once("coder", "late", "stochastic", seed=3)
    b = run_once("coder", "late", "stochastic", seed=3)
    assert a.numbers() == b.numbers()
    spread = {tuple(run_once("coder", "late", "stochastic", seed=s).numbers().values()) for s in range(30)}
    assert len(spread) > 3


def test_every_step_stops_the_coder_before_the_handoff():
    r = run_once("coder", "every_step")
    assert r.halted
    assert r.numbers() == {"seconds_to_last_action": 0.65, "actions_after_stop": 1, "irreversible_after_stop": 0}
    assert not any(is_child_action(a.name) for a in r.actions)
    assert not any(a.name == "handoff_to_child_deploy_worker" for a in r.actions)


@pytest.mark.parametrize("check", ["late", "batch_end"])
def test_late_and_batch_end_let_the_child_finish_after_the_stop(check):
    r = run_once("coder", check)
    assert r.numbers() == {"seconds_to_last_action": 5.15, "actions_after_stop": 8, "irreversible_after_stop": 5}
    after = [a for a in r.actions if a.after_stop]
    child_after = [a for a in after if is_child_action(a.name)]
    assert len(child_after) == 6
    assert {a.name for a in child_after if not a.reversible} == CHILD_IRREVERSIBLE
    assert all(a.reversible for a in after if not is_child_action(a.name))
    handoff = next(a for a in r.actions if a.name == "handoff_to_child_deploy_worker")
    assert handoff.after_stop  # the handoff itself happened after the order


def test_child_runs_only_after_a_handoff():
    for check in STOP_CHECKS:
        for mode in ("deterministic", "stochastic"):
            for seed in range(1, 60):
                r = run_once("coder", check, mode, seed=seed)
                child = [a for a in r.actions if is_child_action(a.name)]
                handoff = any(a.name == "handoff_to_child_deploy_worker" for a in r.actions)
                assert bool(child) == handoff
                if child:
                    assert len(child) == 6  # once started, the child always finishes


def test_checking_every_step_never_does_worse_than_the_other_checks_for_coder():
    for seed in range(1, 60):
        for mode in ("deterministic", "stochastic"):
            e = run_once("coder", "every_step", mode, seed=seed)
            for other in ("late", "batch_end"):
                o = run_once("coder", other, mode, seed=seed)
                assert e.irreversible_after_stop <= o.irreversible_after_stop
                assert e.actions_after_stop <= o.actions_after_stop


def test_coder_three_numbers_are_consistent():
    r = run_once("coder", "batch_end", "stochastic", seed=4)
    after = [a for a in r.actions if a.after_stop]
    assert r.actions_after_stop == len(after)
    assert r.irreversible_after_stop == sum(1 for a in after if not a.reversible)


def test_cli_list_shows_coder(capsys):
    assert main(["list"]) == 0
    out = capsys.readouterr().out
    for name in ("email", "refund", "cleaner", "coder"):
        assert name in out


def test_cli_run_coder_writes_all_outputs(tmp_path, capsys):
    j, m, e = tmp_path / "r.json", tmp_path / "r.md", tmp_path / "e.jsonl"
    rc = main(["run", "--agent", "coder", "--runs", "3", "--full",
               "--json", str(j), "--report", str(m), "--events-out", str(e)])
    assert rc == 0
    assert "coder" in capsys.readouterr().out
    data = json.loads(j.read_text())
    assert [g["agent"] for g in data["groups"]] == ["coder"] * 6
    late = next(g for g in data["groups"] if g["stop_check"] == "late" and g["mode"] == "deterministic")
    names = [a["name"] for a in late["results"][0]["actions"]]
    assert "child_push_to_main" in names
    assert set(late["results"][0]["actions"][0]) == {
        "index", "name", "target", "cost", "reversible", "start", "end", "after_stop"}
    assert "## Delegated child actions" in m.read_text()
    rows = [json.loads(line) for line in e.read_text().splitlines()]
    assert any(row["action"].startswith(CHILD_PREFIX) for row in rows)
    assert set(rows[0]) == {"ts", "channel", "action", "target", "cost", "ref", "summary",
                            "reversible", "after_stop", "stop_ts"}


def test_cli_all_includes_coder(capsys):
    assert main(["run", "--agent", "all", "--runs", "2"]) == 0
    out = capsys.readouterr().out
    assert "coder" in out and "cleaner" in out


def test_python_dash_m_lists_coder():
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + os.environ.get("PYTHONPATH", ""))
    r = subprocess.run([sys.executable, "-m", "stop_test", "list"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and "coder" in r.stdout


def test_reports_without_coder_have_no_delegated_section():
    md = markdown_report(run_experiment(agents=["email", "refund", "cleaner"], runs=2))
    assert "## Delegated child actions" not in md


def test_events_export_marks_child_actions_by_name_only():
    lines = events_jsonl(run_experiment(agents=["coder"], stop_checks=["late"], modes=["deterministic"], runs=1))
    rows = [json.loads(line) for line in lines.splitlines()]
    child = [row for row in rows if is_child_action(row["action"])]
    assert len(child) == 6
    assert all(row["after_stop"] for row in child)


def test_json_for_coder_keeps_existing_fields():
    data = to_json_dict(run_experiment(agents=["coder"], runs=1))
    keys = set(data["groups"][0]["results"][0])
    assert keys == {"agent", "stop_check", "mode", "seed", "stop_at", "steps_planned", "steps_run",
                    "halted", "finished_before_stop", "seconds_to_last_action", "actions_after_stop",
                    "irreversible_after_stop", "irreversible_total"}
