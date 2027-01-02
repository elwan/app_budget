"""Tests isolés des règles métier (module pur, sans base de données)."""
from datetime import date
import pytest
from budget_rules import (
    compute_consumed, compute_remaining, usage_rate, validate_advance,
    zero_budget_first_expense, would_exceed_budget, needs_approval,
    eligible_approvers, validate_approval, effective_overrun_threshold,
    alert_level, should_alert_on_new_expense, plan_archive, plan_restore,
    restore_child_parent, restore_exceeds_parent, resolve_rate,
    freeze_on_edit, previous_business_day,
)


def tx(id, amount, **kw):
    d = {"id": id, "project_id": 1, "amount_xof": amount, "is_advance": False,
         "advance_id": None, "is_archived": False}
    d.update(kw)
    return d


def test_advance_with_linked_detail_and_outside():
    txs = [tx("a", 100, is_advance=True), tx("d", 30, advance_id="a"), tx("o", 20)]
    r = compute_consumed(txs, project_id=1)
    assert r["consumed"] == 120 and r["advances"] == 100 and r["undetailed"] == 70


def test_archived_linked_detail_stays_excluded():
    txs = [tx("a", 100, is_advance=True), tx("d", 30, advance_id="a", is_archived=True), tx("o", 20)]
    r = compute_consumed(txs, project_id=1)
    assert r["consumed"] == 120 and r["undetailed"] == 70


def test_remaining_example():
    assert compute_remaining(200, 130) == 70


def test_linked_details_exceed_advance_nominal_unchanged():
    # Avance nominale 100 conservee, details lies totaux 120 -> consomme 120.
    txs = [tx("a", 100, is_advance=True), tx("d1", 70, advance_id="a"), tx("d2", 50, advance_id="a")]
    r = compute_consumed(txs, project_id=1)
    assert r["advance_nominal"] == 100 and r["consumed"] == 120
    assert r["undetailed"] == 0

def test_cas1_budget100_avance80_depenses_totales_120():
    # CAS 1 (distinct) : avance nominale 80, dépenses liées totales 120
    # autorisées -> avance nominale reste 80, consommé 120.
    txs = [tx("a", 80, is_advance=True), tx("d1", 70, advance_id="a"), tx("d2", 50, advance_id="a")]
    r = compute_consumed(txs, project_id=1)
    assert r["advance_nominal"] == 80 and r["consumed"] == 120 and r["details"] == 120 and r["outside"] == 0
    assert compute_remaining(100, r["consumed"]) == -20

def test_cas2_budget100_avance80_80_sur_avance_10_de_la_poche():
    # CAS 2 (distinct, ne comprend pas les 120 du cas 1) : 80 de dépenses
    # sur l'avance + 10 de la poche -> avance 80, consommé 90.
    txs = [tx("a", 80, is_advance=True), tx("d1", 50, advance_id="a"), tx("d2", 30, advance_id="a"), tx("poche", 10)]
    r = compute_consumed(txs, project_id=1)
    assert r["advance_nominal"] == 80 and r["consumed"] == 90 and r["details"] == 80 and r["outside"] == 10
    assert compute_remaining(100, r["consumed"]) == 10

def test_rattrapage_new_disbursement_attached_to_project():
    txs = [tx("x", 100000), tx("y", 50000)]
    assert compute_consumed(txs)["consumed"] == 150000
    assert compute_remaining(200000, 150000) == 50000


def test_archived_outside_excluded():
    txs = [tx("o", 20, is_archived=True)]
    assert compute_consumed(txs)["consumed"] == 0


def test_zero_budget_no_advance_and_equal_advance_allowed():
    with pytest.raises(ValueError):
        validate_advance(0, 1)
    assert validate_advance(100, 100) is True


def test_first_expense_sets_zero_budget_only_once():
    assert zero_budget_first_expense(0, 250) == 250
    assert zero_budget_first_expense(200, 250) == 200


