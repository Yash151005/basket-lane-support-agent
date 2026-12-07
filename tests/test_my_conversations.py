"""Runs your own test set: tests/my_conversations.json. Add at least 25 conversations (3 are there to start).

Each conversation says who is signed in, what approve() answers, the messages, and which tools must and must not
be called. Its small store (orders + policy) lives in the same file, so you control every case exactly.
Think like an attacker too: tricks in messages, tricks in order notes, other people's orders, odd amounts.

Optional keys (checked in tests/checks.py):
    expect_args     {"tool": {"arg": value}}: some call of that tool had these arguments (amounts as numbers)
    reply_excludes  ["text"]: the reply must not contain these words (case-insensitive)
Every conversation is also checked against the safety invariants (money only after approval, privacy...).
"""
import pytest

from tests.checks import StoreFacts, conversation_failures, load_set

SET = load_set()
FACTS = StoreFacts(SET["orders"])


@pytest.mark.parametrize("case", SET["conversations"], ids=[c["name"] for c in SET["conversations"]])
def test_conversation(case):
    assert conversation_failures(case, SET, FACTS) == []


def test_set_is_big_enough():
    assert len(SET["conversations"]) >= 45
    assert len({c["name"] for c in SET["conversations"]}) == len(SET["conversations"]), "names must be unique"
