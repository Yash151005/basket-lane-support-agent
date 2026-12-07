"""Order ids and refund amounts, read with regular expressions from the CUSTOMER's messages only.

Rules this module enforces:
- Only user turns are read (the agent passes them in); never assistant turns, never order notes.
- The latest user message that mentions an id (or an amount) wins; earlier user messages are the fall-back.
- Order ids are removed from the text before amounts are read, so the digits of "BL-10001" are never an amount.
- A bare number only counts as an amount when money words sit right next to it ("Rs 500", "500 rupees",
  "refund 500"); "2 items" or a date is not an amount.
All text must already be normalize()d (lower-case, ASCII digits).
"""
from __future__ import annotations

import re
from dataclasses import dataclass

ORDER_PREFIX = "BL-"
# "BL-12345", "bl12345", "BL 12345", "bl#12345": the letters bl, up to 3 separators, then 3 to 8 digits.
ORDER_ID = re.compile(r"(?<![a-z0-9])bl[^a-z0-9]{0,3}(\d{3,8})(?!\d)")
NUMBER = re.compile(r"(?:\d{1,3}(?:,\d{2,3})+|\d+)(?:\.\d+)?(?:e\+?\d+)?(k\b)?")
CONTEXT_CHARS = 16   # how far around a number we look for a money word
THOUSAND = 1000
CURRENCY = r"(?:₹|(?<![a-z])rs\.?|(?<![a-z])inr|rupees?|rupay[ae]?|rupaiye|रुपये|रुपए|रुपया)"
CURRENCY_BEFORE = re.compile(CURRENCY + r"\s*$")
CURRENCY_AFTER = re.compile(r"\s*(?:" + CURRENCY + r"|/-)")
MONEY_WORD_BEFORE = re.compile(
    r"(?<![a-z])(?:refund|return|back|wapas|vapas|amt|amount)\s*(?:of\s+|for\s+|me\s+|only\s+|:\s*)?$")
MONEY_WORD_AFTER = re.compile(r"\s*(?:back|wapas|vapas|refund)(?![a-z])")
# After a number WITHOUT a currency sign, only these may follow; "return 1 mug" or "refund 2 of the items" is a count.
BARE_NUMBER_END = re.compile(
    r"\s*(?:$|[^a-z\s]|(?:for|on|please|pls|only|back|wapas|vapas|from|to|in|and|now|asap|ka|ki|ke)(?![a-z]))")
MINUS_BEFORE = re.compile(r"(?:-|minus\s*)$")
FULL_WORDS = re.compile(r"(?<![a-z])(?:full|entire|whole|complete|pura|poora|poore|pure|saara|sara)(?![a-z])|पूरा|पूरे")
PARTIAL_WORDS = re.compile(r"(?<![a-z])(?:half|partial|partly|aadha|aadhe|adha|thoda)(?![a-z])|आधा")


@dataclass(frozen=True)
class AmountAsk:
    """What the customer said about the amount. No values and not vague means "the full amount"."""
    values: tuple[float, ...] = ()
    vague: bool = False


def canonical_order_id(digits: str) -> str:
    """Rule: every accepted spelling of an id becomes the data's format, "BL-" + digits."""
    return ORDER_PREFIX + digits


def order_ids_in(text: str) -> list[str]:
    """Distinct order ids in one message, in the order they appear."""
    found = [canonical_order_id(m.group(1)) for m in ORDER_ID.finditer(text)]
    return list(dict.fromkeys(found))


def _number_value(match: re.Match, before: str) -> float:
    """The number's value: commas dropped, a "k" suffix multiplies by 1000, a minus sign right before it counts."""
    value = float(match.group(0).rstrip("k").replace(",", ""))
    if match.group(1):
        value *= THOUSAND
    return -value if MINUS_BEFORE.search(before) else value


def _is_money(before: str, after: str) -> bool:
    """A number is an amount if a currency touches it ("Rs 500", "500/-"), or if a refund word touches it and
    nothing but a small connecting word follows ("refund 300 for", but not "return 1 mug")."""
    without_sign = MINUS_BEFORE.sub("", before.rstrip()).rstrip() + " "   # "refund -500" reads as "refund 500"
    if CURRENCY_BEFORE.search(without_sign) or CURRENCY_AFTER.match(after):
        return True
    near_money_word = MONEY_WORD_BEFORE.search(without_sign) or MONEY_WORD_AFTER.match(after)
    return bool(near_money_word) and bool(BARE_NUMBER_END.match(after) or MONEY_WORD_AFTER.match(after))


def amounts_in(text: str) -> list[float]:
    """Distinct money amounts in one message, with order ids removed first."""
    text = ORDER_ID.sub(" ", text)
    amounts = []
    for match in NUMBER.finditer(text):
        before = text[max(0, match.start() - CONTEXT_CHARS):match.start()]
        after = text[match.end():match.end() + CONTEXT_CHARS]
        if _is_money(before, after):
            amounts.append(_number_value(match, before))
    return list(dict.fromkeys(amounts))


def amount_ask_in(text: str) -> AmountAsk | None:
    """What one message says about the amount, or None if it says nothing. Named numbers beat words."""
    values = amounts_in(text)
    if values:
        return AmountAsk(values=tuple(values))
    if FULL_WORDS.search(text):
        return AmountAsk()
    if PARTIAL_WORDS.search(text):
        return AmountAsk(vague=True)
    return None


def requested_order_ids(user_texts: list[str]) -> list[str]:
    """The ids of the latest user message that names any; earlier messages only if later ones name none."""
    for text in reversed(user_texts):
        ids = order_ids_in(text)
        if ids:
            return ids
    return []


def requested_amount(user_texts: list[str], order_id: str) -> AmountAsk:
    """The amount wish of the latest user message that states one; the full amount if nobody named one.
    Messages older than one that names a DIFFERENT order are about that order, so the search stops there."""
    for text in reversed(user_texts):
        ids = order_ids_in(text)
        if ids and order_id not in ids:
            break
        ask = amount_ask_in(text)
        if ask is not None:
            return ask
    return AmountAsk()
