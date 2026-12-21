"""Données de démonstration [EXEMPLE] : Nailloux 31560 + Toulouse 31000. Idempotent."""
from __future__ import annotations
from datetime import date
from sqlalchemy import select
from .models import IrlIndex, KV, Property, ZoneReference
from .rules import irl as irlr, zoning
from .services import state_sync


def seed_reference(db) -> None:
    for y, q, v, yoy, jo in irlr.IRL_SEED:
        if not db.scalar(select(IrlIndex.id).where(IrlIndex.year == y, IrlIndex.quarter == q, IrlIndex.zone == "Hexagone")):
            db.add(IrlIndex(year=y, quarter=q, zone="Hexagone", value=float(v), yoy_pct=float(yoy), jo_date=date.fromisoformat(jo)))
    for z in zoning.ZONE_SEED:
        if not db.get(ZoneReference, z["insee"]):
            db.add(ZoneReference(insee=z["insee"], commune=z["commune"], status=z["status"], source=z["source"]))


def demo_state() -> dict:
    t = "[EXEMPLE] "
    def rc(pid, per, hc, ch, paid, pay=""):
        return {"id": f"rc-{pid[0]}-{per[-2:]}", "propertyId": pid, "period": per, "rentHC": hc, "charges": ch, "paid": paid, "status": "", "payDate": pay}
    props = [
        {"id": "nailloux", "name": t + "T2 - Nailloux", "city": "Nailloux", "postal": "31560", "address": "14 Rue de la République", "insee": "", "surface": 48, "type": "Nu",
         "leaseDate": "2024-03-01", "irlQuarter": "T4", "irlRefVal": 142.06, "rentHC": 540, "chargesProv": 55, "deposit": 540, "dueDay": 5,
         "tenantName": t + "Camille Laurent", "tenantEmail": "camille.laurent@example.fr", "tenantPhone": "06 00 00 00 01", "guarantor": "Caution familiale",
         "formerOwner": "Ancien propriétaire - bien acquis sous loi ALUR (à documenter)", "tightZone": False,
         "tightZoneNote": "Zonage à vérifier par code INSEE (table de référence) - non codé en dur.", "dpe": "D", "dpeExpiry": "2034-02-14",
         "pnoExpiry": "2027-03-01", "mrhExpiry": "2026-12-22", "art21Consent": False, "taxRegime": "Réel (2044)", "contacts": {"syndic": "Cabinet [EXEMPLE]"}},
        {"id": "toulouse", "name": t + "Studio meublé - Toulouse", "city": "Toulouse", "postal": "31000", "address": "22 Rue des Filatiers", "insee": "31555", "surface": 24,
         "type": "Meublé LMNP", "leaseDate": "2025-09-01", "irlQuarter": "T2", "irlRefVal": 146.68, "rentHC": 610, "chargesProv": 60, "deposit": 1220, "dueDay": 5,
         "tenantName": t + "Thomas Morel", "tenantEmail": "thomas.morel@example.fr", "tenantPhone": "06 00 00 00 02", "guarantor": "Garantie Visale",
         "tightZone": True, "tightZoneNote": "Voir table de référence (code INSEE 31555).", "dpe": "E", "dpeExpiry": "2033-11-10",
         "pnoExpiry": "2027-09-01", "mrhExpiry": "2027-08-31", "art21Consent": True, "art21Date": "2025-09-01", "art21Proof": "Clause signée au bail [EXEMPLE]", "taxRegime": "LMNP", "contacts": {}},
    ]
    receipts = [rc("nailloux", f"2026-{m}", 540, 55, 595, f"2026-{m}-04") for m in ("10", "11", "12")] + \
               [rc("toulouse", "2026-10", 610, 60, 670, "2026-10-05"), rc("toulouse", "2026-11", 610, 60, 670, "2026-11-06"), rc("toulouse", "2026-12", 610, 60, 0)]
    for i, r in enumerate(receipts):
        r["id"] = f"rc-demo-{i}"
    charges = [
        {"id": "ci-1", "propertyId": "nailloux", "label": "Taxe ordures ménagères (TEOM)", "cat": "TEOM", "amount": 218, "share": 100},
        {"id": "ci-2", "propertyId": "nailloux", "label": "Eau froide", "cat": "Eau", "amount": 264, "share": 100},
        {"id": "ci-3", "propertyId": "nailloux", "label": "Électricité parties communes", "cat": "Énergie", "amount": 96, "share": 100},
        {"id": "ci-4", "propertyId": "nailloux", "label": "Honoraires syndic", "cat": "Syndic", "amount": 310, "share": 100},
        {"id": "ci-5", "propertyId": "nailloux", "label": "Taxe foncière (hors TEOM)", "cat": "Impôt", "amount": 640, "share": 100},
        {"id": "ci-6", "propertyId": "toulouse", "label": "Assurance PNO", "cat": "Assurance", "amount": 120, "share": 100},
    ]
    ledger = [{"id": f"ln-{m}", "date": f"2026-{m}-05", "propertyId": "nailloux", "type": "Recette", "cat2044": "211", "label": f"Loyer {m}/2026 {t}", "amount": 595} for m in
              ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10", "11", "12")]
    ledger += [{"id": "ld-1", "date": "2026-03-18", "propertyId": "nailloux", "type": "Dépense déductible", "cat2044": "223", "label": "Assurance PNO " + t, "amount": 185},
               {"id": "ld-2", "date": "2026-10-14", "propertyId": "nailloux", "type": "Dépense déductible", "cat2044": "227", "label": "Taxe foncière " + t, "amount": 640}]
    rems = [{"id": "rem-1", "title": "Relance aimable loyer décembre", "date": "2026-12-21", "propertyId": "toulouse", "category": "Impayés", "done": False, "notes": "", "link": "loyers"},
            {"id": "rem-2", "title": "Attestation MRH locataire", "date": "2026-12-22", "propertyId": "nailloux", "category": "Bail", "done": False, "notes": "", "link": "biens"}]
    return {"properties": props, "receipts": receipts, "chargeItems": charges, "ledger": ledger, "reminders": rems,
            "regPeriod": {"start": "2026-01-01", "end": "2026-12-31"}}


def seed_demo(db) -> bool:
    if db.scalar(select(Property.id).limit(1)):
        return False
    state_sync.import_state(db, demo_state())
    return True
