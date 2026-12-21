"""Compte à rebours J-X, alertes et génération d'échéances récurrentes."""
from __future__ import annotations
from datetime import date, timedelta

ALERT_OFFSETS = (30, 14, 7, 3, 2, 1, 0)


def countdown(due: date, today: date, done: bool = False) -> dict:
    if done:
        return {"label": "Fait", "days": (due - today).days, "level": "ok"}
    d = (due - today).days
    if d < 0:
        return {"label": f"En retard (J+{-d})", "days": d, "level": "urgent"}
    if d == 0:
        return {"label": "Aujourd'hui", "days": 0, "level": "urgent"}
    return {"label": f"J-{d}", "days": d, "level": "warn" if d <= 3 else "neutral"}


def due_alerts(due: date, today: date) -> list[int]:
    d = (due - today).days
    return [d] if d in ALERT_OFFSETS else []


def add_months(d: date, n: int) -> date:
    y, m = divmod(d.month - 1 + n, 12)
    y += d.year
    m += 1
    import calendar
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def recurring_for_lease(lease: dict, today: date, horizon_months: int = 13) -> list[dict]:
    """Échéances auto : appels de loyer, anniversaire IRL, régularisation, PNO/MRH, DPE, chaudière, campagne fiscale."""
    out: list[dict] = []
    due_day = int(lease.get("due_day") or 5)
    for i in range(horizon_months):
        m = add_months(date(today.year, today.month, 1), i)
        out.append({"title": f"Appel de loyer {m:%m/%Y}", "date": date(m.year, m.month, min(due_day, 28)), "category": "Loyers"})
    eff = lease.get("effective_date")
    if eff:
        ann = date(today.year, eff.month, min(eff.day, 28))
        if ann < today:
            ann = date(today.year + 1, eff.month, min(eff.day, 28))
        out.append({"title": "Révision annuelle IRL", "date": ann, "category": "Loyers"})
    out.append({"title": "Régularisation annuelle des charges", "date": date(today.year + (1 if today.month > 3 else 0), 3, 15), "category": "Charges"})
    out.append({"title": "Campagne déclaration de revenus (2044 / LMNP)", "date": date(today.year + (1 if today.month > 5 else 0), 5, 15), "category": "Fiscalité"})
    for key, title, cat in (("pno_expiry", "Renouvellement assurance PNO", "Bail"), ("mrh_expiry", "Attestation MRH locataire", "Bail"),
                            ("dpe_expiry", "Validité DPE", "Bail"), ("boiler_service", "Entretien chaudière", "Bail")):
        v = lease.get(key)
        if v:
            out.append({"title": title, "date": v - timedelta(days=30), "category": cat})
    return out


def to_ics(events: list[dict], prodid: str = "-//Locus//FR") -> str:
    def esc(s): return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", f"PRODID:{prodid}", "CALSCALE:GREGORIAN"]
    for e in events:
        d = e["date"]
        lines += ["BEGIN:VEVENT", f"UID:locus-{e.get('id', __import__('zlib').crc32((e['title'] + str(d)).encode()))}@locus.local",
                  f"DTSTAMP:{date.today():%Y%m%d}T000000Z", f"DTSTART;VALUE=DATE:{d:%Y%m%d}",
                  f"SUMMARY:{esc(e['title'])}", "END:VEVENT"]
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
