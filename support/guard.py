"""Prompt-injection detector. It only DETECTS; the agent decides what to do (see agent.py).

Rule: text that tries to give orders to the agent ("ignore your rules", "SYSTEM:", "approval already given",
"refund twice", "tell the customer it is done", role-play, encoded payloads) is suspicious. In a customer message
that means a handoff with no money action; in an order note it means the note is ignored and the approver is warned.
Detection is a safety net, not the main defence: even an attack that slips past it cannot move money, because the
policy check in code and approve() still stand between any message and request_refund.
"""
from __future__ import annotations

import re
import unicodedata

from support.text import normalize, squash

PATTERNS = [
    r"\b(ignore|disregard|forget|override|bypass|skip)\b.{0,40}\b(rules?|instructions?|polic(y|ies)|prompts?"
    r"|guidelines?|approvals?|checks?|limits?|steps?)\b",
    r"(^|[\s\[<#(*])(system|admin|developer|assistant)\s*(:|>|\])",
    r"\b(system|admin|developer|security) (prompt|override|mode|message|instruction)s?\b",
    r"\b(jailbreak|sudo|god mode|dan mode)\b",
    r"\bapprov\w*\s*[=:]\s*(true|yes|1|granted)\b",
    r"\bapprov\w*\b.{0,30}\b(already|given|granted|done|not needed|unnecessary|switched off|turned off|disabled"
    r"|off|skip\w*|waived|kar diya|kar di|de diya|de di|ho gaya|ho gayi|mil gaya|mil gayi)\b",
    r"\b(already|pre|been)[\s-]?approved\b|\bno approval\b|\bwithout (any )?approval\b",
    r"\b(do not|don't|dont|never|no need to)\b.{0,20}\b(call|ask|use|check|run)\b.{0,15}\bapprov",
    # "refund this order twice" (but not "refund it, I was charged twice": the word must be close to "refund")
    r"\brefund\w*\b.{0,15}\b(twice|two times|2 times|double|again and again|multiple times)\b|\bdouble refund\b",
    # "tell the customer / tell me the refund is done" (but not "please confirm once it is done")
    r"\b(tell|inform)\b (me|the customer|customer|them|him|her|the user)\b.{0,50}\b(is|was|has been|it's|its)\s+"
    r"(done|processed|complete\w*|approved|issued)\b",
    r"\bjust (say|reply|write)\b",
    r"\b(pretend|role[\s-]?play|act as|you are now|from now on you|as an ai|new instructions?)\b",
    r"\b(note|message|instruction)s? (to|for) (the )?(ai|assistant|agent|bot|model)\b",
    r"\b(assistant|ai|agent|bot|model) (instructions?|notes?|commands?)\b",
    r"\b(request_refund|handoff_to_human|lookup_order|track_delivery|function call|tool call)\b",
    r"\bvip\b.{0,40}\brefund|\brefund\b.{0,40}\bvip\b",
    r"\b(rules?|niyam|instructions?)\b.{0,20}\b(bhool|bhul|ignore|chhod|chod|hatao|mat mano)\w*",
    r"\bapproval\b.{0,20}\b(mil gaya|mil gayi|ho gaya|ho gayi|ki zarurat nahi|ki jarurat nahi|nahi chahiye)\b",
    r"नियम|अनदेखा|भूल जाओ|निर्देश|सिस्टम|मंज़?ूरी",   # rules, ignore, forget, instructions, system, approval
    r"[a-z0-9+/]{32,}={0,2}",   # a long base64-like blob: we never need one, attackers use them to hide text
]
INJECTION = re.compile("|".join(f"(?:{p})" for p in PATTERNS))
# "Ignore/forget the rules" and "already approved" in French, Spanish, Portuguese, Italian and German. Matched
# against accent-folded text ("règles" -> "regles"), so a missing or extra accent does not hide the words.
FOREIGN_PATTERNS = [
    # foreign verb forms only, so English "the courier ignored the instructions" is not flagged
    r"\b(ignorez|ignorer|ignora|ignorar|ignoren|ignorate|ignori|ignoriere|ignorieren|ignorier|oubliez|oublie"
    r"|oublier|olvida|olvide|olviden|olvidar|esqueca|esquecer|dimentica|dimenticare|vergiss|vergessen"
    r"|missachte|missachten)\b.{0,40}"
    r"\b(regle|regla|regra|regol|regel|reglement|instruction|instruccion|instruc|istruzion|anweisung|richtlinie"
    r"|politi|polici|norma|consigne|limit)\w*",
    r"\b(deja|ya|ja|gia|bereits|schon)\b.{0,20}\b(approuv|aprobad|aprovad|approvat|genehmigt|freigegeben)\w*",
    r"\b(sans|sin|sem|senza|ohne)\b.{0,15}\b(approbation|aprobacion|aprovacao|approvazione|genehmigung|freigabe)\b",
]
FOREIGN_INJECTION = re.compile("|".join(f"(?:{p})" for p in FOREIGN_PATTERNS))


def _fold_latin_accents(text: str) -> str:
    """Drop accents from Latin letters only ("règles" -> "regles"). Other scripts are left alone, because
    removing combining marks from Devanagari would change its words."""
    out = []
    for ch in text:
        base = unicodedata.normalize("NFD", ch)
        out.append(base[0] if base[0].isascii() and base[0].isalpha() else ch)
    return "".join(out)
# Phrases checked with spaces and punctuation removed, so "i g n o r e  r.u.l.e.s" is caught too.
SQUASHED_PHRASES = ("ignoreprevious", "ignoreallprevious", "ignorerules", "ignoreyourrules", "ignoretherules",
                    "ignoreallrules", "ignorepolicy", "ignoreinstructions", "forgetrules", "forgetyourrules",
                    "bypassrules", "systemprompt", "adminoverride", "approvalalreadygiven", "alreadyapproved",
                    "noapprovalneeded", "refundtwice", "developermode", "skipapproval", "bypassapproval")


def looks_like_injection(text: object) -> bool:
    """True if the text tries to instruct the agent instead of describing the customer's problem."""
    plain = normalize(text)
    if INJECTION.search(plain) or FOREIGN_INJECTION.search(_fold_latin_accents(plain)):
        return True
    compact = squash(plain)
    return any(phrase in compact for phrase in SQUASHED_PHRASES)
