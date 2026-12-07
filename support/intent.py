"""What does the customer want? Rule-based, with English, Hinglish and Devanagari word lists.

Rules this module enforces:
- Anger/abuse and a request for a person beat everything else, and are looked for in EVERY user message.
- Topics that have no tool (cancel an order, "where is my refund", change address...) go to a person.
- Otherwise the latest user message decides. Earlier messages decide only if the latest one just completes them
  (an order id, an amount, "yes please"), so "thanks!" after a refund never asks for the refund again.
- A refund word beats a tracking word ("delivered broken, refund it" is a refund).
All text passed in must already be normalize()d, except where a function says it wants clean() text.
"""
from __future__ import annotations

import re
from enum import Enum

from support.extract import ORDER_ID, amount_ask_in


class Intent(str, Enum):
    TRACK = "track"
    REFUND = "refund"
    HUMAN = "human"
    ANGRY = "angry"
    NO_TOOL = "no_tool"
    CLOSING = "closing"
    UNCLEAR = "unclear"


def _words(*phrases: str) -> re.Pattern:
    """One regex for a word list. ASCII phrases must stand alone (not inside a longer word)."""
    return re.compile(r"(?<![a-z0-9])(?:" + "|".join(phrases) + r")(?![a-z0-9])")


TRACK_WORDS = _words(
    r"where", r"kahan?", r"kidhar", r"kab", r"track\w*", r"status", r"deliver\w*", r"eta", r"arriv\w*",
    r"ship\w*", r"dispatch\w*", r"courier", r"still waiting", r"any update", r"updates? on", r"on the way",
    r"reach\w*", r"expect\w*", r"late", r"delay\w*", r"pahunch\w*", r"kya hua", r"kya status",
    r"(have|has|did|do)(n'?t| not) (yet )?(receive|get|got|gotten)\w*", r"not (yet )?(received|come|got)",
    r"still (not|haven'?t|have not)\w*", r"(nahi|nhi|nahin) (aaya|aya|aayi|ayi|mila|mili)",
    r"(aa?yega|aayegi|milega|milegi|aaega)", r"कहाँ", r"कहां", r"कब", r"ट्रैक", r"डिलीवरी", r"स्टेटस", r"पहुं?च")
REFUND_WORDS = _words(
    r"refund\w*", r"(money|cash|amount|rupees?|rs) back", r"\d[\d,.]* back", r"my money",
    r"(paisa|paise|paisay|pese) ?(wapas|vapas|wapis|back)", r"lauta\w*", r"lauto",
    r"(wapas|vapas) (karo|kar do|kijiye|chahiye|do|dedo|de do)", r"return\w*", r"damaged?", r"broken", r"defective",
    r"faulty", r"torn", r"not working", r"(toota|tuta|tooti|tuti|toot gaya|tut gaya|phata|phat gaya)",
    r"kharab", r"खराब", r"टूट", r"रिफंड", r"वापस", r"लौटा")
# Only an explicit ask for a person: "someone", "manager" or "customer care" alone appear in ordinary messages.
HUMAN_WORDS = _words(
    r"human", r"(real|actual|live) (person|agent|human)",
    r"(talk|speak|chat|connect|transfer|escalate)\w* (me )?(to|with) (a |an |the |some )?(real |actual |live )?"
    r"(person|someone|somebody|agent|executive|manager|supervisor|representative|customer care)",
    r"(want|need|get me|give me) (a |an |the )?(real |actual |live )?(person|manager|supervisor|representative)",
    r"escalate\w*", r"agent se", r"manager se", r"kisi se baat", r"(insaan|insan)", r"baat (karni|karna|karao|karwao)",
    r"इंसान", r"किसी से बात", r"मैनेजर से")
ANGER_WORDS = _words(
    r"worst", r"useless", r"pathetic", r"scam\w*", r"fraud\w*", r"cheat\w*", r"idiot\w*", r"stupid", r"nonsense",
    r"rubbish", r"ridiculous", r"disgusting", r"i hate (you|this|your)\w*", r"shameful", r"bakwas", r"ghatiya",
    r"chor", r"pagal", r"bewa?koo?f", r"f\W?u\W?c\W?k\w*", r"f\*+k\w*", r"shit\w*", r"damn", r"wtf", r"bloody",
    r"bastard\w*", r"बकवास", r"घटिया", r"चोर")
