"""Logique pure des documents : hash, nom de fichier, type, anti-doublon."""
from __future__ import annotations
import hashlib, re, unicodedata

ALLOWED_MIME = {"application/pdf", "image/png", "image/jpeg", "text/csv", "text/plain", "application/json", "application/vnd.ms-excel"}
MAX_BYTES = 25 * 1024 * 1024
SIGNATURES = {b"%PDF": "application/pdf", b"\x89PNG": "image/png", b"\xff\xd8\xff": "image/jpeg"}


class UploadError(ValueError):
    pass


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sanitize_filename(name: str) -> str:
    name = unicodedata.normalize("NFKD", name or "document").encode("ascii", "ignore").decode()
    name = name.replace("\\", "/").split("/")[-1]
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._") or "document"
    return name[:120]


def validate_upload(filename: str, mime: str, data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise UploadError("Fichier trop volumineux (25 Mo max).")
    if not data:
        raise UploadError("Fichier vide.")
    if mime not in ALLOWED_MIME:
        raise UploadError(f"Type MIME non autorisé : {mime}")
    for sig, m in SIGNATURES.items():
        if data.startswith(sig) and m != mime:
            raise UploadError("Le contenu ne correspond pas au type annoncé.")
    if mime == "application/pdf" and not data.startswith(b"%PDF"):
        raise UploadError("PDF invalide.")
    return sanitize_filename(filename)


def register_upload(filename: str, mime: str, data: bytes, known_hashes: set[str]) -> dict:
    clean = validate_upload(filename, mime, data)
    h = sha256(data)
    if h in known_hashes:
        return {"duplicate": True, "sha256": h, "filename": clean}
    known_hashes.add(h)
    return {"duplicate": False, "sha256": h, "filename": clean}


KINDS = [
    ("bail", ("contrat de location", "bail", "locataire", "bailleur")),
    ("appel_fonds_syndic", ("appel de fonds", "syndic", "copropri", "charges courantes")),
    ("taxe_fonciere", ("taxe foncière", "taxe fonciere", "avis de taxe")),
    ("diagnostic_dpe", ("dpe", "diagnostic de performance", "étiquette énergie")),
    ("avis_imposition", ("avis d'impôt", "avis d'imposition", "revenu fiscal")),
    ("facture", ("facture", "montant ttc", "tva")),
    ("courrier_locataire", ("madame, monsieur", "je vous écris", "objet :")),
]


def detect_kind(text: str) -> str:
    t = (text or "").lower()
    best, score = "autre", 0
    for k, kws in KINDS:
        s = sum(t.count(w) for w in kws)
        if s > score:
            best, score = k, s
    return best


def short_summary(text: str, n: int = 240) -> str:
    t = re.sub(r"\s+", " ", text or "").strip()
    return (t[:n] + "…") if len(t) > n else (t or "Aucun texte extractible (PDF scanné : voir option OCR).")


def inbox_question(name: str, summary: str) -> str:
    return (f"J'ai lu {name} ({summary}). Que veux-tu en faire ? (ex. classer en charge propriétaire/locataire, "
            "extraire les échéances dans le calendrier, mémoriser une règle du bail, préparer un courrier)")