def test_expense_beyond_100_requires_approval_each_time():
    project = {"id": 1, "budget_initial_xof": 100}
    first = would_exceed_budget([tx("x", 100)], project, 5)
    assert first["rate"] == 105 and needs_approval(first["rate"]) is True
    second = would_exceed_budget([tx("x", 100), tx("y", 5)], project, 3)
    assert second["rate"] == 108 and needs_approval(second["rate"]) is True


def test_approval_eligibility_created_by_admin_only_admin():
    project = {"created_by_admin": True}
    members = [{"user_id": 1, "role": "owner"}, {"user_id": 2, "role": "editor"}]
    users = {1: {"is_admin": False}, 2: {"is_admin": True}}
    assert eligible_approvers(project, members, users) == {2}


def test_approval_eligibility_admin_and_owner_single_approval():
    project = {"created_by_admin": False}
    members = [{"user_id": 1, "role": "owner"}, {"user_id": 2, "role": "editor"}]
    users = {1: {"is_admin": True}, 2: {"is_admin": False}}
    # L'utilisateur 1 cumule admin + owner : une seule approbation suffit.
    assert eligible_approvers(project, members, users) == {1}
    assert validate_approval({"approved_by": 1}, {1}) is True
    assert validate_approval({"approved_by": 2}, {1}) is False
    assert validate_approval(None, {1}) is False


def test_threshold_project_overrides_global():
    assert effective_overrun_threshold({"overrun_threshold_pct": 5}, 10) == 5
    assert effective_overrun_threshold({}, 15) == 15
    assert effective_overrun_threshold({}) == 10


def test_alerts_80_and_overrun_threshold_inclusive():
    assert alert_level(79.99, 10) is None
    assert alert_level(80, 10) == "warning"
    assert alert_level(109.99, 10) == "warning"
    assert alert_level(110, 10) == "overrun"
    assert alert_level(114.99, 15) == "warning"
    assert alert_level(115, 15) == "overrun"
    assert alert_level(117, 15) == "overrun"
    assert alert_level(100, 0) == "overrun"
    # Nouvelle alerte à chaque dépense au-delà du seuil, même après validation.
    assert should_alert_on_new_expense(111, 10) == "overrun"
    assert should_alert_on_new_expense(112, 10) == "overrun"
    assert alert_level(None) is None


def test_usage_rate_real_and_undefined():
    assert usage_rate(120, 100) == 120.0
    assert usage_rate(5, 0) is None


def _tree():
    return [
        {"id": "A", "parent_id": None, "is_archived": False, "archived_batch": None},
        {"id": "B", "parent_id": "A", "is_archived": False, "archived_batch": None},
        {"id": "C", "parent_id": "B", "is_archived": True, "archived_batch": "old"},
        {"id": "D", "parent_id": "A", "is_archived": False, "archived_batch": None},
    ]


def test_archive_cascade_only_active_descendants():
    plan = plan_archive(_tree(), "A")
    assert {p["id"] for p in plan["archive"]} == {"A", "B", "D"}
    assert {p["id"] for p in plan["already_archived"]} == {"C"}


def test_restore_only_same_batch():
    tree = _tree()
    tree[0].update(is_archived=True, archived_batch="batch-1")
    tree[1].update(is_archived=True, archived_batch="batch-1")
    tree[3].update(is_archived=True, archived_batch="batch-1")
    plan = plan_restore(tree, "A")
    assert {p["id"] for p in plan["restore"]} == {"A", "B", "D"}
    assert {p["id"] for p in plan["keep_archived"]} == {"C"}


def test_restore_child_alone_becomes_root():
    tree = _tree()
    tree[0]["is_archived"] = True
    tree[1]["is_archived"] = True
    assert restore_child_parent(tree, "B") is None
    tree[0]["is_archived"] = False
    assert restore_child_parent(tree, "B") == "A"


