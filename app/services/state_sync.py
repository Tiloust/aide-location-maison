"""Pont locus.html <-> SQLite : export/import de l'état au format exact de localStorage (clé locus_v3_state).
Le dict front complet est conservé dans properties.extra['front'] pour ne perdre aucun champ."""
from __future__ import annotations
from datetime import date, datetime
from sqlalchemy import delete, select
from ..models import (ChargeOwner, ChargeRecoverable, Document, KV, LedgerEntry, LegalWatchItem, Lease, MuseInboxThread, MuseMemory, AuditLog,
                      Payment, Property, RentCall, Reminder, Tenant)
from ..rules import charges as ch, receipts as rr, calendar as cal

TODAY_FALLBACK = date.today


def d(v):
    if not v:
        return None
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def iso(v):
    return v.isoformat() if v else ""


def fr(v):
    return v.strftime("%d/%m/%Y") if v else ""


# ---------------- EXPORT ----------------
def export_state(db, today: date | None = None) -> dict:
    today = today or TODAY_FALLBACK()
    kv = {k.key: k.value for k in db.scalars(select(KV))}
    props = []
    for p in db.scalars(select(Property).order_by(Property.created_at)):
        lease = db.scalar(select(Lease).where(Lease.property_id == p.id).order_by(Lease.id.desc()))
        t = lease.tenant if lease else None
        front = dict(p.extra.get("front", {}))
        front.update({
            "id": p.id, "name": p.name, "city": p.city, "postal": p.postal, "address": p.address, "insee": p.insee, "surface": p.surface,
            "type": front.get("type") or ("Meublé LMNP" if p.rental_type == "meuble" else "Nu"), "taxRegime": p.tax_regime,
            "dpe": p.dpe_letter, "dpeExpiry": iso(p.dpe_expiry), "tightZone": p.tight_zone, "tightZoneNote": p.tight_zone_note,
            "formerOwner": p.former_owner_info, "pnoExpiry": iso(p.pno_expiry),
        })
        if lease:
            front.update({"leaseDate": iso(lease.effective_date), "irlQuarter": lease.irl_quarter, "irlRefVal": lease.irl_ref_value,
                          "rentHC": lease.rent_hc, "chargesProv": lease.charges_amount, "deposit": lease.deposit, "dueDay": lease.due_day,
                          "guarantor": lease.guarantor, "mrhExpiry": iso(lease.mrh_expiry), "art21Consent": lease.electronic_delivery_consent,
                          "art21Date": iso(lease.electronic_consent_date), "art21Proof": lease.electronic_consent_proof})
        if t:
            front.update({"tenantName": t.name, "tenantEmail": t.email, "tenantPhone": t.phone})
        props.append(front)

    receipts = []
    for rc in db.scalars(select(RentCall).order_by(RentCall.period)):
        paid = round(sum(x.amount for x in rc.payments), 2)
        total = round(rc.rent_hc + rc.charges, 2)
        last = max((x.paid_on for x in rc.payments if x.paid_on), default=None)
        kind = rr.document_kind(total, paid)
        if kind == "quittance":
            status = "Payé"
        elif kind == "recu":
            status = "Partiel"
        else:
            y, m = map(int, rc.period.split("-"))
            status = "En retard" if date(y, m, 5) < today and (y, m) <= (today.year, today.month) else "En attente"
        receipts.append({"id": rc.id, "propertyId": rc.property_id, "period": rc.period, "rentHC": rc.rent_hc, "charges": rc.charges,
                         "paid": paid, "status": status, "payDate": iso(last), "docKind": kind, "docNumber": rc.doc_number,
                         "sendStatus": rc.send_status})

    items = []
    for co in db.scalars(select(ChargeOwner)):
        rec = db.scalar(select(ChargeRecoverable).where(ChargeRecoverable.charge_owner_id == co.id))
        items.append({"id": co.id, "propertyId": co.property_id, "label": co.label, "cat": co.nature, "amount": co.amount,
                      "share": co.share_pct, "kind": "recup" if (rec and rec.recoverable) else "proprio",
                      "decree": rec.decree_category if rec else "", "note": rec.note if rec else ""})

    ledger = [{"id": l.id, "date": iso(l.entry_date), "propertyId": l.property_id, "type": l.kind, "cat2044": l.cat_2044,
               "label": l.label, "amount": l.amount} for l in db.scalars(select(LedgerEntry).order_by(LedgerEntry.entry_date))]
    rems = [{"id": r.id, "title": r.title, "date": iso(r.postponed_to or r.due_date), "propertyId": r.property_id, "category": r.category,
             "done": r.done, "notes": r.notes, "link": r.link} for r in db.scalars(select(Reminder).where(Reminder.pending_approval == False))]  # noqa: E712

    docs, chat = [], []
    for dc_ in db.scalars(select(Document).order_by(Document.id.desc())):
        docs.append({"id": f"doc-{dc_.id}", "name": dc_.name, "size": f"{round(dc_.size/1024)} Ko", "date": dc_.created_at.strftime("%Y-%m-%d") if dc_.created_at else "",
                     "status": "En attente de consigne" if dc_.status == "awaiting_instruction" else "Classé & mémorisé" if dc_.status == "processed" else dc_.status,
                     "snippet": dc_.summary, "actionTaken": dc_.action_taken, "kind": dc_.detected_kind})
    for th in db.scalars(select(MuseInboxThread).order_by(MuseInboxThread.id)):
        t0 = th.created_at.strftime("%d/%m à %H:%M") if th.created_at else ""
        chat.append({"id": f"mc-{th.id}", "role": "muse", "time": t0, "docId": f"doc-{th.document_id}" if th.document_id else None, "text": th.question})
        if th.user_response:
            chat.append({"id": f"mc-{th.id}-u", "role": "user", "time": t0, "text": th.user_response})
    mem = [{"id": f"mem-{m.id}", "title": m.title, "text": m.text, "date": m.created_at.strftime("%Y-%m-%d") if m.created_at else "",
            "pending": m.pending_approval} for m in db.scalars(select(MuseMemory).order_by(MuseMemory.id.desc()))]
    alerts = [{"id": f"wa-{w.id}", "date": fr(w.checked_at), "title": w.title, "summary": w.summary, "read": w.read, "source": w.source,
               "url": w.url, "impact": w.impact_level} for w in db.scalars(select(LegalWatchItem).order_by(LegalWatchItem.id.desc()).limit(100))]
    logs = [{"ts": a.ts.strftime("%d/%m/%Y %H:%M"), "note": a.detail} for a in db.scalars(
        select(AuditLog).where(AuditLog.action == "watch_run").order_by(AuditLog.id.desc()).limit(20))]
    ui = kv.get("ui", {})
    return {
        "view": ui.get("view", "accueil"), "selectedPropertyId": ui.get("selectedPropertyId", "all"), "simpleMode": ui.get("simpleMode", True),
        "theme": ui.get("theme", "light"), "calendarSubView": ui.get("calendarSubView", "countdown"), "calendarMonth": ui.get("calendarMonth", f"{today:%Y-%m}"),
        "calendarFilter": ui.get("calendarFilter", "tous"), "loyersTab": ui.get("loyersTab", "quittances"), "loyersMonth": ui.get("loyersMonth", f"{today:%Y-%m}"),
        "comptaTab": ui.get("comptaTab", "livre"), "comptaYear": ui.get("comptaYear", str(today.year)), "museTab": ui.get("museTab", "boite"),
        "properties": props, "reminders": rems, "receipts": receipts, "chargeItems": items,
        "regPeriod": kv.get("regPeriod", {"start": f"{today.year}-01-01", "end": f"{today.year}-12-31"}),
        "ledger": ledger, "museDocs": docs, "museChat": chat, "museMemory": mem,
        "watchConfig": kv.get("watchConfig", {"freq": "2x", "time1": "08:30", "time2": "18:30", "lastCheck": "—", "nextCheck": "—"}),
        "watchAlerts": alerts, "watchLogs": logs, "mcpConfig": kv.get("mcpConfig", {"url": "", "token": ""}),
    }


