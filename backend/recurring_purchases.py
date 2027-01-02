"""Activités récurrentes — noyau pur (aucun accès base/réseau).

Achats mensuels dans différentes boutiques et factures d'eau/électricité.
Principe : saisie manuelle d'abord, correction et validation avant tout
enregistrement (le module ne persiste rien). L'extraction locale de
ticket n'est pas possible avec l'existant (aucune dépendance OCR) : le
justificatif photo/scan est une pièce jointe conservée à côté, jamais
transmise à un service externe, et ne déclenche aucune inférence.

Comparaison : deux achats ne sont comparables que si produit normalisé
identique ET même format/quantité (même unité). Les prix affichés sont
des prix historiques constatés, jamais garantis actuels.
"""
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from enum import Enum


class PaymentKind(str, Enum):
    CASH = "cash"
    CARD = "card"
    MOBILE_MONEY = "mobile_money"


class BillType(str, Enum):
    WATER = "water"
    ELECTRICITY = "electricity"


class ValidationError(ValueError):
    pass


def _amount(value) -> Decimal:
    try:
        amount = Decimal(str(value))
    except InvalidOperation as exc:
        raise ValidationError(f"montant invalide : {value!r}") from exc
    if amount <= 0:
        raise ValidationError("montant doit être strictement positif")
    return amount


def _normalize_product(name: str) -> str:
    return " ".join(str(name).strip().lower().split())


@dataclass(frozen=True)
class Purchase:
    store: str
    purchase_date: date
    product: str
    quantity: Decimal
    unit: str
    price_xof: Decimal
    transaction_id: int | None = None  # dépense existante reliée (une seule)

    def __post_init__(self):
        if not str(self.store).strip() or not str(self.product).strip():
            raise ValidationError("magasin et produit requis")
        try:
            q = Decimal(str(self.quantity)); p = Decimal(str(self.price_xof))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError("quantité et prix invalides") from exc
        if not (q.is_finite() and p.is_finite()) or q <= 0 or p <= 0:
            raise ValidationError("quantité et prix finis et strictement positifs requis")
        if not str(self.unit).strip():
            raise ValidationError("unité requise")
        object.__setattr__(self, "product", _normalize_product(self.product))
        object.__setattr__(self, "store", " ".join(str(self.store).strip().split()))
        object.__setattr__(self, "unit", str(self.unit).strip().lower())

    @property
    def comparable_key(self) -> tuple:
        return (self.product, self.unit, self.quantity)

    @property
    def unit_price(self) -> Decimal:
        return (self.price_xof / self.quantity).quantize(Decimal("0.01"))


@dataclass(frozen=True)
class Bill:
    bill_type: BillType
    bill_date: date
    amount_xof: Decimal
    payment_kind: PaymentKind
    transaction_id: int | None = None  # dépense existante reliée (une seule)
    period: str | None = None          # ex. "2026-01" — jamais inféré du scan
    document_ref: str | None = None    # justificatif conservé, sans coordonnées

    def __post_init__(self):
        try:
            a = Decimal(str(self.amount_xof))
        except (InvalidOperation, TypeError, ValueError) as exc:
            raise ValidationError("montant invalide") from exc
        if not a.is_finite() or a <= 0:
            raise ValidationError("montant fini et strictement positif requis")
        if not isinstance(self.payment_kind, PaymentKind):
            raise ValidationError("type de paiement déclaré requis : cash, card ou mobile_money")
        if not isinstance(self.bill_type, BillType):
            raise ValidationError("type de facture requis : water ou electricity")


def validate_draft(purchase: Purchase, bill: Bill | None = None) -> Purchase:
    """Validation avant enregistrement : les dataclasses valident déjà
    champs et positifs ; ici on refuse tout lien ambigu (une seule
    transaction liée, jamais deux) et on renvoie l'objet validé."""
    if purchase.transaction_id is not None and not isinstance(purchase.transaction_id, int):
        raise ValidationError("transaction_id doit être un entier")
    if bill is not None and bill.transaction_id is not None and not isinstance(bill.transaction_id, int):
        raise ValidationError("transaction_id de facture doit être un entier")
    return purchase


def history(purchases, *, product=None, store=None, month=None, year=None):
    """Historique filtré. month=(année, mois) ou year=année ; tri par date."""
    rows = list(purchases)
    if product:
        rows = [p for p in rows if p.product == _normalize_product(product)]
    if store:
        rows = [p for p in rows if p.store == str(store).strip()]
    if month is not None:
        year, mon = month
        rows = [p for p in rows if p.purchase_date.year == year and p.purchase_date.month == mon]
    if year is not None:
        rows = [p for p in rows if p.purchase_date.year == year]
    return sorted(rows, key=lambda p: p.purchase_date)


def variations(purchases):
    """Écart de prix unitaire entre achats comparables successifs (même
    clé comparable), triés par date. Retourne des dicts datés."""
    by_key: dict[tuple, list] = {}
    for p in sorted(purchases, key=lambda x: x.purchase_date):
        by_key.setdefault(p.comparable_key, []).append(p)
    out = []
    for key, rows in by_key.items():
        for prev, cur in zip(rows, rows[1:]):
            out.append({"key": key, "from_date": prev.purchase_date, "to_date": cur.purchase_date,
                        "from_unit_price": prev.unit_price, "to_unit_price": cur.unit_price,
                        "delta": cur.unit_price - prev.unit_price})
    return out


def cheapest_observed(purchases, product, quantity, unit):
    """Meilleur prix unitaire constaté pour un format réellement
    comparable. Renvoie (achat, prix unitaire) ou None si aucun format
    comparable — jamais une comparaison entre formats différents."""
    key = (_normalize_product(product), str(unit).strip().lower(), Decimal(str(quantity)))
    candidates = [p for p in purchases if p.comparable_key == key]
    if not candidates:
        return None
    best = min(candidates, key=lambda p: p.unit_price)
    return best, best.unit_price


def shopping_list_hints(purchases, wanted):
    """Pour chaque produit demandé (nom, quantité, unité), indique où un
    format comparable a été constaté moins cher, avec la date. Les prix
    sont historiques, non garantis actuels."""
    hints = []
    for name, quantity, unit in wanted:
        found = cheapest_observed(purchases, name, quantity, unit)
        hints.append({
            "product": _normalize_product(name), "quantity": Decimal(str(quantity)),
            "unit": str(unit).strip().lower(),
            "cheapest": None if not found else {
                "store": found[0].store, "observed_on": found[0].purchase_date,
                "unit_price": found[1], "price_xof": found[0].price_xof,
                "note": "prix historique constaté, non garanti actuel",
            },
        })
    return hints


def link_or_create_purchase(purchase: Purchase, existing_transaction_id: int | None,
                            create_transaction) -> Purchase:
    """Relie le justificatif à UNE dépense existante, ou crée exactement
    une nouvelle dépense via `create_transaction` (appelable, injectable).
    Jamais de double comptage : si une transaction est fournie, aucune
    création n'a lieu."""
    if existing_transaction_id is not None:
        return Purchase(purchase.store, purchase.purchase_date, purchase.product,
                        purchase.quantity, purchase.unit, purchase.price_xof,
                        transaction_id=existing_transaction_id)
    new_id = create_transaction(purchase)
    return Purchase(purchase.store, purchase.purchase_date, purchase.product,
                    purchase.quantity, purchase.unit, purchase.price_xof, transaction_id=new_id)


__all__ = ["PaymentKind", "BillType", "ValidationError", "Purchase", "Bill",
               "validate_draft", "history", "variations", "cheapest_observed",
               "shopping_list_hints", "link_or_create_purchase"]
