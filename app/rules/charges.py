"""Charges récupérables, décret n° 87-713 du 26 août 1987, art. 23 loi 89-462."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from .receipts import money

# Référentiel des catégories du décret n° 87-713 (rubriques de la liste limitative)
DECREE_CATEGORIES = {
    "ascenseurs": {"label": "1. Ascenseurs et monte-charge", "rate": 100},
    "eau_froide_chaude_collective": {"label": "2. Eau froide, eau chaude et chauffage collectifs (fourniture, entretien)", "rate": 100},
    "chauffage_collectif": {"label": "2. Installations individuelles : entretien chaudière, ramonage, robinetterie", "rate": 100},
    "parties_communes_interieures": {"label": "3. Parties communes intérieures (électricité, entretien, produits)", "rate": 100},
    "espaces_exterieurs": {"label": "4. Espaces extérieurs (voies, jardins, aires de jeux)", "rate": 100},
    "hygiene_teom": {"label": "5. Hygiène : ordures ménagères (TEOM hors frais de rôle), désinsectisation", "rate": 100},
    "personnel_75": {"label": "Personnel d'immeuble : entretien et ordures (75 %)", "rate": 75},
    "personnel_40": {"label": "Personnel d'immeuble : autres tâches (40 %)", "rate": 40},
    "personnel_100": {"label": "Personnel d'immeuble : ascenseur / ordures (100 %)", "rate": 100},
    "menues_reparations": {"label": "Menues réparations d'équipements individuels listés", "rate": 100},
    "non_recuperable": {"label": "Non récupérable (propriétaire seul)", "rate": 0},
}

# (mots-clés, catégorie, motif de blocage) - l'ordre compte : blocages d'abord.
_BLOCKED = [
    (("frais de rôle", "frais de role", "frais de gestion du rôle"), "Frais de rôle TEOM : non récupérables."),
    (("taxe foncière", "taxe fonciere"), "Taxe foncière hors TEOM : non récupérable (déductible 2044, ligne 227)."),
    (("pno", "propriétaire non occupant", "proprietaire non occupant"), "Assurance PNO : non récupérable (déductible 2044)."),
    (("frais d'agence", "frais de gestion", "gestion locative", "honoraires de gestion", "honoraires d'agence"), "Frais de gestion locative / d'agence : non récupérables."),
    (("honoraires syndic", "honoraires de syndic", "syndic"), "Honoraires de syndic courants non prévus au décret : non récupérables."),
    (("fonds de travaux", "gros travaux", "ravalement", "remplacement complet", "toiture", "alur"), "Gros travaux / ravalement / fonds de travaux : non récupérables."),
]
_RECOVER = [
    (("teom", "ordures"), "hygiene_teom"),
    (("ascenseur",), "ascenseurs"),
    (("eau",), "eau_froide_chaude_collective"),
    (("chaudière", "chaudiere", "vmc", "chauffage", "ramonage"), "chauffage_collectif"),
    (("électricité", "electricite", "parties communes", "ménage", "menage", "entretien"), "parties_communes_interieures"),
    (("espaces verts", "jardin", "extérieur", "exterieur"), "espaces_exterieurs"),
    (("gardien", "concierge"), "personnel_75"),
    (("menues réparations", "menue reparation", "joint", "mitigeur"), "menues_reparations"),
]


@dataclass
class Classification:
    recoverable: bool
    category: str
    rate: int
    note: str


def classify_charge(label: str) -> Classification:
    t = (label or "").lower()
    for kws, why in _BLOCKED:
        if any(k in t for k in kws):
            return Classification(False, "non_recuperable", 0, why)
    for kws, cat in _RECOVER:
        if any(k in t for k in kws):
            c = DECREE_CATEGORIES[cat]
            return Classification(True, cat, c["rate"], f"Récupérable - {c['label']}")
    return Classification(False, "non_recuperable", 0, "Poste absent de la liste du décret 87-713 : non récupérable par défaut.")


def days_inclusive(start: date, end: date) -> int:
    return (end - start).days + 1


def prorata_days(period_start: date, period_end: date, occ_start: date | None, occ_end: date | None) -> tuple[int, int]:
    """Retourne (jours d'occupation dans la période, jours de la période)."""
    s = max(period_start, occ_start) if occ_start else period_start
    e = min(period_end, occ_end) if occ_end else period_end
    total = days_inclusive(period_start, period_end)
    return max(0, days_inclusive(s, e)) if e >= s else 0, total


def regularize(lines, provisions_monthly, period_start: date, period_end: date,
               occ_start: date | None = None, occ_end: date | None = None,
               furnished_flat_rate: bool = False, months_paid: float | None = None) -> dict:
    """lines: iterable de dict {label, amount, share(%), recoverable(bool|None), rate(%|None)}.
    Forfait de charges en meublé : non régularisable."""
    occ, total = prorata_days(period_start, period_end, occ_start, occ_end)
    ratio = Decimal(occ) / Decimal(total) if total else Decimal(0)
    rec_full = Decimal(0)
    owner_total = Decimal(0)
    detail, blocked = [], []
    for ln in lines:
        amount = money(ln["amount"]) * Decimal(str(ln.get("share", 100))) / 100
        owner_total += amount
        cl = classify_charge(ln["label"])
        recoverable = cl.recoverable if ln.get("recoverable") is None else (ln["recoverable"] and cl.recoverable)
        rate = Decimal(cl.rate if ln.get("rate") is None else min(ln["rate"], cl.rate))
        part = money(amount * rate / 100) if recoverable else Decimal(0)
        if not cl.recoverable:
            blocked.append({"label": ln["label"], "motif": cl.note})
        rec_full += part
        detail.append({"label": ln["label"], "amount": amount, "recoverable": recoverable, "recoverable_amount": part, "note": cl.note})
    rec_tenant = money(rec_full * ratio)
    if furnished_flat_rate:
        return {"mode": "forfait", "regularisable": False, "message": "Forfait de charges (meublé) : non régularisable.",
                "balance": money(0), "occupation_days": occ, "period_days": total, "detail": detail, "blocked": blocked}
    months = Decimal(str(months_paid)) if months_paid is not None else Decimal(12) * ratio
    provisions_paid = money(Decimal(str(provisions_monthly)) * months)
    balance = rec_tenant - provisions_paid
    return {
        "mode": "provision", "regularisable": True, "occupation_days": occ, "period_days": total,
        "owner_total": money(owner_total), "recoverable_full_year": money(rec_full),
        "recoverable_tenant_share": rec_tenant, "provisions_paid": provisions_paid,
        "balance": balance, "kind": "complement" if balance > 0 else "trop_percu" if balance < 0 else "solde_nul",
        "detail": detail, "blocked": blocked,
        "new_monthly_provision": money(rec_full / 12) if rec_full else money(provisions_monthly),
    }


def legal_deadlines(sent_on: date) -> dict:
    from datetime import timedelta
    return {
        "communication_prealable": "Décompte communiqué 1 mois avant la régularisation (art. 23).",
        "justificatifs_6_mois_jusqu_au": (sent_on + timedelta(days=183)).isoformat(),
        "prescription": "Prescription de 3 ans (art. 7-1 loi 89-462).",
    }


def advise_provision(current_monthly, real_annual_recoverable, justified: bool) -> dict:
    """Pas d'augmentation arbitraire en cours d'année sans justificatif."""
    target = money(Decimal(str(real_annual_recoverable)) / 12)
    cur = money(current_monthly)
    if target > cur and not justified:
        return {"apply_now": False, "recommended": target, "message": "Réévaluer à la prochaine régularisation avec justificatifs ; pas de hausse arbitraire en cours d'année."}
    return {"apply_now": True, "recommended": target, "message": "Nouvelle provision calculée sur les charges réelles de l'année écoulée."}
