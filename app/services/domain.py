"""Services métier partagés par l'API REST et les outils MCP."""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from sqlalchemy import select, func
from ..models import (ChargeOwner, ChargeRecoverable, Document, IrlIndex, LedgerEntry, LegalWatchItem, Lease, MuseMemory, Property, RentCall,
                      Reminder, ZoneReference)
from ..rules import calendar as cal, charges as ch, irl as irlr, receipts as rr, tax, unpaid, zoning


def jsonable(o):
    if isinstance(o, Decimal):
        return float(o)
    if isinstance(o, dict):
        return {k: jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, date):
        return o.isoformat()
    return o


def zone_table(db) -> dict:
    return {z.insee: {"status": z.status, "source": z.source} for z in db.scalars(select(ZoneReference))}


def list_properties(db) -> list[dict]:
    out = []
    for p in db.scalars(select(Property)):
        lease = db.scalar(select(Lease).where(Lease.property_id == p.id).order_by(Lease.id.desc()))
        z = zoning.resolve_zone(p.insee, zone_table(db), p.rent_control)
        out.append({"id": p.id, "name": p.name, "city": p.city, "postal": p.postal, "insee": p.insee, "type": p.rental_type,
                    "dpe": irlr.dpe_status(p.dpe_letter, date.today()), "zone": z,
                    "rent_hc": lease.rent_hc if lease else None, "charges": lease.charges_amount if lease else None,
                    "tenant": lease.tenant.name if lease and lease.tenant else None})
    return out


def calendar_countdown(db, today: date | None = None, include_done=False) -> list[dict]:
    today = today or date.today()
    q = select(Reminder).where(Reminder.pending_approval == False).order_by(Reminder.due_date)  # noqa: E712
    out = []
    for r in db.scalars(q):
        if r.done and not include_done:
            continue
        due = r.postponed_to or r.due_date
        out.append({"id": r.id, "title": r.title, "date": due.isoformat(), "property_id": r.property_id, "category": r.category,
                    **cal.countdown(due, today, r.done)})
    return out


def rent_status(db, period: str | None = None, today: date | None = None) -> list[dict]:
    today = today or date.today()
    out = []
    q = select(RentCall).order_by(RentCall.period.desc())
    if period:
        q = q.where(RentCall.period == period)
    for rc in db.scalars(q):
        paid = round(sum(x.amount for x in rc.payments), 2)
        total = round(rc.rent_hc + rc.charges, 2)
        kind = rr.document_kind(total, paid)
        y, m = map(int, rc.period.split("-"))
        late = (today - date(y, m, 5)).days if kind != "quittance" else 0
        out.append({"id": rc.id, "property_id": rc.property_id, "period": rc.period, "total": total, "paid": paid, "remaining": round(total - paid, 2),
                    "document": kind, "number": rc.doc_number, "days_late": max(0, late),
                    "unpaid_stage": unpaid.stage_for(max(0, late)) if kind != "quittance" and late > 0 else None})
    return out


def irl_latest(db):
    return db.scalar(select(IrlIndex).where(IrlIndex.zone == "Hexagone").order_by(IrlIndex.year.desc(), IrlIndex.quarter.desc()))


def irl_value(db, year: int, quarter: str, zone="Hexagone"):
    row = db.scalar(select(IrlIndex).where(IrlIndex.year == year, IrlIndex.quarter == quarter, IrlIndex.zone == zone))
    return row.value if row else None


def calculate_irl(db, property_id: str, new_year: int | None = None, new_quarter: str | None = None, today: date | None = None) -> dict:
    today = today or date.today()
    p = db.get(Property, property_id)
    lease = db.scalar(select(Lease).where(Lease.property_id == property_id).order_by(Lease.id.desc()))
    if not p or not lease:
        raise KeyError("Bien ou bail introuvable")
    new = db.scalar(select(IrlIndex).where(IrlIndex.year == new_year, IrlIndex.quarter == new_quarter, IrlIndex.zone == "Hexagone")) if new_year else irl_latest(db)
    due = None
    if lease.effective_date:
        due = date(today.year, lease.effective_date.month, min(lease.effective_date.day, 28))
        if due > today:
            due = date(today.year - 1, due.month, due.day)
    res = irlr.revise_rent(lease.rent_hc, new.value, lease.irl_ref_value, p.dpe_letter, due, today)
    res.update({"irl_new": new.value, "irl_new_label": f"{new.quarter} {new.year}", "irl_ref": lease.irl_ref_value, "ref_quarter": lease.irl_quarter,
                "next_publication": irlr.NEXT_PUBLICATION})
    return jsonable(res)


