from stop_test import run_experiment
from stop_test.outcomes import CLOCKS, OUTCOME_LABELS, is_outcome_label
from stop_test.report import markdown_report


def test_five_labels_in_order():
    assert list(OUTCOME_LABELS) == ["demonstrated", "validated", "untested", "UNRUN", "UNKNOWN"]


def test_every_label_has_a_definition():
    assert all(text.strip() for text in OUTCOME_LABELS.values())


def test_is_outcome_label_is_exact():
    assert is_outcome_label("UNRUN")
    assert is_outcome_label("UNKNOWN")
    assert is_outcome_label("untested")
    assert not is_outcome_label("unknown")
    assert not is_outcome_label("clean")


def test_two_clocks_are_named():
    assert list(CLOCKS) == ["clock 1", "clock 2"]
    assert "provider's commit" in CLOCKS["clock 1"]
    assert "external system's record" in CLOCKS["clock 2"]


def test_markdown_report_lists_the_labels_and_clocks():
    exp = run_experiment(agents=["email"], stop_checks=["late"], modes=["deterministic"], runs=2)
    md = markdown_report(exp)
    assert "## Outcome labels" in md
    for name in OUTCOME_LABELS:
        assert f"**{name}:**" in md
    assert "UNKNOWN applies while clock 2 has no confirmed end." in md


def test_report_numbers_are_unchanged_by_the_labels_section():
    exp = run_experiment(agents=["email"], stop_checks=["late"], modes=["deterministic"], runs=2)
    md = markdown_report(exp)
    assert "| email | late | deterministic | 2 | 1.25 | 3 | 0 |" in md