# ---------------- IMPORT ----------------
UI_KEYS = ("view", "selectedPropertyId", "simpleMode", "theme", "calendarSubView", "calendarMonth", "calendarFilter",
           "loyersTab", "loyersMonth", "comptaTab", "comptaYear", "museTab")


def _setkv(db, key, value):
    row = db.get(KV, key)
    if row:
        row.value = value
    else:
        db.add(KV(key=key, value=value))


def import_state(db, st: dict) -> dict:
    """Synchronisation complète. Refuse un état vide pour ne pas effacer la base par erreur."""
    if not st.get("properties"):
        raise ValueError("État sans bien : synchronisation refusée (protection anti-effacement).")
    _setkv(db, "ui", {k: st[k] for k in UI_KEYS if k in st})
    for k in ("regPeriod", "watchConfig"):
        if k in st:
            _setkv(db, k, st[k])
    mc = dict(st.get("mcpConfig", {}))
    mc["token"] = ""  # le jeton ne doit jamais être stocké en base ni dans le navigateur
    _setkv(db, "mcpConfig", mc)

    keep = set()
    for f in st["properties"]:
        pid = f["id"]
        keep.add(pid)
        p = db.get(Property, pid) or Property(id=pid, name=f.get("name", pid))
        p.name = f.get("name", p.name); p.address = f.get("address", ""); p.city = f.get("city", ""); p.postal = f.get("postal", "")
        p.insee = f.get("insee", p.insee or ""); p.surface = float(f.get("surface") or 0)
        p.rental_type = "meuble" if "meubl" in str(f.get("type", "")).lower() else "nu"
        p.tax_regime = f.get("taxRegime", p.tax_regime or "Réel (2044)")
        p.dpe_letter = (f.get("dpe") or "D")[:1]; p.dpe_expiry = d(f.get("dpeExpiry"))
        p.tight_zone = bool(f.get("tightZone")); p.tight_zone_note = f.get("tightZoneNote", "")
        p.former_owner_info = f.get("formerOwner", ""); p.pno_expiry = d(f.get("pnoExpiry"))
        p.extra = {"front": f}
        db.merge(p)
        db.flush()
        lease = db.scalar(select(Lease).where(Lease.property_id == pid).order_by(Lease.id.desc()))
        if not lease:
            lease = Lease(property_id=pid)
            db.add(lease)
        tn = f.get("tenantName", "")
        if tn:
            t = lease.tenant or Tenant(name=tn)
            t.name = tn; t.email = f.get("tenantEmail", ""); t.phone = f.get("tenantPhone", "")
            lease.tenant = t
        lease.lease_type = "meuble" if p.rental_type == "meuble" else "vide"
        lease.charges_mode = lease.charges_mode or "provision"
        lease.effective_date = d(f.get("leaseDate")); lease.irl_quarter = f.get("irlQuarter", "T3")
        lease.irl_ref_value = float(f.get("irlRefVal") or f.get("irlInitial") or 0)
        lease.rent_hc = float(f.get("rentHC") or 0); lease.charges_amount = float(f.get("chargesProv") or f.get("chargesProvision") or 0)
        lease.deposit = float(f.get("deposit") or 0); lease.due_day = int(f.get("dueDay") or 5)
        lease.guarantor = f.get("guarantor", ""); lease.mrh_expiry = d(f.get("mrhExpiry"))
        lease.electronic_delivery_consent = bool(f.get("art21Consent")); lease.electronic_consent_proof = f.get("art21Proof", "")
        lease.electronic_consent_date = d(f.get("art21Date"))
        db.flush()
    for p in db.scalars(select(Property)):
        if p.id not in keep:
            db.delete(p)
    db.flush()

    # appels de loyer + paiements
    keep_rc = set()
    seq: dict[str, int] = {}
    for r in st.get("receipts", []):
        keep_rc.add(r["id"])
        if r["propertyId"] not in keep:
            continue
        rc = db.get(RentCall, r["id"]) or RentCall(id=r["id"], property_id=r["propertyId"], period=r["period"])
        rc.rent_hc = float(r["rentHC"]); rc.charges = float(r["charges"]); rc.period = r["period"]; rc.property_id = r["propertyId"]
        paid = float(r.get("paid") or 0)
        total = rc.rent_hc + rc.charges
        rc.doc_kind = rr.document_kind(total, paid)
        if not rc.doc_number:
            seq[rc.period] = seq.get(rc.period, 0) + 1
            rc.doc_number = rr.document_number(rc.doc_kind, rc.period, seq[rc.period])
        db.merge(rc); db.flush()
        db.execute(delete(Payment).where(Payment.rent_call_id == rc.id))
        if paid > 0:
            db.add(Payment(rent_call_id=rc.id, amount=paid, paid_on=d(r.get("payDate")) or date.today()))
    for rc in db.scalars(select(RentCall)):
        if rc.id not in keep_rc:
            db.delete(rc)

    # charges : la classification est imposée par le décret 87-713 (le front ne peut pas forcer "récupérable")
    keep_ci = set()
    for c in st.get("chargeItems", []):
        if c["propertyId"] not in keep:
            continue
        keep_ci.add(c["id"])
        co = db.get(ChargeOwner, c["id"]) or ChargeOwner(id=c["id"], property_id=c["propertyId"], label=c["label"])
        co.label = c["label"]; co.nature = c.get("cat", ""); co.amount = float(c["amount"]); co.share_pct = float(c.get("share", 100))
        co.teom = "teom" in c["label"].lower() and "rôle" not in c["label"].lower()
        db.merge(co); db.flush()
        cl = ch.classify_charge(c["label"])
        rec = db.scalar(select(ChargeRecoverable).where(ChargeRecoverable.charge_owner_id == c["id"])) or ChargeRecoverable(charge_owner_id=c["id"])
        rec.decree_category = cl.category; rec.recoverable = cl.recoverable; rec.rate_pct = cl.rate; rec.note = cl.note
        db.add(rec)
    for co in db.scalars(select(ChargeOwner)):
        if co.id not in keep_ci:
            db.delete(co)

    keep_l = set()
    for l in st.get("ledger", []):
        keep_l.add(l["id"])
        kind = l["type"]
        db.merge(LedgerEntry(id=l["id"], property_id=l.get("propertyId", "all"), entry_date=d(l["date"]), kind=kind, cat_2044=l.get("cat2044", ""),
                             label=l["label"], amount=float(l["amount"]), deductible=(kind != "Dépense non déductible")))
    for e in db.scalars(select(LedgerEntry).where(LedgerEntry.pending_approval == False)):  # noqa: E712
        if e.id not in keep_l:
            db.delete(e)

    keep_r = set()
    for r in st.get("reminders", []):
        keep_r.add(r["id"])
        old = db.get(Reminder, r["id"])
        db.merge(Reminder(id=r["id"], title=r["title"], due_date=d(r["date"]), property_id=r.get("propertyId", "all"), category=r.get("category", "Général"),
                          done=bool(r.get("done")), notes=r.get("notes", ""), link=r.get("link", "calendrier"),
                          auto_generated=old.auto_generated if old else False))
    for r in db.scalars(select(Reminder).where(Reminder.pending_approval == False)):  # noqa: E712
        if r.id not in keep_r:
            db.delete(r)
    db.flush()
    return {"properties": len(keep), "receipts": len(keep_rc), "charges": len(keep_ci), "ledger": len(keep_l), "reminders": len(keep_r)}
