"""Zonage tendu : jamais codé en dur par commune dans la logique.
La table `zone_reference` (DB) est alimentée depuis l'annexe du décret n° 2013-392 modifié (décret n° 2023-822 du 25/08/2023)
et mise à jour par la veille. Ici : seulement la structure + un petit jeu de départ à vérifier."""
from __future__ import annotations

# Amorce minimale : à remplacer par l'import complet de l'annexe officielle (`python -m app.cli import-zones fichier.csv`).
ZONE_SEED = [
    {"insee": "31555", "commune": "Toulouse", "status": "tendue", "source": "Annexe décret 2013-392 modifié (à reconfirmer sur service-public.gouv.fr)"},
]
STATUSES = ("tendue", "hors_zone_tendue", "inconnu")


def resolve_zone(insee: str | None, table: dict[str, dict], rent_control_prefectoral: bool = False) -> dict:
    row = table.get(insee or "")
    if not row:
        status = "inconnu"
        msg = "Commune absente de la table de référence : vérifier sur service-public.gouv.fr (simulateur zone tendue) avant toute décision."
    else:
        status = row["status"]
        msg = f"Zonage issu de la table de référence ({row.get('source','source non précisée')})."
    return {"insee": insee, "status": status, "rent_control": bool(rent_control_prefectoral),
            "message": msg, "needs_verification": status == "inconnu"}