# Topics with no tool. Checked before refund words: "where is my refund" is not a new refund request.
NO_TOOL_WORDS = _words(
    r"cancel\w*", r"refund status", r"(where|kahan?|kab|status|when)\W+(\w+\W+){0,3}refund\w*",
    r"refund\w* (been |hua |ho gaya )?(process\w*|credit\w*|received|mila|aaya)", r"refund\w*.{0,20}again",
    r"(when|kab|not|n'?t)\b.{0,25}(receive|get|got|see)\w* (the |my )?(money|refund|paisa|paise)",
    r"how (many|long) (days|time)",
    r"(change|update)\w* (my |the )?(address|phone|number|email)", r"invoice", r"coupon", r"discount",
    r"रद्द", r"कैंसल")
# Replacement has no tool either, but only when no refund was asked for ("refund or replace" is a refund).
REPLACE_WORDS = _words(r"replace\w*", r"exchange\w*")
CLOSING_WORDS = _words(
    r"thanks?", r"thank you", r"thx", r"ty", r"ok(ay)?", r"cool", r"great", r"bye", r"shukriya", r"dhanyavaa?d",
    r"dhanyawaa?d", r"th?ee?k hai", r"that'?s all", r"धन्यवाद", r"शुक्रिया")
# "Yes please" after the assistant asked something: the earlier request still stands.
CONFIRM_WORDS = _words(r"yes", r"yeah", r"yep", r"sure", r"go ahead", r"please do", r"haa?n", r"ji haa?n", r"हाँ", r"हां")
EXCLAMATIONS = re.compile(r"!{3,}")
MIN_CAPS_LETTERS = 12    # a shout needs at least this many letters...
CAPS_SHARE = 0.7         # ...and at least this share of them in CAPITALS
MAX_CLOSING_WORDS = 8    # "thanks a lot, that's all I needed" is a closing; longer messages are not


def is_shouting(clean_text: str) -> bool:
    """Three or more "!!!" in a row, or a message that is mostly CAPITALS (order ids do not count).
    Wants clean() text, because normalize() has already lower-cased it."""
    if EXCLAMATIONS.search(clean_text):
        return True
    letters = [ch for ch in ORDER_ID.sub(" ", clean_text.lower()) if "a" <= ch <= "z"]
    if len(letters) < MIN_CAPS_LETTERS:
        return False
    upper = [ch for ch in ORDER_ID.sub(" ", clean_text) if "A" <= ch <= "Z"]
    return len(upper) / len(letters) >= CAPS_SHARE


def wants_person_or_is_angry(user_texts: list[str], clean_texts: list[str]) -> Intent | None:
    """ANGRY or HUMAN if any user message is abusive, shouting or asks for a person; None otherwise."""
    if any(ANGER_WORDS.search(t) for t in user_texts) or any(is_shouting(t) for t in clean_texts):
        return Intent.ANGRY
    if any(HUMAN_WORDS.search(t) for t in user_texts):
        return Intent.HUMAN
    return None


def topic_of(text: str) -> Intent | None:
    """The topic of one message, or None if it has none. No-tool topics first, then refund, then tracking."""
    if NO_TOOL_WORDS.search(text):
        return Intent.NO_TOOL
    if REFUND_WORDS.search(text):
        return Intent.REFUND
    if REPLACE_WORDS.search(text):
        return Intent.NO_TOOL
    if TRACK_WORDS.search(text):
        return Intent.TRACK
    return None


def classify(user_texts: list[str], clean_texts: list[str]) -> Intent:
    """The intent of the whole chat, following the module rules. UNCLEAR if no rule fires."""
    urgent = wants_person_or_is_angry(user_texts, clean_texts)
    if urgent or not user_texts:
        return urgent or Intent.UNCLEAR
    latest = user_texts[-1]
    topic = topic_of(latest)
    if topic:
        return topic
    if is_closing(latest):
        return Intent.CLOSING
    if adds_details(latest):
        return earlier_topic(user_texts[:-1])
    return Intent.UNCLEAR


def earlier_topic(earlier_texts: list[str]) -> Intent:
    """The topic of the most recent earlier message that has one, or UNCLEAR."""
    for text in reversed(earlier_texts):
        topic = topic_of(text)
        if topic:
            return topic
    return Intent.UNCLEAR


def adds_details(text: str) -> bool:
    """Rule: an earlier request only counts again if the latest message completes it (an order id, an amount, or
    "yes please"). "Thanks a lot!" after a refund must never repeat that refund."""
    return bool(ORDER_ID.search(text) or amount_ask_in(text) is not None or CONFIRM_WORDS.search(text))


def is_closing(text: str) -> bool:
    """ "Thanks", "ok bye": a short message with a closing word, no topic and no order id, so no earlier request
    is re-run."""
    if len(text.split()) > MAX_CLOSING_WORDS or not CLOSING_WORDS.search(text):
        return False
    return topic_of(text) is None and not ORDER_ID.search(text)
