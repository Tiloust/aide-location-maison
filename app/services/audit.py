import re
from ..db import SessionLocal
from ..models import AuditLog

_SECRET = re.compile(r"(FR\d{2}[ ]?(?:\d{4}[ ]?){4,6}\d{1,3}|Bearer\s+[A-Za-z0-9._-]+|password\S*\s*[:=]\s*\S+)", re.I)


def scrub(text: str) -> str:
    return _SECRET.sub("[MASQUÉ]", text or "")


def log(db, actor: str, action: str, detail: str = "") -> None:
    db.add(AuditLog(actor=actor, action=action, detail=scrub(detail)[:2000]))
    db.flush()


def log_standalone(actor: str, action: str, detail: str = "") -> None:
    db = SessionLocal()
    try:
        log(db, actor, action, detail)
        db.commit()
    finally:
        db.close()
