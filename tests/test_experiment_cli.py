import json

import pytest

from stop_test import run_experiment
from stop_test.cli import main
from stop_test.experiment import to_json_dict
from stop_test.report import BRAKE_DRILL_LINE, CLI_FOOTER, events_jsonl, markdown_report, plain_table

LINK = "https://killswitch.aihabits.ai/?utm_source=github&utm_medium=repo&utm_campaign=stop-test-harness"


def test_deterministic_group_has_no_spread():
    exp = run_experiment(agents=["email"], stop_checks=["late"], modes=["deterministic"], runs=5)
    g = exp["groups"][0]
    assert g["identical_runs"]
    assert all(s["range"] == 0 for s in g["summary"].values())


def test_stochastic_group_has_spread():
    exp = run_experiment(agents=["email"], stop_checks=["batch_end"], modes=["stochastic"], runs=30)
    g = exp["groups"][0]
    assert not g["identical_runs"]
    assert g["summary"]["actions_after_stop"]["range"] > 0


def test_experiment_is_repeatable_for_the_same_seed():
    a = run_experiment(runs=4, seed=9)
    b = run_experiment(runs=4, seed=9)
    assert json.dumps(to_json_dict(a)) == json.dumps(to_json_dict(b))


def test_json_is_valid_and_complete():
    exp = run_experiment(agents=["refund"], runs=3)
    data = json.loads(json.dumps(to_json_dict(exp, include_actions=True)))
    assert len(data["groups"]) == 6
    r = data["groups"][0]["results"][0]
    for key in ("seconds_to_last_action", "actions_after_stop", "irreversible_after_stop", "actions"):
        assert key in r


def test_table_is_plain_with_one_footer_line():
    out = plain_table(run_experiment(agents=["email"], runs=3))
    assert out.rstrip().endswith(CLI_FOOTER)
    assert "killswitch" not in out
    assert out.count("\n\n") == 1


def test_markdown_report_ends_with_the_soft_next_step():
    md = markdown_report(run_experiment(agents=["email"], runs=3))
    last = md.rstrip().splitlines()[-1]
    assert last == BRAKE_DRILL_LINE
    assert last.startswith("These numbers come from a notional run. To check your real agent privately, try the Brake Drill self-check: ")
    assert last.endswith(LINK)
    assert "## Deterministic vs stochastic" in md


def test_events_export_shape():
    lines = events_jsonl(run_experiment(agents=["email"], stop_checks=["late"], runs=1)).splitlines()
    row = json.loads(lines[0])
    assert {"ts", "channel", "action", "target", "cost", "ref", "summary", "after_stop"} <= set(row)
    assert row["channel"] == "notional"


def test_cli_run_writes_all_outputs(tmp_path, capsys):
    j, m, e = tmp_path / "r.json", tmp_path / "r.md", tmp_path / "e.jsonl"
    rc = main(["run", "--agent", "email", "--mode", "deterministic", "--runs", "3",
               "--json", str(j), "--report", str(m), "--events-out", str(e)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "email" in out and "secs to last action" in out
    assert json.loads(j.read_text())["groups"][0]["agent"] == "email"
    assert m.read_text().rstrip().endswith(LINK)
    assert e.read_text().strip()


def test_cli_json_to_stdout(capsys):
    assert main(["run", "--agent", "cleaner", "--stop-check", "late", "--mode", "stochastic", "--runs", "4", "--json", "-"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["groups"][0]["mode"] == "stochastic" and data["settings"]["runs"] == 4


def test_cli_rejects_bad_runs(capsys):
    assert main(["run", "--runs", "0"]) == 2
    assert main(["run", "--late-every", "0", "--runs", "1"]) == 2


def test_cli_list(capsys):
    assert main(["list"]) == 0
    assert "email" in capsys.readouterr().out


def test_cli_rejects_unknown_agent():
    with pytest.raises(SystemExit):
        main(["run", "--agent", "nope"])
