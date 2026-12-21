"""Serveur MCP Locus (SDK officiel `mcp`) - Streamable HTTP sur /mcp ou stdio.
Lecture seule = auto-autorisée. Écritures = file `pending_approval` (jamais d'envoi / suppression automatique)."""
from __future__ import annotations
from datetime import date
from mcp.server.fastmcp import FastMCP
from .config import get_settings
from .db import session_scope, init_db
from .services import audit, domain, mcp_actions, state_sync  # noqa: F401

mcp = FastMCP("Locus", stateless_http=True, json_response=True)
mcp.settings.streamable_http_path = "/"


def _configure_security() -> None:
    """Autorise le nom public (ex. Tailscale Funnel) défini par LOCUS_PUBLIC_HOST dans .env."""
    host = get_settings().public_host.strip().replace("https://", "").strip("/")
    if not host:
        return
    try:
        from mcp.server.transport_security import TransportSecuritySettings
    except ImportError:
        return
    mcp.settings.transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[host, f"{host}:*", "localhost:*", "127.0.0.1:*"],
        allowed_origins=[f"https://{host}", "http://localhost:*", "http://127.0.0.1:*"],
    )


_configure_security()


def _ro(name, fn):
    with session_scope() as db:
        audit.log(db, "mcp", f"read:{name}")
        return domain.jsonable(fn(db))


@mcp.tool()
def list_properties() -> list:
    """[LECTURE] Liste les biens avec DPE, zonage et loyer."""
    return _ro("list_properties", domain.list_properties)


@mcp.tool()
def get_calendar_countdown(include_done: bool = False) -> list:
    """[LECTURE] Échéances avec compte à rebours (J-3, Aujourd'hui, En retard...)."""
    return _ro("get_calendar_countdown", lambda db: domain.calendar_countdown(db, include_done=include_done))


@mcp.tool()
def list_rent_status(period: str = "") -> list:
    """[LECTURE] Statut des loyers (YYYY-MM optionnel) : avis d'échéance / reçu / quittance et retard."""
    return _ro("list_rent_status", lambda db: domain.rent_status(db, period or None))


@mcp.tool()
def calculate_irl_revision(property_id: str, year: int = 0, quarter: str = "") -> dict:
    """[LECTURE] Calcule le loyer révisé (IRL) d'un bien ; gel si DPE F/G."""
    return _ro("calculate_irl_revision", lambda db: domain.calculate_irl(db, property_id, year or None, quarter or None))


@mcp.tool()
def simulate_charge_regularization(property_id: str, period_start: str, period_end: str, occupation_start: str = "", occupation_end: str = "") -> dict:
    """[LECTURE] Simule la régularisation des charges (décret 87-713, prorata temporis)."""
    f = lambda s: date.fromisoformat(s) if s else None
    return _ro("simulate_charge_regularization", lambda db: domain.simulate_regularization(db, property_id, f(period_start), f(period_end), f(occupation_start), f(occupation_end)))


@mcp.tool()
def get_tax_summary(year: int = 2026) -> dict:
    """[LECTURE] Comparatif micro-foncier / réel 2044 et LMNP micro-BIC / réel (aide préparatoire)."""
    return _ro("get_tax_summary", lambda db: domain.tax_summary(db, year))


@mcp.tool()
def search_documents(query: str) -> list:
    """[LECTURE] Recherche plein texte dans les documents déposés."""
    return _ro("search_documents", lambda db: domain.search_documents(db, query))


@mcp.tool()
def read_muse_memory(property_id: str = "") -> list:
    """[LECTURE] Mémoire persistante de Muse (règles, préférences, faits)."""
    return _ro("read_muse_memory", lambda db: domain.read_memory(db, property_id or None))


@mcp.tool()
def get_legal_watch_updates(unread_only: bool = True) -> list:
    """[LECTURE] Dernières alertes de veille légale."""
    return _ro("get_legal_watch_updates", lambda db: domain.watch_updates(db, unread_only))


@mcp.tool()
def export_context_bundle(year: int = 0) -> dict:
    """[LECTURE] Contexte complet (biens, loyers, échéances, fiscalité, mémoire) pour Muse."""
    return _ro("export_context_bundle", lambda db: domain.context_bundle(db, year or None))


def _w(tool, payload):
    with session_scope() as db:
        return mcp_actions.queue(db, tool, payload)


@mcp.tool()
def draft_receipt_email(rent_call_id: str, body: str = "") -> dict:
    """[ÉCRITURE - validation humaine] Prépare un brouillon .eml (aucun envoi)."""
    return _w("draft_receipt_email", {"rent_call_id": rent_call_id, "body": body})


@mcp.tool()
def prepare_unpaid_reminder(rent_call_id: str, property_id: str = "all") -> dict:
    """[ÉCRITURE - validation humaine] Prépare une relance d'impayé (sans frais pour le locataire)."""
    return _w("prepare_unpaid_reminder", {"rent_call_id": rent_call_id, "property_id": property_id})


@mcp.tool()
def save_muse_memory(title: str, text: str, scope: str = "general", property_id: str = "") -> dict:
    """[ÉCRITURE - validation humaine] Propose d'enregistrer une information en mémoire."""
    return _w("save_muse_memory", {"title": title, "text": text, "scope": scope, "property_id": property_id or None})


@mcp.tool()
def classify_document(document_id: int, kind: str) -> dict:
    """[ÉCRITURE - validation humaine] Propose une classification de document."""
    return _w("classify_document", {"document_id": document_id, "kind": kind})


@mcp.tool()
def create_reminder(title: str, date_iso: str, property_id: str = "all", category: str = "Général") -> dict:
    """[ÉCRITURE - validation humaine] Propose un rappel (date YYYY-MM-DD)."""
    return _w("create_reminder", {"title": title, "date": date_iso, "property_id": property_id, "category": category})


@mcp.tool()
def propose_charge_entry(property_id: str, label: str, amount: float, nature: str = "") -> dict:
    """[ÉCRITURE - validation humaine] Propose une dépense de charge (classée automatiquement selon le décret 87-713)."""
    return _w("propose_charge_entry", {"property_id": property_id, "label": label, "amount": amount, "nature": nature})


def run_stdio():
    init_db()
    mcp.settings.streamable_http_path = "/mcp"
    mcp.run(transport="stdio")


if __name__ == "__main__":
    run_stdio()
