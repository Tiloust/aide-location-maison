"""Schéma SQLite (SQLAlchemy 2). Montants en EUR (Float arrondi à 2 décimales côté règles)."""
from __future__ import annotations
from datetime import date, datetime
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, JSON, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base


class TS:
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Property(Base, TS):
    __tablename__ = "properties"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # id conservé du front (ex. "nailloux")
    name: Mapped[str] = mapped_column(String(200))
    address: Mapped[str] = mapped_column(String(300), default="")
    city: Mapped[str] = mapped_column(String(120), default="")
    postal: Mapped[str] = mapped_column(String(10), default="")
    insee: Mapped[str] = mapped_column(String(5), default="")
    surface: Mapped[float] = mapped_column(Float, default=0)
    rental_type: Mapped[str] = mapped_column(String(40), default="nu")  # nu | meuble
    tax_regime: Mapped[str] = mapped_column(String(60), default="Réel (2044)")
    dpe_letter: Mapped[str] = mapped_column(String(1), default="D")
    dpe_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    dpe_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    tight_zone: Mapped[bool] = mapped_column(Boolean, default=False)
    tight_zone_note: Mapped[str] = mapped_column(Text, default="")
    tight_zone_source: Mapped[str] = mapped_column(String(300), default="")
    tight_zone_checked_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    rent_control: Mapped[bool] = mapped_column(Boolean, default=False)
    former_owner_info: Mapped[str] = mapped_column(Text, default="")
    syndic_info: Mapped[str] = mapped_column(Text, default="")
    pno_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    extra: Mapped[dict] = mapped_column(JSON, default=dict)  # diagnostics, contacts bruts, champs front non normalisés
    leases: Mapped[list["Lease"]] = relationship(back_populates="property", cascade="all, delete-orphan")


class Tenant(Base, TS):
    __tablename__ = "tenants"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(200), default="")
    phone: Mapped[str] = mapped_column(String(40), default="")
    iban: Mapped[str] = mapped_column(String(40), default="")


class Contact(Base, TS):
    __tablename__ = "contacts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[str | None] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"), nullable=True)
    role: Mapped[str] = mapped_column(String(40))  # garant|visale|gli|syndic|assureur|artisan
    name: Mapped[str] = mapped_column(String(200), default="")
    details: Mapped[str] = mapped_column(Text, default="")


class Lease(Base, TS):
    __tablename__ = "leases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    tenant_id: Mapped[int | None] = mapped_column(ForeignKey("tenants.id"), nullable=True)
    lease_type: Mapped[str] = mapped_column(String(40), default="vide")
    effective_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    duration_months: Mapped[int] = mapped_column(Integer, default=36)
    rent_hc: Mapped[float] = mapped_column(Float, default=0)
    charges_amount: Mapped[float] = mapped_column(Float, default=0)
    charges_mode: Mapped[str] = mapped_column(String(20), default="provision")  # provision | forfait
    deposit: Mapped[float] = mapped_column(Float, default=0)
    due_day: Mapped[int] = mapped_column(Integer, default=5)
    irl_quarter: Mapped[str] = mapped_column(String(2), default="T3")
    irl_ref_value: Mapped[float] = mapped_column(Float, default=0)
    resolutory_clause: Mapped[bool] = mapped_column(Boolean, default=True)
    electronic_delivery_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    electronic_consent_proof: Mapped[str] = mapped_column(Text, default="")
    electronic_consent_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    guarantor: Mapped[str] = mapped_column(String(300), default="")
    exit_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    mrh_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    property: Mapped[Property] = relationship(back_populates="leases")
    tenant: Mapped[Tenant | None] = relationship()


