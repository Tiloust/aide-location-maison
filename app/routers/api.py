from __future__ import annotations
from datetime import date, datetime
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session
from .. import schemas
from ..config import get_settings
from ..db import get_db
from ..models import (AuditLog, Document, IrlIndex, LedgerEntry, LegalWatchItem, Lease, MuseMemory, PendingAction, Property, RentCall, Payment,
                      Reminder, ZoneReference)
from ..rules import calendar as cal, charges as ch, documents_core as dc, receipts as rr, unpaid, zoning
from ..services import audit, backup, documents, domain, eml, exports, legal_watch, pdfgen, state_sync

router = APIRouter(prefix="/api")


def _404(x, what="Ressource"):
    if x is None:
        raise HTTPException(404, f"{what} introuvable")
    return x


@router.get("/health", tags=["système"])
def health():
    return {"status": "ok", "time": datetime.now().isoformat(timespec="seconds"), "version": "1.0.0"}


# ---- pont locus.html ----
@router.get("/state", tags=["pont front"])
def get_state(db: Session = Depends(get_db)):
    return state_sync.export_state(db)


@router.put("/state", tags=["pont front"])
def put_state(state: dict, db: Session = Depends(get_db)):
    try:
        res = state_sync.import_state(db, state)
    except ValueError as e:
        raise HTTPException(422, str(e))
    audit.log(db, "user", "state_sync", str(res))
    db.commit()
    return res


# ---- biens ----
@router.get("/properties", tags=["biens"])
def properties(db: Session = Depends(get_db)):
    return domain.list_properties(db)


@router.get("/properties/{pid}/zone", tags=["biens"])
def property_zone(pid: str, db: Session = Depends(get_db)):
    p = _404(db.get(Property, pid), "Bien")
    z = zoning.resolve_zone(p.insee, domain.zone_table(db), p.rent_control)
    if z["status"] != "inconnu":
        p.tight_zone = z["status"] == "tendue"; p.tight_zone_checked_on = date.today(); p.tight_zone_source = z["message"]
        db.commit()
    return z


@router.put("/zones/{insee}", tags=["biens"])
def set_zone(insee: str, status: str, commune: str = "", source: str = "saisie manuelle", db: Session = Depends(get_db)):
    if status not in zoning.STATUSES:
        raise HTTPException(422, "status invalide")
    db.merge(ZoneReference(insee=insee.zfill(5), commune=commune, status=status, source=source))
    audit.log(db, "user", "zone_set", insee)
    db.commit()
    return {"ok": True}


# ---- calendrier ----
@router.get("/calendar/countdown", tags=["calendrier"])
def countdown(include_done: bool = False, db: Session = Depends(get_db)):
    return domain.calendar_countdown(db, include_done=include_done)


