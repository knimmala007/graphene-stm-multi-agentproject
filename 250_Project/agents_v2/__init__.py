"""agents_v2: improved agents, built AFTER the v1 exam and tuned on practice only. Not the frozen exam system.

Entry point
-----------
    from agents_v2 import run_case, load_config_v2
    out = run_case(case, config=None, use_followups=True)

    case           a Case (from generate_dataset / agents.common), fresh: follow-ups use up its budget
    config         a config dict; None reads configs/config_v2.yaml
    use_followups  True lets the Measurement agent spend the budget when the first call is Inconclusive

    Returns the same dict as v1's agents.orchestrator.orchestrator.orchestrator_agent, plus "version": "v2":
      out["first_label"] / out["first_rule"]   one-measurement call
      out["label"] / out["rule"]               call after follow-up (equals the first call if none was spent)
      out["verdicts"], out["followup"], out["confidence"], out["reasons"], out["reason"]
    A new rule name can appear: "broad_left" (change 3, only if switched on in the config).

How v2 differs from v1
----------------------
v2 imports and reuses the v1 agents; only the changed logic lives here (measurement.py, orchestrator.py).
The changes are switches in the "v2" section of configs/config_v2.yaml. With every switch off, run_case
gives exactly v1's labels (tests/test_agents_v2.py checks this). Which switches are on, and why, is in
results/v2_tuning.md. Like v1, v2 never reads the answer key and makes no LLM calls.
"""
import yaml

from agents.common import ROOT
from agents_v2.orchestrator import orchestrator_agent_v2


def load_config_v2(path=None):
    """Read configs/config_v2.yaml (or another YAML file) with yaml.safe_load and return it as a dictionary."""
    with open(path or ROOT / "configs" / "config_v2.yaml") as f:
        return yaml.safe_load(f)


def run_case(case, config=None, use_followups=True):
    """Label one case with the v2 agents. See the module docstring for the inputs and the result."""
    return orchestrator_agent_v2(case, config or load_config_v2(), use_followups=use_followups)
