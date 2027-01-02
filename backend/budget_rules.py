"""Règles métier Budget App — module pur, sans accès base de données.

Conventions : les montants sont en XOF (déjà convertis). Les transactions
sont des dicts avec les clés : id, project_id, amount_xof, is_advance,
advance_id, is_archived. Les projets : id, parent_id, budget_initial_xof,
is_archived, archived_batch, overrun_threshold_pct, created_by_admin.
"""
from __future__ import annotations
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
import hashlib, json

EUR_PARITY = 655.957
DEFAULT_OVERRUN_THRESHOLD_PCT = 10.0


def _active(tx):
    return not tx.get("is_archived")


def _amount(tx):
    return float(tx.get("amount_xof") or 0)


def operation_fingerprint(operation):
    """Empreinte canonique d'une operation exacte (meme montant, meme
    projet, mais description/date/devises differentes -> empreintes
    differentes). Les champs None et les nombres sont normalises."""
    def _norm(v):
        if isinstance(v, float):
            return int(v) if v.is_integer() else v
        if isinstance(v, dict):
            return {k: _norm(v[k]) for k in sorted(v)}
        if isinstance(v, (list, tuple)):
            return [_norm(x) for x in v]
        return v
    canonical = json.dumps(_norm(operation or {}), sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()

def round_franc(amount):
    """Arrondi au franc le plus proche, demi supérieur : 1234,4 -> 1234 ; 1234,5 -> 1235."""
    return int(Decimal(str(amount)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def effective_advance(advance_tx, linked_details):
    """Avance nominale : jamais portée par les détails liés.

    Les détails liés découpent l'avance ; ils ne la majorent pas et ne
    sont jamais ajoutés en plus. Le consommé d'une avance est donc le
    plus élevé des deux : avance versée ou total des détails actifs liés
    (sans double compte ni remboursement inféré)."""
    base = _amount(advance_tx)
    linked = sum(_amount(d) for d in linked_details if _active(d) and d.get("advance_id") == advance_tx.get("id"))
    return max(base, linked)


def compute_consumed(transactions, project_id=None):
    """Consommé d'un projet (ou de tous les projets si project_id=None).

    - Toute avance est une transaction et compte une seule fois.
    - Les détails explicitement liés (advance_id) ne sont pas ajoutés :
      ils détaillent l'avance, y compris lorsqu'ils sont archivés.
    - Les archivées sont exclues de tous les totaux.
    """
    txs = [t for t in transactions if project_id is None or t.get("project_id") == project_id]
    advances = [t for t in txs if _active(t) and t.get("is_advance")]
    details = [t for t in txs if _active(t) and t.get("advance_id") is not None]
    outside = [t for t in txs if _active(t) and not t.get("is_advance") and t.get("advance_id") is None]
    advance_total = sum(effective_advance(a, details) for a in advances)
    # Part non détaillée de référence : avance brute moins tous les
    # détails liés (y compris archivés) — un détail archivé ne revient pas
    # dans la part non détaillée.
    all_linked = [t for t in txs if t.get("advance_id") is not None]
    undetailed = sum(max(0.0, _amount(a) - sum(_amount(d) for d in all_linked if d.get("advance_id") == a.get("id"))) for a in advances)
    outside_total = sum(_amount(t) for t in outside)
    return {
        "advance_nominal": sum(_amount(a) for a in advances),
        "advances": advance_total,
        "outside": outside_total,
        "details": sum(_amount(t) for t in details),
        "undetailed": undetailed,
        "consumed": advance_total + outside_total,
    }


def compute_remaining(budget, consumed):
    """Restant, pouvant être négatif."""
    return float(budget or 0) - float(consumed or 0)


def usage_rate(spent, budget):
    """Taux réel, non plafonné. None quand le budget est nul/non défini."""
    if not budget or float(budget) <= 0:
        return None
    return float(spent) / float(budget) * 100.0


def validate_advance(budget, advance_amount):
    """Budget nul : aucune avance. Budget 100, avance 100 permise."""
    if float(budget or 0) <= 0 and float(advance_amount or 0) > 0:
        raise ValueError("Aucune avance sur un budget nul")
    return True


def zero_budget_first_expense(budget, expense_xof):
    """Premier ajustement automatique : budget nul -> budget = 1re dépense.
    Au-delà, aucun ajustement automatique."""
    if not budget or float(budget) <= 0:
        return float(expense_xof)
    return float(budget)


def would_exceed_budget(transactions, project, new_amount_xof, exclude_tx_id=None):
    """Nouveau consommé et taux après ajout d'une dépense hors avance."""
    existing = [t for t in transactions if t.get("project_id") == project.get("id") and t.get("id") != exclude_tx_id]
    hypothetical = {"id": "__new__", "project_id": project.get("id"), "amount_xof": float(new_amount_xof),
                    "is_advance": False, "advance_id": None, "is_archived": False}
    consumed = compute_consumed(existing + [hypothetical], project_id=project.get("id"))["consumed"]
    return {"consumed": consumed, "rate": usage_rate(consumed, project.get("budget_initial_xof")), "remaining": compute_remaining(project.get("budget_initial_xof"), consumed)}


def needs_approval(new_rate):
    """Chaque dépense au-delà de 100 % requiert une validation préalable."""
    return new_rate is not None and new_rate > 100.0


def eligible_approvers(project, members, users):
    """Ensemble des approbateurs. Projet créé par un admin : admin seul.
    Sinon : admin et responsable (rôle owner). Un cumul des deux rôles
    ne demande qu'une seule approbation (ensemble dédupliqué)."""
    eligible = set()
    created_by_admin = bool(project.get("created_by_admin"))
    for m in members:
        uid = m.get("user_id")
        if uid in users and users[uid].get("is_admin"):
            # Admin éligible dans les deux cas
            eligible.add(uid)
    if not created_by_admin:
        for m in members:
            if m.get("role") == "owner":
                eligible.add(m.get("user_id"))
    return eligible


def validate_approval(approval, eligible):
    """Une seule approbation valide suffit, quel que soit le cumul de rôles."""
    if not isinstance(approval, dict):
        return False
    return approval.get("approved_by") in eligible


def effective_overrun_threshold(project, global_threshold=None):
    """Seuil de dépassement : projet prioritaire, sinon global, sinon 10 %."""
    if project and project.get("overrun_threshold_pct") is not None:
        return float(project["overrun_threshold_pct"])
    if global_threshold is not None:
        return float(global_threshold)
    return DEFAULT_OVERRUN_THRESHOLD_PCT


def alert_level(rate, threshold_pct=None):
    """Alerte distincte à 80 % (inclusive) ; dépassement inclusif :
    110 % avec un seuil de 10 % déclenche, 109,99 % non. Un seuil
    explicite de 0 % est respecté (alerte dès 100 %)."""
    if rate is None:
        return None
    threshold = DEFAULT_OVERRUN_THRESHOLD_PCT if threshold_pct is None else float(threshold_pct)
    if rate >= 100.0 + threshold:
        return "overrun"
    if rate >= 80.0:
        return "warning"
    return None


def should_alert_on_new_expense(new_rate, threshold_pct=None):
    """Nouvelle alerte à chaque dépense au-delà du seuil, même après
    validation : l'alerte dépend de l'état final, pas du passage."""
    return alert_level(new_rate, threshold_pct)


def descendants(projects, root_id):
    """Descendants directs et indirects, dans l'ordre de découverte."""
    result, queue = [], [root_id]
    seen = set()
    while queue:
        pid = queue.pop(0)
        for p in projects:
            if p.get("parent_id") == pid and p.get("id") not in seen and p.get("id") != root_id:
                seen.add(p.get("id")); result.append(p); queue.append(p.get("id"))
    return result


def plan_archive(projects, root_id):
    """Archivage en cascade : la racine et ses descendants actifs.
    Les déjà archivés sont exclus du lot (leur batch est préservé)."""
    root = next((p for p in projects if p.get("id") == root_id), None)
    if root is None:
        return {"archive": [], "already_archived": []}
    to_archive = [root] if not root.get("is_archived") else []
    already = [root] if root.get("is_archived") else []
    for child in descendants(projects, root_id):
        (already if child.get("is_archived") else to_archive).append(child)
    return {"archive": to_archive, "already_archived": already}


def plan_restore(projects, root_id):
    """Restauration : racine + seuls les descendants archivés avec elle
    (même archived_batch). Ceux archivés avant sont exclus."""
    root = next((p for p in projects if p.get("id") == root_id), None)
    if root is None or not root.get("is_archived"):
        return {"restore": [], "keep_archived": []}
    batch = root.get("archived_batch")
    restore, keep = [root], []
    for child in descendants(projects, root_id):
        if child.get("is_archived") and batch and child.get("archived_batch") == batch:
            restore.append(child)
        elif child.get("is_archived"):
            keep.append(child)
    return {"restore": restore, "keep_archived": keep}


def restore_child_parent(projects, child_id):
    """Restauration d'un enfant seul : si son parent reste archivé,
    l'enfant devient un projet principal indépendant (parent_id=None).
    Une restauration ultérieure du parent ne le rattache pas."""
    child = next((p for p in projects if p.get("id") == child_id), None)
    if not child or not child.get("is_archived"):
        return child.get("parent_id") if child else None
    parent = next((p for p in projects if p.get("id") == child.get("parent_id")), None)
    if parent and parent.get("is_archived"):
        return None
    return child.get("parent_id")


def restore_exceeds_parent(parent_budget, parent_consumed, child_consumed):
    """Vrai si restaurer l'enfant ferait dépasser le budget du parent."""
    rate = usage_rate(float(parent_consumed) + float(child_consumed), parent_budget)
    return {"exceeds": bool(rate is not None and rate > 100.0), "rate": rate}


def previous_business_day(d: date) -> date:
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def resolve_rate(currency, transaction_date, stored_rates=None, eur_verified_on=None):
    """Résolution du taux pour une nouvelle saisie.

    - XOF : 1,0.
    - EUR : parité fixe 655,957 ; vérification périodique signalée
      (période de vérification non tranchée : statut, pas de blocage).
    - USD : dernier taux stocké à la date demandée ou avant, sur un jour
      ouvré ; en panne (aucun taux ou taux non actualisé pour le jour
      ouvré), conserve le dernier taux daté avec avertissement.
    Source et arrondi : non décidés — aucune source externe n'est appelée.
    """
    cur = str(currency or "XOF").upper()
    if cur not in ("XOF", "USD", "EUR"):
        return {"rate": None, "source": "unknown", "stale": True, "warning": "Devise inconnue refusee", "rate_date": None}
    if cur == "XOF":
        return {"rate": 1.0, "source": "parite", "stale": False, "warning": None, "rate_date": transaction_date}
    if cur == "EUR":
        return {"rate": EUR_PARITY, "source": "parite_eur", "stale": False,
                "verification": "verified" if eur_verified_on else "unverified",
                "warning": None if eur_verified_on else "Parite EUR non verifiee periodiquement", "rate_date": transaction_date}
    rates = stored_rates or {}
    candidates = sorted((d for d in rates if d <= transaction_date), reverse=True)
    if not candidates:
        return {"rate": None, "source": "none", "stale": True, "warning": "Aucun taux USD disponible", "rate_date": None}
    latest = candidates[0]
    business = previous_business_day(transaction_date)
    if latest < business:
        return {"rate": rates[latest], "source": "dernier_taux_date", "stale": True,
                "warning": "Taux USD non actualise pour le dernier jour ouvre", "rate_date": latest}
    return {"rate": rates[latest], "source": "taux_stocke", "stale": False, "warning": None, "rate_date": latest}


def freeze_on_edit(existing, payload):
    """Conservation historique à la modification.

    Montant, devise, taux et date sont conservés par défaut. Un
    `exchange_rate` explicite (taux bancaire réel) remplace le taux
    figé et recalcule amount_xof. Si montant/devise changent, la saisie
    est traitée comme nouvelle (taux actualisé fourni par l'appelant).
    """
    payload = payload or {}
    amount_original = payload.get("amount_original", existing.get("amount_original"))
    currency = payload.get("currency_original", existing.get("currency_original"))
    tx_date = payload.get("transaction_date", existing.get("transaction_date"))
    changed_entry = amount_original != existing.get("amount_original") or currency != existing.get("currency_original")
    if payload.get("exchange_rate") is not None:
        rate = float(payload["exchange_rate"])
        return {"amount_original": amount_original, "currency_original": currency, "transaction_date": tx_date,
                "exchange_rate_used": rate, "amount_xof": round_franc(float(amount_original or 0) * rate), "rate_source": "bank"}
    if changed_entry and payload.get("resolved_rate") is not None:
        rate = float(payload["resolved_rate"])
        return {"amount_original": amount_original, "currency_original": currency, "transaction_date": tx_date,
                "exchange_rate_used": rate, "amount_xof": round_franc(float(amount_original or 0) * rate), "rate_source": "updated"}
    return {"amount_original": existing.get("amount_original"), "currency_original": existing.get("currency_original"),
            "transaction_date": existing.get("transaction_date"), "exchange_rate_used": existing.get("exchange_rate_used"),
            "amount_xof": existing.get("amount_xof"), "rate_source": "historical"}
