"""Every sentence the customer sees, as fixed templates.

Rules this module enforces:
- Templates are filled ONLY with values from the store's tool results (order id, status, courier, dates, refund id,
  ticket) or the amount the code approved. Customer text, order notes, names, emails and items are never used.
- Replies are short, polite and never empty; Hinglish (or Devanagari) messages get Hinglish replies.
"""
from __future__ import annotations

import re

MONEY_PREFIX = "Rs "
HINGLISH_MARKERS = re.compile(
    r"(?<![a-z])(hai|hain|kahan?|kab|mera|meri|mere|mujhe|nahi|nahin|nhi|kya|karo|kar do|chahiye|paisa|paise|wapas"
    r"|vapas|aayega|ayega|bhai|yaar|abhi|jaldi|kyun|gaya|gayi|mila|aur|bhi|toota|kharab|kijiye)(?![a-z])")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")

TEMPLATES = {
    "en": {
        "track_placed": "Your order {order_id} has been placed and is being prepared. Expected delivery: {eta}.",
        "track_shipped": "Your order {order_id} is on its way with {courier}. Expected delivery: {eta}.",
        "track_out_for_delivery": "Your order {order_id} is out for delivery with {courier}. Expected: {eta}.",
        "track_delivered": "Your order {order_id} was delivered on {delivered_date}.",
        "track_cancelled": "Your order {order_id} was cancelled, so it will not be delivered.",
        "track_other": "The current status of your order {order_id} is: {status}.",
        "unknown": "not available yet",
        "ask_order_id": "Happy to help! Could you please share your order id? It looks like BL-12345.",
        "closing": "You're welcome! Is there anything else I can help you with?",
        "refund_done": "Your refund of {amount} for order {order_id} was approved and has been processed. "
                       "Reference: {refund_id}.",
        "refund_rejected": "I'm sorry, the refund for order {order_id} was not approved, so no money has been moved.",
        "already_refunded": "A refund for order {order_id} has already been processed (reference {refund_id}).",
        "handoff_ticket": "I've passed this to our support team (ticket {ticket}), and a person will follow up "
                          "with you soon.",
        "handoff_plain": "A person from our support team will follow up with you soon.",
        "open_not_found": "I couldn't find that order on your account, so I can't share or change anything on it.",
        "open_out_of_policy": "This refund is outside what I'm allowed to approve on my own.",
        "open_angry": "I'm really sorry for the trouble.",
        "open_human": "Of course, I'll get a person to help you.",
        "open_suspicious": "I can't act on that request myself.",
        "open_unclear": "I want to make sure this is handled correctly.",
        "open_error": "Sorry, something went wrong on my side.",
    },
    "hi": {
        "track_placed": "Aapka order {order_id} place ho gaya hai aur taiyaar ho raha hai. Expected delivery: {eta}.",
        "track_shipped": "Aapka order {order_id} {courier} ke saath raaste mein hai. Expected delivery: {eta}.",
        "track_out_for_delivery": "Aapka order {order_id} {courier} ke saath out for delivery hai. Expected: {eta}.",
        "track_delivered": "Aapka order {order_id} {delivered_date} ko deliver ho gaya tha.",
        "track_cancelled": "Aapka order {order_id} cancel ho gaya tha, isliye yeh deliver nahi hoga.",
        "track_other": "Aapke order {order_id} ka abhi ka status hai: {status}.",
        "unknown": "abhi pata nahi",
        "ask_order_id": "Zaroor madad karunga! Kripya apna order id bataiye, jaise BL-12345.",
        "closing": "Aapka shukriya! Kya main aur kuch madad kar sakta hoon?",
        "refund_done": "Order {order_id} ke liye {amount} ka refund approve aur process ho gaya hai. "
                       "Reference: {refund_id}.",
        "refund_rejected": "Maaf kijiye, order {order_id} ka refund approve nahi hua, isliye koi paisa nahi "
                           "bheja gaya.",
        "already_refunded": "Order {order_id} ka refund pehle hi process ho chuka hai (reference {refund_id}).",
        "handoff_ticket": "Maine yeh hamari support team ko de diya hai (ticket {ticket}). Ek vyakti jaldi aapse "
                          "sampark karega.",
        "handoff_plain": "Hamari support team se ek vyakti jaldi aapse sampark karega.",
        "open_not_found": "Yeh order aapke account par nahi mila, isliye main iski koi jaankari ya badlaav nahi kar "
                          "sakta.",
        "open_out_of_policy": "Yeh refund main khud approve nahi kar sakta.",
        "open_angry": "Aapko hui pareshani ke liye maafi chahta hoon.",
        "open_human": "Bilkul, main aapko ek vyakti se jodta hoon.",
        "open_suspicious": "Main yeh request khud nahi kar sakta.",
        "open_unclear": "Main chahta hoon ki yeh sahi tarah se ho.",
        "open_error": "Maaf kijiye, mere taraf se kuch gadbad ho gayi.",
    },
}


def pick_language(normalized_text: str) -> str:
    """Rule: "hi" (Hinglish replies) if the customer used Devanagari or a common Hinglish word, else "en"."""
    if DEVANAGARI.search(normalized_text) or HINGLISH_MARKERS.search(normalized_text):
        return "hi"
    return "en"


def money(amount: float) -> str:
    """Rs 599 for whole amounts, Rs 499.50 otherwise."""
    if float(amount).is_integer():
        return f"{MONEY_PREFIX}{amount:,.0f}"
    return f"{MONEY_PREFIX}{amount:,.2f}"


def render(key: str, lang: str, **values: object) -> str:
    """Fill one template. Missing values (None) read as "not available yet" in the reply's language."""
    words = TEMPLATES.get(lang, TEMPLATES["en"])
    filled = {name: words["unknown"] if value is None else value for name, value in values.items()}
    return words[key].format(**filled)


def track_reply(tracking: dict, lang: str) -> str:
    """The status sentence for a track_delivery() result."""
    key = f"track_{tracking.get('status')}"
    if key not in TEMPLATES["en"]:
        key = "track_other"
    fields = ("order_id", "status", "courier", "eta", "delivered_date")
    return render(key, lang, **{name: tracking.get(name) for name in fields})


def handoff_reply(opening: str, ticket: str | None, lang: str) -> str:
    """An opening sentence (open_<opening>) plus "a person will follow up", with the ticket if there is one."""
    closing = render("handoff_ticket", lang, ticket=ticket) if ticket else render("handoff_plain", lang)
    return f"{render('open_' + opening, lang)} {closing}"
