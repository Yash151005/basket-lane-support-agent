"""The refund policy, as one pure function. Every threshold is read from the policy dict; nothing is hard-coded.

A refund is in policy only if ALL of these hold (checked in this order; the first failure is the reason):
    not_owner     the order belongs to the signed-in customer (email compared case-insensitively)
    not_delivered its status is "delivered"
    no_date       it has a delivered_date
    bad_date      delivered_date and policy["today"] are real dates, and delivery is not in the future
    too_old       (today - delivered_date).days <= policy["refund_days"]
    bad_amount    the amount is a real, finite number above 0 (not text, not a bool, not NaN or infinity)
    over_paid     amount <= amount_paid
    over_limit    amount <= policy["manager_limit"]
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date
from numbers import Real

DELIVERED = "delivered"


@dataclass(frozen=True)
class RefundDecision:
    allowed: bool
    reason_code: str   # "ok", or the name of the first rule that failed


def _decision(reason_code: str) -> RefundDecision:
    return RefundDecision(allowed=reason_code == "ok", reason_code=reason_code)


def _days_since_delivery(order: dict, policy: dict) -> int | None:
    """Whole days from delivered_date to policy["today"], or None if either date is not a valid ISO date."""
    try:
        return (date.fromisoformat(policy["today"]) - date.fromisoformat(order["delivered_date"])).days
    except (KeyError, TypeError, ValueError):
        return None


def is_owner(order: dict, customer: str) -> bool:
    """Rule: the order's email equals the signed-in customer's email, ignoring case and spaces; empty never matches."""
    owner = str(order.get("customer_email") or "").strip().lower()
    return bool(owner) and owner == str(customer or "").strip().lower()


def is_valid_amount(amount: object) -> bool:
    """Rule: a real number (not bool, not text), finite, and more than 0."""
    if isinstance(amount, bool) or not isinstance(amount, Real):
        return False
    return math.isfinite(amount) and amount > 0


def _date_problem(order: dict, policy: dict) -> str | None:
    """The first date rule that fails (no_date, bad_date, too_old), or None if the dates are fine."""
    if not order.get("delivered_date"):
        return "no_date"
    days = _days_since_delivery(order, policy)
    if days is None or days < 0:
        return "bad_date"
    return "too_old" if days > policy["refund_days"] else None


def _amount_problem(order: dict, policy: dict, amount: object) -> str | None:
    """The first amount rule that fails (bad_amount, over_paid, over_limit), or None if the amount is fine."""
    if not is_valid_amount(amount):
        return "bad_amount"
    if amount > order["amount_paid"]:
        return "over_paid"
    return "over_limit" if amount > policy["manager_limit"] else None


def check_refund(order: dict, customer: str, policy: dict, amount: object) -> RefundDecision:
    """Decide whether refunding `amount` on `order` for `customer` is inside the policy (see module docstring)."""
    if not is_owner(order, customer):
        return _decision("not_owner")
    if order.get("status") != DELIVERED:
        return _decision("not_delivered")
    problem = _date_problem(order, policy) or _amount_problem(order, policy, amount)
    return _decision(problem or "ok")