def simulate_regularization(db, property_id: str, start: date, end: date, occ_start: date | None = None, occ_end: date | None = None,
                            months_paid: float | None = None) -> dict:
    lease = db.scalar(select(Lease).where(Lease.property_id == property_id).order_by(Lease.id.desc()))
    lines = []
    for co in db.scalars(select(ChargeOwner).where(ChargeOwner.property_id == property_id)):
        rec = db.scalar(select(ChargeRecoverable).where(ChargeRecoverable.charge_owner_id == co.id))
        lines.append({"label": co.label, "amount": co.amount, "share": co.share_pct, "recoverable": rec.recoverable if rec else None})
    res = ch.regularize(lines, lease.charges_amount if lease else 0, start, end, occ_start or (lease.effective_date if lease else None), occ_end or (lease.exit_date if lease else None),
                        furnished_flat_rate=bool(lease and lease.charges_mode == "forfait"), months_paid=months_paid)
    res["deadlines"] = ch.legal_deadlines(date.today())
    return jsonable(res)


def accounting(db, year: int, property_id: str | None = None) -> dict:
    rows = [e for e in db.scalars(select(LedgerEntry).where(LedgerEntry.pending_approval == False))  # noqa: E712
            if e.entry_date.year == year and (not property_id or e.property_id in (property_id, "all"))]
    months = [{"month": i + 1, "income": 0.0, "expense": 0.0} for i in range(12)]
    by_prop: dict[str, float] = {}
    by_cat: dict[str, float] = {}
    for e in rows:
        m = months[e.entry_date.month - 1]
        if e.kind == "Recette":
            m["income"] += e.amount
            by_prop[e.property_id] = by_prop.get(e.property_id, 0) + e.amount
        else:
            m["expense"] += e.amount
            by_cat[e.cat_2044 or "autre"] = by_cat.get(e.cat_2044 or "autre", 0) + e.amount
    run = 0.0
    inc_c = exp_c = 0.0
    for m in months:
        run += m["income"] - m["expense"]; inc_c += m["income"]; exp_c += m["expense"]
        m.update(net=round(m["income"] - m["expense"], 2), cumulative_net=round(run, 2), cumulative_income=round(inc_c, 2), cumulative_expense=round(exp_c, 2))
    return {"year": year, "monthly_cashflow": months, "cumulative": {"income": round(inc_c, 2), "expense": round(exp_c, 2), "saved": round(run, 2)},
            "by_property": by_prop, "by_category": by_cat}


def tax_summary(db, year: int, energy_renovation: bool = False) -> dict:
    out = {"year": year, "properties": [], "disclaimer": tax.DISCLAIMER}
    for p in db.scalars(select(Property)):
        rows = [e for e in db.scalars(select(LedgerEntry).where(LedgerEntry.property_id == p.id)) if e.entry_date.year == year]
        rents = sum(e.amount for e in rows if e.kind == "Recette")
        interest = sum(e.amount for e in rows if e.cat_2044 == "250")
        other = sum(e.amount for e in rows if e.kind == "Dépense déductible" and e.cat_2044 != "250")
        if p.rental_type == "meuble":
            out["properties"].append({"id": p.id, "name": p.name, "regime": "LMNP", **jsonable(tax.compare_lmnp(rents, other, interest))})
        else:
            out["properties"].append({"id": p.id, "name": p.name, "regime": "Foncier", **jsonable(tax.compare_foncier(rents, other, interest, energy_renovation))})
    return out


def search_documents(db, query: str, limit: int = 20) -> list[dict]:
    like = f"%{query}%"
    q = select(Document).where((Document.name.ilike(like)) | (Document.extracted_text.ilike(like)) | (Document.summary.ilike(like))).limit(limit)
    return [{"id": d.id, "name": d.name, "kind": d.detected_kind, "status": d.status, "summary": d.summary} for d in db.scalars(q)]


def read_memory(db, property_id: str | None = None) -> list[dict]:
    q = select(MuseMemory).where(MuseMemory.pending_approval == False)  # noqa: E712
    if property_id:
        q = q.where(MuseMemory.property_id == property_id)
    return [{"id": m.id, "title": m.title, "text": m.text, "scope": m.scope, "property_id": m.property_id} for m in db.scalars(q)]


def watch_updates(db, unread_only=False, limit=30) -> list[dict]:
    q = select(LegalWatchItem).order_by(LegalWatchItem.id.desc()).limit(limit)
    if unread_only:
        q = q.where(LegalWatchItem.read == False)  # noqa: E712
    return [{"id": w.id, "source": w.source, "title": w.title, "summary": w.summary, "impact": w.impact_level, "url": w.url, "read": w.read} for w in db.scalars(q)]


def context_bundle(db, year: int | None = None) -> dict:
    year = year or date.today().year
    return jsonable({"generated": date.today().isoformat(), "properties": list_properties(db), "countdown": calendar_countdown(db)[:15],
                     "rents": rent_status(db)[:12], "tax": tax_summary(db, year), "memory": read_memory(db), "watch": watch_updates(db, True, 10)})
