"""Dépenses autonomes — noyau pur (aucun accès base/réseau, aucun projet).

Les anciens achats mensuels et factures, liés à un projet et à une
transaction existante, sont reformulés ici en dépenses indépendantes :
aucun ``project_id``, aucune ``transaction_id``. Chaque dépense porte
un type (fixe, occasionnelle, courante) et une catégorisation
(catégorie + sous-catégorie) issue de la liste fournie par le produit.

Le module ne persiste rien : validation et lecture uniquement.
Les prix affichés sont des montants constatés, jamais garantis actuels.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import Enum


class ExpenseKind(str, Enum):
    FIXE = "fixe"
    OCCASIONNELLE = "occasionnelle"
    COURANTE = "courante"


class PaymentKind(str, Enum):
    CASH = "cash"
    CARD = "card"
    MOBILE_MONEY = "mobile_money"


# Catégories et sous-catégories, dans l'ordre fourni par le produit.
EXPENSE_CATEGORIES: dict[str, tuple[str, ...]] = {
    "Logement et charges": (
        "Loyer ou crédit immobilier", "Charges", "Eau", "Électricité",
        "Internet", "Entretien",
    ),
    "Alimentation": (
        "Courses / marché", "Repas à l'extérieur", "Boissons",
    ),
    "Transport": (
        "Transport en commun", "VTC / taxi", "Carburant",
        "Entretien", "Assurance véhicule",
    ),
    "Santé": (
        "Consultations", "Médicaments", "Mutuelle / assurance santé",
    ),
    "Habillement et soins": (
        "Vêtements", "Chaussures", "Hygiène", "Coiffure",
    ),
    "Éducation et famille": (
        "Scolarité", "Fournitures", "Garde d'enfants", "Soutien familial",
    ),
    "Loisirs, culture et abonnements": (
        "Sorties", "Sport", "Streaming", "Vacances",
    ),
    "Dettes, frais bancaires et épargne": (
        "Remboursements", "Commissions / transferts",
        "Fonds d'urgence", "Placements",
    ),
}


class ValidationError(ValueError):
    pass


def subcategories_for(category: str) -> tuple[str, ...]:
    """Sous-catégories d'une catégorie ; ValidationError si inconnue."""
    if category not in EXPENSE_CATEGORIES:
        raise ValidationError(f"catégorie inconnue : {category!r}")
    return EXPENSE_CATEGORIES[category]


def validate_category(category: str, subcategory: str) -> None:
    """Refuse toute catégorie/sous-catégorie hors de la liste fournie."""
    if subcategory not in subcategories_for(category):
        raise ValidationError(
            f"sous-catégorie {subcategory!r} invalide pour {category!r}")


def _decimal(value, field: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(f"{field} invalide : {value!r}") from exc
    if not result.is_finite():
        raise ValidationError(f"{field} doit être fini")
    return result


@dataclass(frozen=True)
class Expense:
    """Dépense autonome : type + catégorie, sans projet ni transaction."""

    label: str
    kind: ExpenseKind
    category: str
    subcategory: str
    amount_xof: Decimal
    expense_date: date
    payment_kind: PaymentKind = PaymentKind.CARD
    store: str = ""
    quantity: Decimal | None = None
    unit: str | None = None
    period: str | None = None  # ex. "2026-01" pour une facture mensuelle
    payment_method_id: int | None = None
    payee_id: int | None = None

    def __post_init__(self):
        if not isinstance(self.kind, ExpenseKind):
            raise ValidationError("type de dépense requis : fixe, occasionnelle ou courante")
        validate_category(self.category, self.subcategory)
        if not isinstance(self.payment_kind, PaymentKind):
            raise ValidationError("type de paiement déclaré requis : cash, card ou mobile_money")
        for _field, _value in (("payment_method_id", self.payment_method_id), ("payee_id", self.payee_id)):
            if _value is not None and (not isinstance(_value, int) or isinstance(_value, bool) or _value <= 0):
                raise ValidationError(f"{_field} doit être un entier positif")
        if not str(self.label).strip():
            raise ValidationError("libellé requis")
        amount = _decimal(self.amount_xof, "montant")
        if amount <= 0:
            raise ValidationError("montant doit être strictement positif")
        object.__setattr__(self, "amount_xof", amount)
        object.__setattr__(self, "label", str(self.label).strip())
        if self.period is not None:
            import re as _re
            if not _re.match(r'^\d{4}-\d{2}$', str(self.period)):
                raise ValidationError('période au format YYYY-MM requise')
            if self.period != f"{self.expense_date.year:04d}-{self.expense_date.month:02d}":
                raise ValidationError('la période doit correspondre à la date de la dépense')
        if self.expense_date > date.today() + __import__('datetime').timedelta(days=1):
            raise ValidationError('date de dépense trop future (au-delà de J+1)')
        if (self.quantity is None) != (self.unit is None):
            raise ValidationError("quantité et unité doivent être fournies ensemble")
        if self.quantity is not None:
            quantity = _decimal(self.quantity, "quantité")
            if quantity <= 0:
                raise ValidationError("quantité doit être strictement positive")
            if not str(self.unit).strip():
                raise ValidationError("unité requise")
            object.__setattr__(self, "quantity", quantity)
            object.__setattr__(self, "unit", str(self.unit).strip().lower())

    @property
    def unit_price(self) -> Decimal | None:
        if self.quantity:
            return (self.amount_xof / self.quantity).quantize(Decimal("0.01"))
        return None


def filter_expenses(expenses, *, kind=None, category=None, month=None, year=None):
    """Filtre (type, catégorie, mois=(année, mois), année) ; tri par date."""
    rows = list(expenses)
    if kind is not None:
        rows = [e for e in rows if e.kind == ExpenseKind(kind)]
    if category is not None:
        rows = [e for e in rows if e.category == category]
    if month is not None:
        y, m = month
        rows = [e for e in rows if e.expense_date.year == y and e.expense_date.month == m]
    if year is not None:
        rows = [e for e in rows if e.expense_date.year == year]
    return sorted(rows, key=lambda e: e.expense_date)


def totals_by_kind(expenses) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for e in expenses:
        totals[e.kind.value] = totals.get(e.kind.value, Decimal("0")) + e.amount_xof
    return totals


def totals_by_category(expenses) -> dict[str, Decimal]:
    totals: dict[str, Decimal] = {}
    for e in expenses:
        totals[e.category] = totals.get(e.category, Decimal("0")) + e.amount_xof
    return totals


__all__ = ["ExpenseKind", "PaymentKind", "EXPENSE_CATEGORIES",
           "ValidationError", "Expense", "subcategories_for",
           "validate_category", "filter_expenses", "totals_by_kind",
           "totals_by_category"]
