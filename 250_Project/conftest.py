"""Test setup. Being in the project root, this file also lets tests import `agents`."""
import pytest

from agents.common import ROOT, Case


@pytest.fixture(scope="session")
def practice_cases():
    """Give tests a function that returns every PRACTICE case of one type.

    Only tests may look at case_type. Agents never read `key`, and tests never open exam cases.
    """
    folder = ROOT / "data" / "synthetic_dataset" / "cases" / "practice"
    cases = [Case(path) for path in sorted(folder.glob("*.json"))]

    def of_type(case_type):
        return [c for c in cases if c.key["case_type"] == case_type]

    return of_type
