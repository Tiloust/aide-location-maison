"""Avis d'échéance / quittance / reçu (loi 89-462, art. 21 et art. 3-4)."""
from __future__ import annotations
from decimal import Decimal, ROUND_HALF_UP

CENT = Decimal("0.01")


def money(x) -> Decimal:
    return Decimal(str(x or 0)).quantize(CENT, rounding=ROUND_HALF_UP)


class ReceiptError(ValueError):
    pass


def document_kind(total_due, total_paid) -> str:
    """avis_echeance (rien payé), recu (partiel), quittance (intégral)."""
    due, paid = money(total_due), money(total_paid)
    if paid <= 0:
        return "avis_echeance"
    if paid < due:
        return "recu"
    return "quittance"


def ensure_can_issue(kind: str, total_due, total_paid) -> None:
    """Interdit une quittance si le solde du mois n'est pas à 0 EUR."""
    due, paid = money(total_due), money(total_paid)
    if kind == "quittance" and paid < due:
        raise ReceiptError(
            f"Quittance interdite : solde restant {due - paid} EUR. Émettre un reçu (paiement partiel)."
        )
    if kind == "recu" and paid <= 0:
        raise ReceiptError("Aucun paiement reçu : émettre un avis d'échéance.")


PREFIX = {"avis_echeance": "A", "recu": "R", "quittance": "Q"}
LABEL = {"avis_echeance": "AVIS D'ÉCHÉANCE", "recu": "REÇU DE PAIEMENT PARTIEL", "quittance": "QUITTANCE DE LOYER"}


def document_number(kind: str, period: str, seq: int) -> str:
    return f"{PREFIX[kind]}-{period}-{seq:03d}"


def delivery_channel(electronic_delivery_consent: bool) -> dict:
    if electronic_delivery_consent:
        return {"channel": "email", "alert": None}
    return {
        "channel": "courrier",
        "alert": "Pas d'accord exprès du locataire pour l'envoi dématérialisé : imprimer le PDF et l'envoyer par courrier.",
    }


def split_amounts(rent_hc, charges) -> dict:
    r, c = money(rent_hc), money(charges)
    return {"loyer_principal": r, "charges": c, "total": r + c}


FEES_NOTICE = "Document remis gratuitement (art. 21 et 4 p de la loi n° 89-462 du 6 juillet 1989) : aucun frais d'envoi, de gestion ou de relance n'est facturé au locataire."