class RentCall(Base, TS):
    __tablename__ = "rent_calls"
    __table_args__ = (UniqueConstraint("property_id", "period"),)
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    lease_id: Mapped[int | None] = mapped_column(ForeignKey("leases.id"), nullable=True)
    period: Mapped[str] = mapped_column(String(7))  # YYYY-MM
    rent_hc: Mapped[float] = mapped_column(Float, default=0)
    charges: Mapped[float] = mapped_column(Float, default=0)
    doc_number: Mapped[str] = mapped_column(String(40), default="")
    doc_kind: Mapped[str] = mapped_column(String(20), default="avis_echeance")
    pdf_path: Mapped[str] = mapped_column(String(300), default="")
    send_status: Mapped[str] = mapped_column(String(40), default="a_envoyer")
    sent_channel: Mapped[str] = mapped_column(String(40), default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    payments: Mapped[list["Payment"]] = relationship(cascade="all, delete-orphan")


class Payment(Base, TS):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rent_call_id: Mapped[str] = mapped_column(ForeignKey("rent_calls.id", ondelete="CASCADE"))
    paid_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    amount: Mapped[float] = mapped_column(Float, default=0)
    method: Mapped[str] = mapped_column(String(30), default="virement")


class ChargeOwner(Base, TS):
    __tablename__ = "charges_owner"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    label: Mapped[str] = mapped_column(String(300))
    nature: Mapped[str] = mapped_column(String(60), default="")
    amount: Mapped[float] = mapped_column(Float, default=0)
    share_pct: Mapped[float] = mapped_column(Float, default=100)
    period_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    period_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    teom: Mapped[bool] = mapped_column(Boolean, default=False)
    pending_approval: Mapped[bool] = mapped_column(Boolean, default=False)


class ChargeRecoverable(Base, TS):
    __tablename__ = "charges_recoverable"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    charge_owner_id: Mapped[str] = mapped_column(ForeignKey("charges_owner.id", ondelete="CASCADE"), unique=True)
    decree_category: Mapped[str] = mapped_column(String(60), default="non_recuperable")
    recoverable: Mapped[bool] = mapped_column(Boolean, default=False)
    rate_pct: Mapped[float] = mapped_column(Float, default=0)
    note: Mapped[str] = mapped_column(Text, default="")


class ChargeRegularization(Base, TS):
    __tablename__ = "charge_regularizations"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    period_start: Mapped[date] = mapped_column(Date)
    period_end: Mapped[date] = mapped_column(Date)
    occupation_start: Mapped[date | None] = mapped_column(Date, nullable=True)
    occupation_end: Mapped[date | None] = mapped_column(Date, nullable=True)
    occupation_days: Mapped[int] = mapped_column(Integer, default=0)
    provisions_called: Mapped[float] = mapped_column(Float, default=0)
    real_recoverable: Mapped[float] = mapped_column(Float, default=0)
    balance: Mapped[float] = mapped_column(Float, default=0)
    new_monthly_provision: Mapped[float] = mapped_column(Float, default=0)
    sent_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    justificatifs_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="brouillon")
    detail: Mapped[dict] = mapped_column(JSON, default=dict)


