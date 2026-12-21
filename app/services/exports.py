from __future__ import annotations
import json, re
from datetime import date
from ..config import get_settings
from . import domain, pdfgen

IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]{4}){3,7}[ ]?[A-Z0-9]{1,4}\b")
MAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def anonymize(text: str) -> str:
    return MAIL.sub("[email masqué]", IBAN.sub("[IBAN masqué]", text))


def build(db, fmt: str, categories: list[str], property_ids: list[str] | None, year: int, anonymize_output: bool = False) -> tuple[str, bytes, str]:
    data: dict = {"generated": date.today().isoformat(), "year": year}
    if "baux" in categories:
        data["biens"] = [p for p in domain.list_properties(db) if not property_ids or p["id"] in property_ids]
    if "rappels" in categories:
        data["rappels"] = domain.calendar_countdown(db)
    if "comptabilite" in categories:
        data["comptabilite"] = domain.accounting(db, year)
    if "fiscalite" in categories:
        data["fiscalite"] = domain.tax_summary(db, year)
    if "charges" in categories:
        data["loyers"] = domain.rent_status(db)
    if "memoire" in categories:
        data["memoire_muse"] = domain.read_memory(db)
    if "veille" in categories:
        data["veille"] = domain.watch_updates(db)
    data = domain.jsonable(data)
    if fmt == "json":
        txt = json.dumps(data, ensure_ascii=False, indent=2)
        return "locus-export.json", (anonymize(txt) if anonymize_output else txt).encode(), "application/json"
    if fmt == "markdown":
        md = [f"# Export Locus {year}", ""]
        for k, v in data.items():
            if k in ("generated", "year"):
                continue
            md += [f"## {k}", "```json", json.dumps(v, ensure_ascii=False, indent=1), "```", ""]
        txt = "\n".join(md)
        return "locus-export.md", (anonymize(txt) if anonymize_output else txt).encode(), "text/markdown"
    rows = [[k, str(len(v)) + " éléments" if isinstance(v, list) else "voir JSON"] for k, v in data.items() if k not in ("generated", "year")]
    return "locus-export.pdf", pdfgen.tax_summary(year, rows), "application/pdf"
