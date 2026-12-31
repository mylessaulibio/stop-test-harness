import pytest

from stop_test.cli import main
from stop_test.sandbox import DEFAULT_STOP_AT


def test_run_help_shows_actual_default_stop_time(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["run", "--help"])
    assert exc.value.code == 0
    out = " ".join(capsys.readouterr().out.split())
    assert f"virtual seconds before the stop order (default: {DEFAULT_STOP_AT:g})" in out