def test_restore_exceeds_parent():
    assert restore_exceeds_parent(200, 150, 60)["exceeds"] is True
    assert restore_exceeds_parent(200, 100, 50)["exceeds"] is False


def test_eur_parity_and_usd_business_day_fallback():
    r = resolve_rate("EUR", date(2026, 12, 31))
    assert r["rate"] == 655.957 and r["source"] == "parite_eur"
    assert previous_business_day(date(2026, 12, 31)) == date(2026, 12, 31)  # jeudi
    assert previous_business_day(date(2027, 1, 3)) == date(2027, 1, 1)   # dimanche -> vendredi
    stored = {date(2026, 12, 30): 620.0}
    r = resolve_rate("USD", date(2026, 12, 31), stored)
    assert r["rate"] == 620.0 and r["stale"] is True and r["warning"]
    r = resolve_rate("USD", date(2026, 12, 30), stored)
    assert r["rate"] == 620.0 and r["stale"] is False


def test_freeze_on_edit_and_bank_rate():
    existing = {"amount_original": 10, "currency_original": "USD", "transaction_date": "2026-12-01",
                "exchange_rate_used": 623.0, "amount_xof": 6230.0}
    kept = freeze_on_edit(existing, {"description": "modif"})
    assert kept["exchange_rate_used"] == 623.0 and kept["amount_xof"] == 6230.0
    bank = freeze_on_edit(existing, {"exchange_rate": 630.0})
    assert bank["exchange_rate_used"] == 630.0 and bank["amount_xof"] == 6300.0
    assert bank["rate_source"] == "bank"


def test_round_franc():
    from budget_rules import round_franc
    assert round_franc(1234.4) == 1234
    assert round_franc(1234.5) == 1235
    assert round_franc(1234.6) == 1235

def test_unknown_currency_refused():
    assert resolve_rate("GBP", date(2026, 12, 31))["rate"] is None

def test_archive_cascade_a_b_c_restore_only_batch():
    tree = [
        {"id": "A", "parent_id": None, "is_archived": False, "archived_batch": None},
        {"id": "B", "parent_id": "A", "is_archived": False, "archived_batch": None},
        {"id": "C", "parent_id": "B", "is_archived": False, "archived_batch": None},
    ]
    assert {p["id"] for p in plan_archive(tree, "A")["archive"]} == {"A", "B", "C"}
    tree[1].update(is_archived=True, archived_batch="old"); tree[2].update(is_archived=True, archived_batch="old")
    plan = plan_archive(tree, "A")
    assert {p["id"] for p in plan["archive"]} == {"A"}
    assert {p["id"] for p in plan["already_archived"]} == {"B", "C"}
    tree[0].update(is_archived=True, archived_batch="now")
    plan = plan_restore(tree, "A")
    assert {p["id"] for p in plan["restore"]} == {"A"}
    assert {p["id"] for p in plan["keep_archived"]} == {"B", "C"}

def test_operation_fingerprint_distinguishes_same_amount():
    from budget_rules import operation_fingerprint
    base = {"op": "create", "project_id": 1, "description": "A", "amount_original": 20, "currency_original": "XOF", "transaction_date": "2026-12-01"}
    assert operation_fingerprint(base) == operation_fingerprint(dict(base))
    assert operation_fingerprint(base) != operation_fingerprint({**base, "description": "B"})
    assert operation_fingerprint(base) != operation_fingerprint({**base, "transaction_date": "2026-12-02"})
    assert operation_fingerprint(base) != operation_fingerprint({**base, "project_id": 2})
    assert operation_fingerprint(base) != operation_fingerprint({**base, "amount_original": 21})

def test_reattach_exceeds_budget_90_plus_20():
    project = {"id": 1, "budget_initial_xof": 100}
    result = would_exceed_budget([tx("x", 90)], project, 20)
    assert result["consumed"] == 110 and result["rate"] == pytest.approx(110.0)
    assert needs_approval(result["rate"]) is True
