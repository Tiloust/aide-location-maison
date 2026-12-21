from __future__ import annotations
from pathlib import Path
from sqlalchemy import select
from ..config import get_settings
from ..models import Document, MuseInboxThread, MuseMemory
from ..rules import documents_core as dc
from . import audit


def extract_text(path: Path, mime: str) -> str:
    try:
        if mime == "application/pdf":
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                return "\n".join((pg.extract_text() or "") for pg in pdf.pages[:30])
        if mime in ("text/plain", "text/csv", "application/json"):
            return path.read_text(encoding="utf-8", errors="ignore")[:200000]
    except Exception:
        return ""
    return ""  # images / PDF scannés : OCR optionnel (pytesseract), voir README


def ingest(db, filename: str, mime: str, data: bytes, property_id: str | None) -> dict:
    known = {h for (h,) in db.execute(select(Document.sha256))}
    reg = dc.register_upload(filename, mime, data, known)
    if reg["duplicate"]:
        doc = db.scalar(select(Document).where(Document.sha256 == reg["sha256"]))
        return {"duplicate": True, "document_id": doc.id, "message": "Document déjà présent (même empreinte SHA-256)."}
    folder = get_settings().data / "uploads" / (property_id or "general")
    folder.mkdir(parents=True, exist_ok=True)
    dest = (folder / f"{reg['sha256'][:12]}_{reg['filename']}").resolve()
    if get_settings().data.resolve() not in dest.parents:
        raise dc.UploadError("Chemin invalide.")
    dest.write_bytes(data)
    text = extract_text(dest, mime)
    kind = dc.detect_kind(text)
    summary = dc.short_summary(text)
    doc = Document(property_id=property_id, name=reg["filename"], stored_path=str(dest), mime=mime, size=len(data), sha256=reg["sha256"],
                   extracted_text=text, detected_kind=kind, summary=summary, status="awaiting_instruction")
    db.add(doc); db.flush()
    db.add(MuseInboxThread(document_id=doc.id, role="muse", question=dc.inbox_question(doc.name, summary), status="awaiting_instruction"))
    audit.log(db, "user", "document_upload", f"{doc.name} ({kind})")
    return {"duplicate": False, "document_id": doc.id, "detected_kind": kind, "summary": summary}


def respond(db, doc_id: int, answer: str, sensitive: bool = False) -> dict:
    doc = db.get(Document, doc_id)
    if not doc:
        raise KeyError("document")
    mem = MuseMemory(title=f"Consigne - {doc.name}", text=answer, scope="fait_pdf", property_id=doc.property_id,
                     source_document_id=doc.id, pending_approval=sensitive)
    db.add(mem)
    thread = db.scalar(select(MuseInboxThread).where(MuseInboxThread.document_id == doc.id).order_by(MuseInboxThread.id.desc()))
    if thread:
        thread.user_response = answer
        thread.action_executed = "en attente de validation" if sensitive else "mémorisé"
        thread.status = "pending_approval" if sensitive else "processed"
    doc.status = "awaiting_instruction" if sensitive else "processed"
    doc.action_taken = answer
    audit.log(db, "user", "document_respond", f"doc={doc.id}")
    return {"memory_id": mem.id, "status": doc.status}
