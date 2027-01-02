"""Tests purs des dépenses autonomes (sans projet, sans base)."""
from datetime import date
from decimal import Decimal

import pytest

from expenses import (
    EXPENSE_CATEGORIES, Expense, ExpenseKind, PaymentKind,
    ValidationError, filter_expenses, subcategories_for, totals_by_category,
    totals_by_kind, validate_category,
)


def E(**overrides):
    data = dict(label="Courses", kind=ExpenseKind.COURANTE,
                category="Alimentation", subcategory="Courses / marché",
                amount_xof=Decimal("8000"), expense_date=date(2026, 1, 5),
                payment_kind=PaymentKind.CASH)
    data.update(overrides)
    return Expense(**data)


def test_categories_cover_the_eight_requested_groups():
    assert list(EXPENSE_CATEGORIES) == [
        "Logement et charges", "Alimentation", "Transport", "Santé",
        "Habillement et soins", "Éducation et famille",
        "Loisirs, culture et abonnements",
        "Dettes, frais bancaires et épargne",
    ]
    assert "Électricité" in subcategories_for("Logement et charges")
    assert "Carburant" in subcategories_for("Transport")
    assert "Fonds d'urgence" in subcategories_for("Dettes, frais bancaires et épargne")


def test_expense_has_no_project_or_transaction_link():
    e = E()
    assert not hasattr(e, "project_id")
    assert not hasattr(e, "transaction_id")


def test_rejects_unknown_category_or_subcategory():
    with pytest.raises(ValidationError):
        E(category="Inconnu")
    with pytest.raises(ValidationError):
        E(subcategory="Carburant")  # valide ailleurs, pas en Alimentation
    with pytest.raises(ValidationError):
        validate_category("Transport", "Courses / marché")


@pytest.mark.parametrize("kind", list(ExpenseKind))
def test_all_three_kinds_accepted(kind):
    assert E(kind=kind).kind is kind


@pytest.mark.parametrize("bad", [Decimal("0"), Decimal("-1"), Decimal("NaN")])
def test_rejects_non_positive_or_non_finite_amount(bad):
    with pytest.raises(ValidationError):
        E(amount_xof=bad)


def test_quantity_and_unit_must_come_together():
    with pytest.raises(ValidationError):
        E(quantity=Decimal("2"))
    with pytest.raises(ValidationError):
        E(unit="kg")
    e = E(quantity=Decimal("2"), unit="KG")
    assert e.unit == "kg"
    assert e.unit_price == Decimal("4000.00")


def test_filter_and_totals():
    rows = [
        E(expense_date=date(2026, 1, 5), amount_xof=Decimal("8000")),
        E(kind=ExpenseKind.FIXE, category="Logement et charges",
          subcategory="Électricité", amount_xof=Decimal("15000"),
          expense_date=date(2026, 2, 1)),
        E(expense_date=date(2025, 12, 20), amount_xof=Decimal("2000")),
    ]
    assert [e.amount_xof for e in filter_expenses(rows, month=(2026, 1))] == [Decimal("8000")]
    assert len(filter_expenses(rows, kind=ExpenseKind.COURANTE)) == 2
    assert totals_by_kind(rows)[ExpenseKind.FIXE.value] == Decimal("15000")
    assert totals_by_category(rows)["Alimentation"] == Decimal("10000")


def test_payment_method_and_payee_are_optional_links():
    e = E(payment_method_id=4, payee_id=2)
    assert e.payment_method_id == 4 and e.payee_id == 2
    assert E().payment_method_id is None and E().payee_id is None
    with pytest.raises(ValidationError):
        E(payment_method_id=0)
    with pytest.raises(ValidationError):
        E(payee_id=-1)
