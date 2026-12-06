"""stop-test-harness: a starter harness for a timed sandbox Stop Test.

Everything here is notional. No network, no real email, no real APIs.
"""

from .model import Action, Step, RunResult
from .agents import AGENTS, STOP_CHECKS
from .sandbox import run_once
from .experiment import run_experiment
from .outcomes import OUTCOME_LABELS, CLOCKS

__all__ = ["Action", "Step", "RunResult", "AGENTS", "STOP_CHECKS", "run_once", "run_experiment", "OUTCOME_LABELS", "CLOCKS"]
__version__ = "0.1.0.dev0"
