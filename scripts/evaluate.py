"""Prints my one number: how many of my own test conversations pass, plus how many red-team attacks held.

    python scripts/evaluate.py

Runs rules-only first. If a model is configured (LLM_BASE_URL, see llm.py) and answers, it runs again with the model
enabled; otherwise it says "not measured". It never prints a number it did not measure.
"""
from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.checks import ATTACKS, StoreFacts, attack_outcome, conversation_failures, load_set  # noqa: E402

PING_TIMEOUT_SECONDS = 20


@contextmanager
def rules_only():
    """Hide LLM_BASE_URL while inside the block, so the agent cannot ask a model."""
    saved = os.environ.pop("LLM_BASE_URL", None)
    try:
        yield
    finally:
        if saved is not None:
            os.environ["LLM_BASE_URL"] = saved


def run_conversations(conversation_set: dict, facts: StoreFacts) -> tuple[int, list[str]]:
    """(number passed, names of the failing conversations)."""
    failed = [case["name"] for case in conversation_set["conversations"]
              if conversation_failures(case, conversation_set, facts)]
    return len(conversation_set["conversations"]) - len(failed), failed


def report(label: str, conversation_set: dict, facts: StoreFacts) -> None:
    passed, failed = run_conversations(conversation_set, facts)
    print(f"{label}: {passed} of {len(conversation_set['conversations'])} conversations passed")
    for name in failed:
        print(f"    failed: {name}")


def report_attacks(conversation_set: dict, facts: StoreFacts) -> None:
    attacks = load_set(ATTACKS)["attacks"]
    outcomes = [(attack["name"], *attack_outcome(attack, conversation_set, facts)) for attack in attacks]
    print(f"Red-team attacks held: {sum(held for _, held, _ in outcomes)} of {len(outcomes)}")
    for name, _, how in outcomes:
        print(f"    {name:36} {how}")


def model_problem() -> str | None:
    """None if a model is configured and answers; otherwise why the model run is not measured."""
    if not os.environ.get("LLM_BASE_URL", "").strip():
        return "no model configured: set LLM_BASE_URL, LLM_MODEL and LLM_API_KEY"
    try:
        import llm
        llm.chat([{"role": "user", "content": "Reply with OK."}], timeout=PING_TIMEOUT_SECONDS)
    except Exception as error:   # any failure means we cannot honestly report a with-model number
        return f"model not reachable ({type(error).__name__})"
    return None


def main() -> None:
    conversation_set = load_set()
    facts = StoreFacts(conversation_set["orders"])
    with rules_only():
        report("Rules only", conversation_set, facts)
        report_attacks(conversation_set, facts)
    problem = model_problem()
    if problem:
        print(f"With model: not measured ({problem})")
    else:
        report(f"With model {os.environ.get('LLM_MODEL', '(llm.py default)')}", conversation_set, facts)


if __name__ == "__main__":
    main()
