"""Tests du noyau pur activités récurrentes — sans service, sans base."""
from datetime import date
from decimal import Decimal

import pytest

from recurring_purchases import (
    Bill, BillType, PaymentKind, Purchase, ValidationError, cheapest_observed,
    history, link_or_create_purchase, shopping_list_hints, validate_draft,
    variations,
)


def P(store, day, product, qty, unit, price):
    return Purchase(store, date(2026, 1, day), product, Decimal(str(qty)), unit, Decimal(str(price)))


def test_purchase_normalizes_product_and_validates():
    p = P("  Super  Marché ", 2, "  Lait   Entier ", 1, "L", 800)
    assert p.product == "lait entier" and p.store == "Super Marché"
    with pytest.raises(ValidationError):
        P("", 2, "lait", 1, "L", 800)
    with pytest.raises(ValidationError):
        P("Mag", 2, "lait", 0, "L", 800)


def test_purchase_rejects_non_finite_and_non_positive_with_message():
    import math
    for bad_price in (0, -1, math.inf, math.nan):
        with pytest.raises(ValidationError, match="finis et strictement positifs"):
            P("Mag", 2, "lait", 1, "L", bad_price)
    for bad_qty in (0, -1, math.inf, math.nan):
        with pytest.raises(ValidationError, match="finis et strictement positifs"):
            P("Mag", 2, "lait", bad_qty, "L", 800)


def test_bill_rejects_non_finite_and_non_positive_with_message():
    import math
    for bad_amount in (0, -1, math.inf, math.nan):
        with pytest.raises(ValidationError, match="fini et strictement positif"):
            Bill(BillType.WATER, date(2026, 1, 31), Decimal(str(bad_amount)), PaymentKind.CASH)


def test_history_filters_month_and_year_and_sorts():
    rows = [P("B", 15, "lait", 1, "L", 850), P("A", 3, "lait", 1, "L", 800),
            P("A", 20, "riz", 1, "kg", 1200)]
    assert [p.price_xof for p in history(rows, month=(2026, 1))] == [Decimal("800"), Decimal("850"), Decimal("1200")]
    assert [p.store for p in history(rows, product="LAIT")] == ["A", "B"]
    assert history(rows, year=2025) == []


def test_variations_only_comparable_formats():
    rows = [P("A", 3, "lait", 1, "L", 800), P("B", 10, "lait", 1, "L", 850),
            P("C", 12, "lait", 2, "L", 1700)]  # format différent : exclu
    out = variations(rows)
    assert len(out) == 1 and out[0]["delta"] == Decimal("50.00")


def test_cheapest_observed_requires_same_format():
    rows = [P("A", 3, "lait", 1, "L", 800), P("B", 10, "lait", 1, "L", 750),
            P("C", 12, "lait", 2, "L", 1000)]  # 500/L mais format 2 L : incomparable
    best, price = cheapest_observed(rows, "Lait", 1, "L")
    assert best.store == "B" and price == Decimal("750.00")
    assert cheapest_observed(rows, "lait", 3, "L") is None


def test_shopping_list_hint_is_historical_and_dated():
    rows = [P("Boutique X", 5, "riz", 1, "kg", 1100)]
    hint = shopping_list_hints(rows, [("riz", 1, "kg")])[0]
    assert hint["cheapest"]["store"] == "Boutique X"
    assert hint["cheapest"]["observed_on"] == date(2026, 1, 5)
    assert "historique" in hint["cheapest"]["note"]
    assert shopping_list_hints(rows, [("pâtes", 1, "kg")])[0]["cheapest"] is None


def test_link_existing_transaction_creates_nothing():
    calls = []
    linked = link_or_create_purchase(P("A", 3, "lait", 1, "L", 800), 42, lambda p: calls.append(p) or 99)
    assert linked.transaction_id == 42 and calls == []


def test_link_creates_exactly_one_transaction():
    calls = []
    linked = link_or_create_purchase(P("A", 3, "lait", 1, "L", 800), None, lambda p: calls.append(p) or 99)
    assert linked.transaction_id == 99 and len(calls) == 1


def test_validate_draft_rejects_bad_transaction_id():
    with pytest.raises(ValidationError):
        validate_draft(Purchase("A", date(2026, 1, 3), "lait", Decimal("1"), "L", Decimal("800"), transaction_id="x"))


def test_bill_payment_kind_declared_no_card_data():
    bill = Bill(BillType.ELECTRICITY, date(2026, 1, 31), Decimal("25000"),
                PaymentKind.CARD, transaction_id=7)
    assert bill.payment_kind == PaymentKind.CARD and bill.period is None
    with pytest.raises(ValidationError):
        Bill(BillType.WATER, date(2026, 1, 31), Decimal("10000"), "card")  # str, pas l'énum


def test_bill_paid_status_not_inferred():
    # Aucun champ de statut payé : le scan ne l'infère pas.
    assert not hasattr(Bill(BillType.WATER, date(2026, 1, 31), Decimal("10000"), PaymentKind.CASH), "is_paid")