@router.get("/calendar.ics", tags=["calendrier"])
def ics(db: Session = Depends(get_db)):
    ev = [{"id": r.id, "title": r.title, "date": r.postponed_to or r.due_date} for r in db.scalars(select(Reminder).where(Reminder.done == False))]  # noqa: E712
    return Response(cal.to_ics(ev), media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": "attachment; filename=locus.ics"})


@router.post("/reminders", tags=["calendrier"])
def add_reminder(r: schemas.ReminderIn, db: Session = Depends(get_db)):
    rid = r.id or f"rem-{int(datetime.now().timestamp()*1000)}"
    db.merge(Reminder(id=rid, title=r.title, due_date=r.date, property_id=r.propertyId, category=r.category, notes=r.notes))
    audit.log(db, "user", "reminder_add", r.title); db.commit()
    return {"id": rid}


@router.post("/reminders/{rid}/toggle", tags=["calendrier"])
def toggle(rid: str, db: Session = Depends(get_db)):
    r = _404(db.get(Reminder, rid), "Rappel"); r.done = not r.done; db.commit()
    return {"done": r.done}


@router.post("/reminders/{rid}/postpone", tags=["calendrier"])
def postpone(rid: str, to: date, db: Session = Depends(get_db)):
    r = _404(db.get(Reminder, rid), "Rappel"); r.postponed_to = to; db.commit()
    return {"postponed_to": to}


@router.delete("/reminders/{rid}", tags=["calendrier"])
def del_reminder(rid: str, db: Session = Depends(get_db)):
    db.delete(_404(db.get(Reminder, rid), "Rappel")); db.commit()
    return {"ok": True}


# ---- loyers ----
@router.get("/rents/status", tags=["loyers"])
def rents(period: str | None = None, db: Session = Depends(get_db)):
    return domain.rent_status(db, period)


@router.post("/rents/{rid}/payments", tags=["loyers"])
def add_payment(rid: str, p: schemas.PaymentIn, db: Session = Depends(get_db)):
    rc = _404(db.get(RentCall, rid), "Appel de loyer")
    db.add(Payment(rent_call_id=rid, amount=p.amount, paid_on=p.paid_on or date.today(), method=p.method))
    db.flush(); db.refresh(rc)
    rc.doc_kind = rr.document_kind(rc.rent_hc + rc.charges, sum(x.amount for x in rc.payments))
    audit.log(db, "user", "payment_add", f"{rid} {p.amount}"); db.commit()
    return {"document": rc.doc_kind}


@router.post("/rents/{rid}/document", tags=["loyers"])
def rent_doc(rid: str, body: schemas.DocumentGenIn, db: Session = Depends(get_db)):
    rc = _404(db.get(RentCall, rid), "Appel de loyer")
    prop = _404(db.get(Property, rc.property_id), "Bien")
    lease = db.scalar(select(Lease).where(Lease.property_id == prop.id).order_by(Lease.id.desc()))
    paid = sum(x.amount for x in rc.payments)
    kind = rr.document_kind(rc.rent_hc + rc.charges, paid) if body.kind == "auto" else body.kind
    try:
        rr.ensure_can_issue(kind, rc.rent_hc + rc.charges, paid)
    except rr.ReceiptError as e:
        raise HTTPException(409, str(e))
    if not rc.doc_number or rc.doc_number[0] != rr.PREFIX[kind]:
        idx = [r.id for r in db.scalars(select(RentCall).where(RentCall.period == rc.period).order_by(RentCall.property_id))].index(rc.id) + 1
        rc.doc_number = rr.document_number(kind, rc.period, idx)
    consent = bool(lease and lease.electronic_delivery_consent)
    chan = rr.delivery_channel(consent)
    tenant = {"name": lease.tenant.name if lease and lease.tenant else ""}
    data = pdfgen.rent_document(kind, rc.doc_number, rc.period, {"address": prop.address, "postal": prop.postal, "city": prop.city},
                                tenant, rc.rent_hc, rc.charges, paid, electronic=consent)
    path = pdfgen.save(data, get_settings().data / "pdf", f"{rc.doc_number}.pdf")
    rc.pdf_path = str(path); rc.doc_kind = kind
    headers = {"X-Locus-Channel": chan["channel"], "Content-Disposition": f"inline; filename={rc.doc_number}.pdf"}
    if chan["alert"]:
        headers["X-Locus-Alert"] = "courrier-requis"
    if body.save_eml and lease and lease.tenant:
        m = eml.build_eml(lease.tenant.email, f"{rr.LABEL[kind].title()} {rc.period}", f"Bonjour {tenant['name']},\n\nVeuillez trouver ci-joint votre document pour {rc.period}.\n\nCordialement", data, f"{rc.doc_number}.pdf")
        eml.save_draft(m, f"{rc.doc_number}.eml")
    audit.log(db, "user", "rent_document", f"{rc.doc_number} {kind} canal={chan['channel']}")
    db.commit()
    return Response(data, media_type="application/pdf", headers=headers)


@router.post("/rents/{rid}/unpaid-letter", tags=["loyers"])
def unpaid_letter(rid: str, stage: str = "rappel_courtois", db: Session = Depends(get_db)):
    rc = _404(db.get(RentCall, rid), "Appel de loyer"); prop = db.get(Property, rc.property_id)
    lease = db.scalar(select(Lease).where(Lease.property_id == prop.id).order_by(Lease.id.desc()))
    due = rc.rent_hc + rc.charges - sum(x.amount for x in rc.payments)
    titles = {"rappel_courtois": "Rappel courtois", "relance_ecrite": "Relance écrite", "mise_en_demeure": "Mise en demeure"}
    clause = unpaid.clause_delay(lease.effective_date or date.today())
    body = "Sauf erreur de notre part, ce solde reste impayé à ce jour. Merci de régulariser dès que possible."
    if stage == "mise_en_demeure":
        body += f"\nÀ défaut, le bailleur pourra mettre en œuvre la clause résolutoire (délai de {clause['delay']} après commandement de payer)."
    data = pdfgen.letter(titles.get(stage, "Relance"), {"address": prop.address, "postal": prop.postal, "city": prop.city},
                         {"name": lease.tenant.name if lease and lease.tenant else ""}, body, due)
    audit.log(db, "user", "unpaid_letter", f"{rid} {stage}"); db.commit()
    return Response(data, media_type="application/pdf")


# ---- charges ----
@router.get("/charges/classify", tags=["charges"])
def classify(label: str):
    c = ch.classify_charge(label)
    return {"recoverable": c.recoverable, "category": c.category, "rate": c.rate, "note": c.note}


@router.get("/charges/decree-categories", tags=["charges"])
def categories():
    return ch.DECREE_CATEGORIES


@router.post("/charges/simulate", tags=["charges"])
def simulate(b: schemas.RegularizationIn, db: Session = Depends(get_db)):
    return domain.simulate_regularization(db, b.property_id, b.period_start, b.period_end, b.occupation_start, b.occupation_end, b.months_paid)


@router.post("/charges/regularization.pdf", tags=["charges"])
def regul_pdf(b: schemas.RegularizationIn, db: Session = Depends(get_db)):
    res = domain.simulate_regularization(db, b.property_id, b.period_start, b.period_end, b.occupation_start, b.occupation_end, b.months_paid)
    if not res.get("regularisable"):
        raise HTTPException(409, res["message"])
    prop = _404(db.get(Property, b.property_id), "Bien")
    lease = db.scalar(select(Lease).where(Lease.property_id == prop.id).order_by(Lease.id.desc()))
    dl = ch.legal_deadlines(date.today())
    data = pdfgen.regularization_document({"name": prop.name}, {"name": lease.tenant.name if lease and lease.tenant else ""}, res,
                                          f"{b.period_start:%d/%m/%Y} - {b.period_end:%d/%m/%Y}", f"{date.today():%d/%m/%Y}", dl)
    audit.log(db, "user", "regularization_pdf", prop.id); db.commit()
    return Response(data, media_type="application/pdf")


# ---- IRL ----
@router.get("/irl", tags=["irl"])
def irl_list(db: Session = Depends(get_db)):
    return [{"year": i.year, "quarter": i.quarter, "zone": i.zone, "value": i.value, "yoy_pct": i.yoy_pct, "jo_date": i.jo_date, "source_url": i.source_url}
            for i in db.scalars(select(IrlIndex).order_by(IrlIndex.year.desc(), IrlIndex.quarter.desc()))]


@router.post("/irl", tags=["irl"])
def irl_add(b: schemas.IrlIn, db: Session = Depends(get_db)):
    row = db.scalar(select(IrlIndex).where(IrlIndex.year == b.year, IrlIndex.quarter == b.quarter, IrlIndex.zone == b.zone)) or IrlIndex(year=b.year, quarter=b.quarter, zone=b.zone, value=b.value)
    row.value = b.value; row.yoy_pct = b.yoy_pct; row.jo_date = b.jo_date; row.insee_date = b.insee_date; row.source_url = b.source_url
    db.add(row); audit.log(db, "user", "irl_add", f"{b.quarter} {b.year}"); db.commit()
    return {"ok": True}


@router.get("/irl/calc/{pid}", tags=["irl"])
def irl_calc(pid: str, year: int | None = None, quarter: str | None = None, db: Session = Depends(get_db)):
    try:
        return domain.calculate_irl(db, pid, year, quarter)
    except KeyError as e:
        raise HTTPException(404, str(e))


# ---- compta ----
@router.get("/accounting/{year}", tags=["compta"])
def acc(year: int, property_id: str | None = None, db: Session = Depends(get_db)):
    return domain.accounting(db, year, property_id)


@router.get("/tax/{year}", tags=["compta"])
def tax_(year: int, energy_renovation: bool = False, db: Session = Depends(get_db)):
    return domain.tax_summary(db, year, energy_renovation)


@router.get("/tax/{year}/pdf", tags=["compta"])
def tax_pdf(year: int, db: Session = Depends(get_db)):
    t = domain.tax_summary(db, year)
    rows = []
    for p in t["properties"]:
        rows.append([p["name"], p["regime"]])
        rows.append(["  Recommandé", str(p.get("recommended"))])
    return Response(pdfgen.tax_summary(year, rows), media_type="application/pdf")


# ---- documents / Muse ----
@router.post("/documents/upload", tags=["documents"])
async def upload(file: UploadFile = File(...), property_id: str | None = Form(None), db: Session = Depends(get_db)):
    data = await file.read()
    try:
        res = documents.ingest(db, file.filename or "document", file.content_type or "application/octet-stream", data, property_id)
    except dc.UploadError as e:
        raise HTTPException(422, str(e))
    db.commit()
    return res


@router.get("/documents", tags=["documents"])
def docs(q: str | None = None, db: Session = Depends(get_db)):
    if q:
        return domain.search_documents(db, q)
    return [{"id": d.id, "name": d.name, "kind": d.detected_kind, "status": d.status, "summary": d.summary} for d in db.scalars(select(Document).order_by(Document.id.desc()))]


@router.post("/documents/{did}/respond", tags=["documents"])
def respond(did: int, b: schemas.RespondIn, db: Session = Depends(get_db)):
    try:
        res = documents.respond(db, did, b.answer, b.sensitive)
    except KeyError:
        raise HTTPException(404, "Document introuvable")
    db.commit()
    return res


@router.get("/muse/memory", tags=["muse"])
def mem_list(db: Session = Depends(get_db)):
    return domain.read_memory(db)


@router.post("/muse/memory", tags=["muse"])
def mem_add(b: schemas.MemoryIn, db: Session = Depends(get_db)):
    m = MuseMemory(title=b.title, text=b.text, scope=b.scope, property_id=b.property_id)
    db.add(m); db.flush(); audit.log(db, "user", "memory_add", b.title); db.commit()
    return {"id": m.id}


@router.delete("/muse/memory/{mid}", tags=["muse"])
def mem_del(mid: int, db: Session = Depends(get_db)):
    db.delete(_404(db.get(MuseMemory, mid), "Mémoire")); audit.log(db, "user", "memory_forget", str(mid)); db.commit()
    return {"ok": True}


@router.get("/watch", tags=["veille"])
def watch(unread: bool = False, db: Session = Depends(get_db)):
    return domain.watch_updates(db, unread)


@router.post("/watch/run", tags=["veille"])
def watch_run(db: Session = Depends(get_db)):
    res = legal_watch.run_watch(db); db.commit()
    return res


@router.post("/watch/{wid}/read", tags=["veille"])
def watch_read(wid: int, db: Session = Depends(get_db)):
    w = _404(db.get(LegalWatchItem, wid), "Alerte"); w.read = True; db.commit()
    return {"ok": True}


# ---- exports, sauvegarde, validation humaine, audit ----
@router.post("/exports", tags=["exports"])
def export(b: schemas.ExportIn, db: Session = Depends(get_db)):
    name, data, mime = exports.build(db, b.format, b.categories, b.property_ids, b.year, b.anonymize)
    audit.log(db, "user", "export", f"{b.format} {b.categories} anon={b.anonymize}"); db.commit()
    return Response(data, media_type=mime, headers={"Content-Disposition": f"attachment; filename={name}"})


@router.post("/backup", tags=["système"])
def do_backup():
    p = backup.backup_zip()
    return {"path": str(p)}


@router.get("/approvals", tags=["validation humaine"])
def approvals(db: Session = Depends(get_db)):
    return [{"id": a.id, "tool": a.tool, "payload": a.payload, "status": a.status, "created_at": a.created_at} for a in
            db.scalars(select(PendingAction).order_by(PendingAction.id.desc()).limit(100))]


@router.post("/approvals/{aid}/{decision}", tags=["validation humaine"])
def decide(aid: int, decision: str, db: Session = Depends(get_db)):
    from ..services import mcp_actions
    a = _404(db.get(PendingAction, aid), "Action")
    if decision not in ("approve", "reject") or a.status != "pending_approval":
        raise HTTPException(409, "Décision impossible")
    if decision == "approve":
        mcp_actions.execute(db, a)
    a.status = "approved" if decision == "approve" else "rejected"; a.decided_at = datetime.now()
    audit.log(db, "user", f"approval_{decision}", f"{a.tool}#{a.id}"); db.commit()
    return {"status": a.status}


@router.get("/audit", tags=["système"])
def audit_list(limit: int = 100, db: Session = Depends(get_db)):
    return [{"ts": a.ts, "actor": a.actor, "action": a.action, "detail": a.detail} for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500)))]
