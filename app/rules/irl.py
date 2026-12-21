"""IRL, DPE et zonage."""
from __future__ import annotations
from datetime import date
from decimal import Decimal
from .receipts import money

IRL_SEED = [
    # (année, trimestre, valeur, variation annuelle %, date JO)
    (2023, "T4", "142.06", "3.50", "2024-01-16"),
    (2024, "T1", "143.46", "3.50", "2024-04-17"),
    (2024, "T2", "145.17", "3.26", "2024-07-13"),
    (2024, "T3", "144.51", "2.47", "2024-10-16"),
    (2024, "T4", "144.64", "1.82", "2025-01-16"),
    (2025, "T1", "145.47", "1.40", "2025-04-16"),
    (2025, "T2", "146.68", "1.04", "2025-07-13"),
    (2025, "T3", "145.77", "0.87", "2025-10-17"),
    (2025, "T4", "145.78", "0.79", "2026-01-16"),
    (2026, "T1", "146.60", "0.78", "2026-04-16"),
    (2026, "T2", "148.37", "1.15", "2026-07-12"),
    (2026, "T3", "148.06", "1.57", "2026-10-16"),
]
NEXT_PUBLICATION = {"quarter": "T4 2026", "date": "2027-01-15"}


def revise_rent(old_rent, irl_new, irl_ref, dpe: str | None = None, revision_due: date | None = None, today: date | None = None) -> dict:
    """nouveau_loyer = ancien_loyer * (IRL_nouveau / IRL_référence). Gel si DPE F/G."""
    old = money(old_rent)
    new = money(old * Decimal(str(irl_new)) / Decimal(str(irl_ref)))
    out = {"old_rent": old, "new_rent_max": new, "increase": new - old,
           "variation_pct": money((Decimal(str(irl_new)) / Decimal(str(irl_ref)) - 1) * 100), "alerts": [], "allowed": True,
           "applicable_rent": new}
    d = (dpe or "").upper()
    if d in ("F", "G"):
        out.update(allowed=False, applicable_rent=old)
        out["alerts"].append(f"DPE {d} : gel du loyer (passoire énergétique), aucune révision possible.")
    if new < old:
        out["applicable_rent"] = old
        out["alerts"].append("L'IRL a baissé : le loyer n'est pas diminué (la révision ne peut qu'augmenter, à vérifier selon le bail).")
    if revision_due and today:
        days = (today - revision_due).days
        if days > 365:
            out["alerts"].append("Délai légal d'1 an dépassé : la révision n'est plus rétroactive au-delà d'un an (art. 7-1 / art. 17-1) ; vérifier avant de réclamer.")
        elif days >= 0:
            out["alerts"].append(f"Révision exigible depuis {days} jour(s) : à réclamer dans l'année.")
    return out


DPE_RULES = [  # (classe, date d'interdiction de mise en location)
    ("G", date(2025, 1, 1)), ("F", date(2028, 1, 1)), ("E", date(2034, 1, 1)),
]


def dpe_status(letter: str, on: date, metropole: bool = True) -> dict:
    l = (letter or "").upper()
    res = {"letter": l, "rent_freeze": l in ("F", "G"), "decent": True, "banned_since": None, "banned_from": None, "alerts": []}
    for cls, d in DPE_RULES:
        if l == cls:
            if on >= d:
                res.update(decent=False, banned_since=d.isoformat())
                res["alerts"].append(f"Classe {l} : interdite à la location (logement non décent) depuis le {d.strftime('%d/%m/%Y')}.")
            else:
                res.update(banned_from=d.isoformat())
                res["alerts"].append(f"Classe {l} : interdite à la location à compter du {d.strftime('%d/%m/%Y')}.")
    if res["rent_freeze"]:
        res["alerts"].append("Gel des loyers (révision IRL interdite) pour les classes F et G.")
    return res
