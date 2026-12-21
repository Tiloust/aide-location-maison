from datetime import date
from decimal import Decimal
import pytest
from app.rules import receipts, charges, irl, tax, documents_core as dc, unpaid, calendar as cal, zoning


def test_partial_payment_is_recu_not_quittance():
    assert receipts.document_kind(665, 500) == "recu"
    assert receipts.document_kind(665, 0) == "avis_echeance"
    assert receipts.document_kind(665, 665) == "quittance"
    with pytest.raises(receipts.ReceiptError):
        receipts.ensure_can_issue("quittance", 665, 500)
    receipts.ensure_can_issue("recu", 665, 500)
    assert receipts.document_number("recu", "2026-11", 2) == "R-2026-11-002"


def test_no_email_without_consent():
    r = receipts.delivery_channel(False)
    assert r["channel"] == "courrier" and r["alert"]
    assert receipts.delivery_channel(True)["channel"] == "email"


def test_prorata_regularisation_decret_87_713():
    lines = [
        {"label": "Eau froide", "amount": 240},
        {"label": "Taxe ordures ménagères (TEOM)", "amount": 210},
        {"label": "Taxe foncière (hors TEOM)", "amount": 640},
        {"label": "Assurance PNO", "amount": 195},
        {"label": "Frais d'agence / gestion locative", "amount": 300},
    ]
    # entrée au 1er juillet : 184 jours sur 365
    res = charges.regularize(lines, 55, date(2026, 1, 1), date(2026, 12, 31), occ_start=date(2026, 7, 1))
    assert res["occupation_days"] == 184 and res["period_days"] == 365
    assert res["recoverable_full_year"] == Decimal("450.00")
    assert res["recoverable_tenant_share"] == Decimal("226.85")
    labels = {b["label"] for b in res["blocked"]}
    assert {"Taxe foncière (hors TEOM)", "Assurance PNO", "Frais d'agence / gestion locative"} <= labels
    assert res["balance"] == res["recoverable_tenant_share"] - res["provisions_paid"]


@pytest.mark.parametrize("label", ["Taxe foncière", "Assurance PNO", "Frais d'agence", "Honoraires de gestion", "Ravalement façade"])
def test_blocked_charges(label):
    assert charges.classify_charge(label).recoverable is False


def test_furnished_flat_rate_not_regularisable():
    r = charges.regularize([{"label": "Eau froide", "amount": 100}], 60, date(2026, 1, 1), date(2026, 12, 31), furnished_flat_rate=True)
    assert r["regularisable"] is False


def test_irl_t3_2026_and_dpe_g_freeze():
    r = irl.revise_rent(610, "148.06", "145.17", dpe="D")
    assert r["new_rent_max"] == Decimal("622.14") and r["allowed"]
    g = irl.revise_rent(610, "148.06", "145.17", dpe="G")
    assert g["allowed"] is False and g["applicable_rent"] == Decimal("610.00")
    st = irl.dpe_status("G", date(2026, 12, 21))
    assert st["decent"] is False and st["rent_freeze"]
    assert irl.dpe_status("F", date(2026, 12, 21))["banned_from"] == "2028-01-01"
    assert irl.dpe_status("E", date(2026, 12, 21))["banned_from"] == "2034-01-01"


def test_irl_deadline_alert():
    r = irl.revise_rent(500, 148.06, 145.17, revision_due=date(2025, 3, 1), today=date(2026, 12, 21))
    assert any("1 an" in a for a in r["alerts"])


def test_micro_foncier_vs_reel_2044():
    low = tax.compare_foncier(9000, 1000, 500)
    assert low["micro_foncier"]["eligible"] and low["recommended"] == "micro_foncier"
    heavy = tax.compare_foncier(9000, 7000, 3000)
    assert heavy["recommended"] == "reel_2044"
    big = tax.compare_foncier(16000, 1000, 0)
    assert big["micro_foncier"]["eligible"] is False
    d = tax.compare_foncier(5000, 20000, 0)
    assert d["reel_2044"]["deficit_imputable_revenu_global"] == Decimal("10700.00")
    d2 = tax.compare_foncier(5000, 20000, 0, energy_renovation=True)
    assert d2["reel_2044"]["deficit_imputable_revenu_global"] == Decimal("15000.00")


def test_lmnp_micro_bic_2026():
    assert tax.compare_lmnp(20000)["micro_bic"]["eligible"]
    assert tax.compare_lmnp(20000)["micro_bic"]["abattement_pct"] == 50
    assert not tax.compare_lmnp(20000, tourism="non_classe")["micro_bic"]["eligible"]
    assert tax.compare_lmnp(10000, tourism="non_classe")["micro_bic"]["abattement_pct"] == 30
    assert not tax.compare_lmnp(80000)["micro_bic"]["eligible"]


def test_sha256_duplicate_upload():
    known = set()
    pdf = b"%PDF-1.4 test"
    a = dc.register_upload("Relevé syndic.pdf", "application/pdf", pdf, known)
    b = dc.register_upload("copie.pdf", "application/pdf", pdf, known)
    assert a["duplicate"] is False and b["duplicate"] is True and a["sha256"] == b["sha256"]
    with pytest.raises(dc.UploadError):
        dc.register_upload("x.pdf", "application/zip", pdf, known)
    assert dc.sanitize_filename("../../etc/passwd") == "passwd"
    assert ".." not in dc.sanitize_filename("..\\..\\win.ini")


def test_zone_not_hardcoded():
    table = {"31555": {"status": "tendue", "source": "annexe"}}
    assert zoning.resolve_zone("31555", table)["status"] == "tendue"
    z = zoning.resolve_zone("31396", table)
    assert z["status"] == "inconnu" and z["needs_verification"]


def test_unpaid_and_calendar():
    assert unpaid.stage_for(5)["stage"] == "rappel_courtois"
    assert unpaid.stage_for(31)["stage"] == "commandement_payer"
    assert unpaid.clause_delay(date(2024, 1, 1))["delay"] == "6 semaines"
    assert unpaid.clause_delay(date(2022, 1, 1))["delay"] == "2 mois"
    t = date(2026, 12, 21)
    assert cal.countdown(date(2026, 12, 24), t)["label"] == "J-3"
    assert cal.countdown(t, t)["label"] == "Aujourd'hui"
    assert cal.countdown(date(2026, 12, 20), t)["level"] == "urgent"
    assert "BEGIN:VCALENDAR" in cal.to_ics([{"title": "Test", "date": t}])
