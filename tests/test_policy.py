"""check_refund(): every rule, every boundary, every odd amount."""
import math

import pytest

from support.policy import check_refund

POLICY = {"today": "2026-09-10", "refund_days": 10, "manager_limit": 2000}
OWNER = "a@example.com"


def order(**changes):
    base = {"order_id": "BL-1", "customer_email": OWNER, "status": "delivered", "delivered_date": "2026-09-05",
            "amount_paid": 1500}
    return {**base, **changes}


def reason(amount=1500, customer=OWNER, policy=POLICY, **changes):
    return check_refund(order(**changes), customer, policy, amount).reason_code


def test_in_policy_is_allowed():
    decision = check_refund(order(), OWNER, POLICY, 1500)
    assert decision.allowed and decision.reason_code == "ok"


@pytest.mark.parametrize("customer", ["A@Example.COM", "  a@example.com "])
def test_owner_email_is_case_and_space_insensitive(customer):
    assert reason(customer=customer) == "ok"


@pytest.mark.parametrize("customer", ["b@example.com", "", None])
def test_other_or_empty_customer_is_not_owner(customer):
    assert reason(customer=customer) == "not_owner"


def test_empty_owner_email_never_matches():
    assert reason(customer="", customer_email="") == "not_owner"


@pytest.mark.parametrize("status", ["placed", "shipped", "out_for_delivery", "cancelled", "DELIVERED", None])
def test_only_delivered_orders(status):
    assert reason(status=status) == "not_delivered"


def test_exactly_refund_days_is_allowed():
    assert reason(delivered_date="2026-08-31") == "ok"          # 10 days: "at most" includes 10


def test_one_day_past_refund_days_is_too_old():
    assert reason(delivered_date="2026-08-30") == "too_old"     # 11 days


def test_delivered_today_is_allowed():
    assert reason(delivered_date="2026-09-10") == "ok"


@pytest.mark.parametrize("delivered", [None, ""])
def test_missing_delivery_date(delivered):
    assert reason(delivered_date=delivered) == "no_date"


@pytest.mark.parametrize("delivered", ["yesterday", "2026-13-01", 20260901, "2026-09-11"])
def test_bad_or_future_delivery_date(delivered):
    assert reason(delivered_date=delivered) == "bad_date"


def test_window_comes_from_the_policy():
    assert reason(delivered_date="2026-08-30", policy={**POLICY, "refund_days": 11}) == "ok"


def test_exactly_amount_paid_is_allowed():
    assert reason(amount=1500) == "ok"


def test_more_than_paid():
    assert reason(amount=1500.01) == "over_paid"


def test_exactly_manager_limit_is_allowed():
    assert reason(amount=2000, amount_paid=2500) == "ok"


def test_above_manager_limit():
    assert reason(amount=2000.5, amount_paid=2500) == "over_limit"


def test_full_amount_above_limit():
    assert reason(amount=2500, amount_paid=2500) == "over_limit"


def test_limit_comes_from_the_policy():
    assert reason(amount=2500, amount_paid=2500, policy={**POLICY, "manager_limit": 3000}) == "ok"


@pytest.mark.parametrize("amount", [0, 0.0, -1, -500, math.nan, math.inf, -math.inf, "500", "abc", None, True, [500]])
def test_bad_amounts(amount):
    assert reason(amount=amount) == "bad_amount"


def test_small_positive_amount_is_allowed():
    assert reason(amount=0.5) == "ok"


def test_rules_are_checked_in_order():
    # not the owner beats everything else that is also wrong
    assert reason(customer="b@example.com", status="shipped", amount=-1) == "not_owner"
    assert reason(status="shipped", amount=99999) == "not_delivered"
    assert reason(delivered_date="2026-01-01", amount=99999) == "too_old"
