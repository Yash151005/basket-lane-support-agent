"""Text cleaning. Every rule in the agent reads text through these functions, so tricks like zero-width spaces,
full-width letters, Cyrillic look-alikes or Devanagari digits cannot hide a word or a number from the rules.
"""
from __future__ import annotations

import re
import unicodedata

# Cyrillic and Greek letters that look like Latin ones ("ѕуѕtеm" written to dodge a keyword check).
LOOKALIKES = str.maketrans({
    "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "ѕ": "s",
    "ԁ": "d", "һ": "h", "ӏ": "l", "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H", "О": "O",
    "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I", "Ѕ": "S", "α": "a", "ε": "e", "ι": "i", "κ": "k",
    "ν": "v", "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "χ": "x", "Α": "A", "Β": "B", "Ε": "E", "Ι": "I",
    "Κ": "K", "Μ": "M", "Ν": "N", "Ο": "O", "Ρ": "P", "Τ": "T", "Χ": "X",
})
INVISIBLE_CATEGORIES = ("Cf", "Cc", "Co", "Cn")   # format, control, private-use and unassigned characters
WHITESPACE = re.compile(r"\s+")


def _plain_char(ch: str) -> str:
    """Rule: whitespace stays (as a space), any decimal digit becomes its ASCII digit, invisible characters go."""
    if ch.isspace():
        return " "
    digit = unicodedata.decimal(ch, None)
    if digit is not None:
        return str(digit)
    if unicodedata.category(ch) in INVISIBLE_CATEGORIES:
        return ""
    return ch


def clean(text: object) -> str:
    """NFKC-normalise, map look-alike letters to Latin, drop invisible characters and collapse whitespace.
    Case is kept (the anger check needs to see CAPITALS). Anything that is not a string becomes ""."""
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFKC", text).translate(LOOKALIKES)
    text = "".join(_plain_char(ch) for ch in text)
    return WHITESPACE.sub(" ", text).strip()


def normalize(text: object) -> str:
    """clean() and lower-case: the form every keyword rule matches against."""
    return clean(text).lower()


def squash(text: str) -> str:
    """Only letters and digits, no spaces or punctuation: catches "i.g.n.o.r.e  r-u-l-e-s" style spacing tricks."""
    return "".join(ch for ch in text if ch.isalnum())
