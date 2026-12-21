"""Workflow impayés gradué - aucun frais facturable au locataire."""
from __future__ import annotations
from datetime import date

STAGES = [
    (0, "avant_echeance", "Pas de retard."),
    (5, "rappel_courtois", "Rappel courtois (J+5) : message amical, aucun frais."),
    (10, "relance_ecrite", "Relance écrite (J+10)."),
    (20, "mise_en_demeure", "Mise en demeure par lettre recommandée (PDF/courrier)."),
    (30, "commandement_payer", "Préparer le dossier de commandement de payer (commissaire de justice) si clause résolutoire."),
]


def clause_delay(lease_effective: date) -> dict:
    new = lease_effective >= date(2023, 7, 29)
    return {"delay": "6 semaines" if new else "2 mois", "basis": "Bail conclu/renouvelé à partir du 29/07/2023" if new else "Bail antérieur au 29/07/2023"}


def stage_for(days_late: int) -> dict:
    cur = STAGES[0]
    for s in STAGES:
        if days_late >= s[0]:
            cur = s
    return {"days_late": days_late, "stage": cur[1], "action": cur[2],
            "insurance": "Alerter GLI / Visale / caution dans les délais de leur contrat dès l'impayé." if days_late >= 5 else None,
            "fees_to_tenant": 0}
