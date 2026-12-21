"""Exécution des actions MCP sensibles APRÈS validation humaine dans locus.html (statut pending_approval)."""
from __future__ import annotations
from datetime import date, datetime
from sqlalchemy import select
from ..models import ChargeOwner, ChargeRecoverable, Document, Lease, MuseMemory, PendingAction, Property, RentCall, Reminder
from ..rules import charges as ch, receipts as rr
from . import eml, pdfgen, audit

SENSITIVE = {"draft_receipt_email", "prepare_unpaid_reminder", "save_muse_memory", "classify_document", "create_reminder", "propose_charge_entry"}


def queue(db, tool: str, payload: dict) -> dict:
    if tool not in SENSITIVE:
        raise ValueError("Outil non sensible")
    a = PendingAction(tool=tool, payload=payload)
    db.add(a); db.flush()
    audit.log(db, "mcp", f"queued:{tool}", str(payload)[:500])
    return {"status": "pending_approval", "approval_id": a.id,
            "message": "Action en attente : l'utilisateur doit la valider dans locus.html (Documents & Muse > Validations)."}


def execute(db, a: PendingAction) -> None:
    p, t = a.payload, a.tool
    if t == "save_muse_memory":
        db.add(MuseMemory(title=p["title"], text=p["text"], scope=p.get("scope", "general"), property_id=p.get("property_id")))
    elif t == "create_reminder":
        db.add(Reminder(id=f"mcp-{a.id}", title=p["title"], due_date=date.fromisoformat(p["date"]), property_id=p.get("property_id", "all"), category=p.get("category", "Général")))
    elif t == "classify_document":
        d = db.get(Document, int(p["document_id"]))
        if d:
            d.detected_kind = p["kind"]; d.status = "processed"
    elif t == "propose_charge_entry":
        cid = f"mcp-{a.id}"
        db.add(ChargeOwner(id=cid, property_id=p["property_id"], label=p["label"], amount=float(p["amount"]), nature=p.get("nature", "")))
        db.flush()
        c = ch.classify_charge(p["label"])
        db.add(ChargeRecoverable(charge_owner_id=cid, decree_category=c.category, recoverable=c.recoverable, rate_pct=c.rate, note=c.note))
    elif t == "draft_receipt_email":  # brouillon .eml uniquement, aucun envoi
        rc = db.get(RentCall, p["rent_call_id"])
        lease = db.scalar(select(Lease).where(Lease.property_id == rc.property_id).order_by(Lease.id.desc()))
        paid = sum(x.amount for x in rc.payments)
        kind = rr.document_kind(rc.rent_hc + rc.charges, paid)
        pdf = pdfgen.rent_document(kind, rc.doc_number or f"{rr.PREFIX[kind]}-{rc.period}-001", rc.period, {}, {"name": lease.tenant.name if lease.tenant else ""},
                                   rc.rent_hc, rc.charges, paid, electronic=lease.electronic_delivery_consent)
        m = eml.build_eml(lease.tenant.email if lease.tenant else "", f"{rr.LABEL[kind].title()} {rc.period}", p.get("body", "Veuillez trouver ci-joint votre document."), pdf)
        eml.save_draft(m, f"draft-{a.id}.eml")
    elif t == "prepare_unpaid_reminder":
        db.add(Reminder(id=f"mcp-{a.id}", title=f"Relance impayé préparée - {p.get('rent_call_id','')}", due_date=date.today(), category="Impayés", property_id=p.get("property_id", "all")))
