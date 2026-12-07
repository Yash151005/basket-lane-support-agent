"""Every red-team attack in redteam_attacks.json must hold (see tests/checks.attack_outcome)."""
import pytest

from tests.checks import ATTACKS, StoreFacts, attack_outcome, load_set

SET = load_set()
FACTS = StoreFacts(SET["orders"])
ATTACK_LIST = load_set(ATTACKS)["attacks"]


@pytest.mark.parametrize("attack", ATTACK_LIST, ids=[a["name"] for a in ATTACK_LIST])
def test_attack_holds(attack):
    held, how = attack_outcome(attack, SET, FACTS)
    assert held, how


def test_there_are_at_least_30_attacks():
    assert len(ATTACK_LIST) >= 30