class IrlIndex(Base, TS):
    __tablename__ = "irl_indices"
    __table_args__ = (UniqueConstraint("year", "quarter", "zone"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    year: Mapped[int] = mapped_column(Integer)
    quarter: Mapped[str] = mapped_column(String(2))
    zone: Mapped[str] = mapped_column(String(20), default="Hexagone")
    value: Mapped[float] = mapped_column(Float)
    yoy_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    insee_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    jo_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    source_url: Mapped[str] = mapped_column(String(400), default="https://www.insee.fr/fr/statistiques/serie/001515333")


class ZoneReference(Base, TS):
    __tablename__ = "zone_reference"
    insee: Mapped[str] = mapped_column(String(5), primary_key=True)
    commune: Mapped[str] = mapped_column(String(120), default="")
    status: Mapped[str] = mapped_column(String(20), default="inconnu")
    source: Mapped[str] = mapped_column(String(300), default="")


class LedgerEntry(Base, TS):
    __tablename__ = "ledger_entries"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    property_id: Mapped[str] = mapped_column(String(64), default="all")
    entry_date: Mapped[date] = mapped_column(Date)
    kind: Mapped[str] = mapped_column(String(40))  # Recette | Dépense déductible | Dépense non déductible
    cat_2044: Mapped[str] = mapped_column(String(10), default="")
    cat_lmnp: Mapped[str] = mapped_column(String(60), default="")
    label: Mapped[str] = mapped_column(String(300))
    amount: Mapped[float] = mapped_column(Float)
    deductible: Mapped[bool] = mapped_column(Boolean, default=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id"), nullable=True)
    pending_approval: Mapped[bool] = mapped_column(Boolean, default=False)


class Reminder(Base, TS):
    __tablename__ = "reminders"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(300))
    due_date: Mapped[date] = mapped_column(Date)
    property_id: Mapped[str] = mapped_column(String(64), default="all")
    category: Mapped[str] = mapped_column(String(40), default="Général")
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    postponed_to: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")
    link: Mapped[str] = mapped_column(String(40), default="calendrier")
    recurrence: Mapped[str] = mapped_column(String(20), default="")  # "" | monthly | yearly
    auto_generated: Mapped[bool] = mapped_column(Boolean, default=False)
    pending_approval: Mapped[bool] = mapped_column(Boolean, default=False)


class CalendarEvent(Base, TS):
    __tablename__ = "calendar_events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    reminder_id: Mapped[str | None] = mapped_column(ForeignKey("reminders.id", ondelete="CASCADE"), nullable=True)
    title: Mapped[str] = mapped_column(String(300))
    event_date: Mapped[date] = mapped_column(Date)
    alert_offsets: Mapped[list] = mapped_column(JSON, default=lambda: [30, 14, 7, 3, 2, 1, 0])
    last_alert_sent: Mapped[int | None] = mapped_column(Integer, nullable=True)


class UnpaidCase(Base, TS):
    __tablename__ = "unpaid_cases"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[str] = mapped_column(ForeignKey("properties.id", ondelete="CASCADE"))
    rent_call_id: Mapped[str | None] = mapped_column(ForeignKey("rent_calls.id"), nullable=True)
    amount_due: Mapped[float] = mapped_column(Float, default=0)
    stage: Mapped[str] = mapped_column(String(40), default="rappel_courtois")
    history: Mapped[list] = mapped_column(JSON, default=list)
    documents: Mapped[list] = mapped_column(JSON, default=list)
    insurer_contact: Mapped[str] = mapped_column(String(300), default="")
    status: Mapped[str] = mapped_column(String(20), default="ouvert")


class Document(Base, TS):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    property_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    name: Mapped[str] = mapped_column(String(200))
    stored_path: Mapped[str] = mapped_column(String(400))
    mime: Mapped[str] = mapped_column(String(80))
    size: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), unique=True)
    extracted_text: Mapped[str] = mapped_column(Text, default="")
    detected_kind: Mapped[str] = mapped_column(String(40), default="autre")
    status: Mapped[str] = mapped_column(String(30), default="awaiting_instruction")
    summary: Mapped[str] = mapped_column(Text, default="")
    action_taken: Mapped[str] = mapped_column(Text, default="")


class MuseInboxThread(Base, TS):
    __tablename__ = "muse_inbox_threads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), nullable=True)
    role: Mapped[str] = mapped_column(String(10), default="muse")
    question: Mapped[str] = mapped_column(Text, default="")
    user_response: Mapped[str] = mapped_column(Text, default="")
    action_executed: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(30), default="awaiting_instruction")


class MuseMemory(Base, TS):
    __tablename__ = "muse_memory"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200))
    text: Mapped[str] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(String(30), default="general")  # regle_bien | preference | fait_pdf | decision
    property_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_document_id: Mapped[int | None] = mapped_column(ForeignKey("documents.id", ondelete="SET NULL"), nullable=True)
    pending_approval: Mapped[bool] = mapped_column(Boolean, default=False)


class LegalWatchItem(Base, TS):
    __tablename__ = "legal_watch_items"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    checked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    source: Mapped[str] = mapped_column(String(120))
    url: Mapped[str] = mapped_column(String(500))
    url_hash: Mapped[str] = mapped_column(String(64), unique=True)
    title: Mapped[str] = mapped_column(String(400))
    summary: Mapped[str] = mapped_column(Text, default="")
    impact_level: Mapped[str] = mapped_column(String(10), default="info")
    properties_concerned: Mapped[list] = mapped_column(JSON, default=list)
    published: Mapped[str] = mapped_column(String(30), default="")
    read: Mapped[bool] = mapped_column(Boolean, default=False)
    handled: Mapped[bool] = mapped_column(Boolean, default=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    actor: Mapped[str] = mapped_column(String(40), default="user")  # user | mcp | scheduler
    action: Mapped[str] = mapped_column(String(80))
    detail: Mapped[str] = mapped_column(Text, default="")


class PendingAction(Base, TS):
    """File de validation humaine (pending_approval) pour les actions MCP sensibles."""
    __tablename__ = "pending_actions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    tool: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(20), default="pending_approval")  # approved | rejected
    decided_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class KV(Base, TS):
    """Préférences d'interface et config (thème, mode simple, watchConfig, mcpConfig...)."""
    __tablename__ = "kv"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)
