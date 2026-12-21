from __future__ import annotations
import zlib
from datetime import date
from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select
from ..config import get_settings
from ..db import session_scope
from ..models import Lease, Reminder, IrlIndex, Property
from ..rules import calendar as cal
from . import audit, backup, legal_watch

_sched: BackgroundScheduler | None = None


def job_watch():
    with session_scope() as db:
        legal_watch.run_watch(db)


def job_backup():
    backup.backup_db()


def job_generate_reminders():
    """Crée (sans doublon) les échéances récurrentes des baux."""
    with session_scope() as db:
        today = date.today()
        n = 0
        for lease in db.scalars(select(Lease)):
            p = db.get(Property, lease.property_id)
            info = {"due_day": lease.due_day, "effective_date": lease.effective_date, "pno_expiry": p.pno_expiry,
                    "mrh_expiry": lease.mrh_expiry, "dpe_expiry": p.dpe_expiry}
            for ev in cal.recurring_for_lease(info, today):
                rid = f"auto-{lease.property_id}-{zlib.crc32((ev['title'] + ev['date'].isoformat()).encode())}"
                if not db.get(Reminder, rid):
                    db.add(Reminder(id=rid, title=f"{ev['title']} - {p.name}", due_date=ev["date"], property_id=p.id, category=ev["category"], auto_generated=True))
                    n += 1
        audit.log(db, "scheduler", "reminders_generated", str(n))


def job_irl_check():
    """Vérifie si un nouvel IRL est publié (page INSEE) ; ajoute une alerte de veille si le dernier connu est ancien."""
    import re, httpx
    from ..models import LegalWatchItem
    import hashlib
    with session_scope() as db:
        try:
            html = httpx.get("https://www.insee.fr/fr/statistiques/serie/001515333", timeout=20, follow_redirects=True).text
        except Exception as e:
            audit.log(db, "scheduler", "irl_check_failed", str(e)); return
        found = re.findall(r"(T[1-4])\s*(20\d{2})", html)
        known = {(i.year, i.quarter) for i in db.scalars(select(IrlIndex))}
        for q, y in set(found):
            if (int(y), q) not in known:
                url = f"https://www.insee.fr/irl#{y}{q}"
                h = hashlib.sha256(url.encode()).hexdigest()
                if not db.scalar(select(LegalWatchItem.id).where(LegalWatchItem.url_hash == h)):
                    db.add(LegalWatchItem(source="INSEE IRL", url=url, url_hash=h, title=f"Nouvel IRL possible : {q} {y}",
                                          summary="Un nouvel indice semble publié. Vérifiez la valeur sur insee.fr puis ajoutez-la (POST /api/irl).", impact_level="high"))


def start() -> BackgroundScheduler:
    global _sched
    if _sched:
        return _sched
    s = get_settings()
    sc = BackgroundScheduler(timezone=s.timezone)
    for t in [x.strip() for x in s.watch_times.split(",") if x.strip()][:4]:
        hh, mm = t.split(":")
        sc.add_job(job_watch, "cron", hour=int(hh), minute=int(mm), id=f"watch-{t}", replace_existing=True)
    sc.add_job(job_backup, "cron", hour=3, minute=0, id="backup", replace_existing=True)
    sc.add_job(job_generate_reminders, "cron", hour=6, minute=0, id="reminders", replace_existing=True)
    sc.add_job(job_irl_check, "cron", hour=9, minute=0, id="irl-check", replace_existing=True)
    sc.start()
    _sched = sc
    return sc


def stop():
    global _sched
    if _sched:
        _sched.shutdown(wait=False)
        _sched = None
