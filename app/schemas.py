from __future__ import annotations
from datetime import date
from typing import Literal
from pydantic import BaseModel, Field


class ReminderIn(BaseModel):
    id: str | None = None
    title: str = Field(min_length=1, max_length=300)
    date: date
    propertyId: str = "all"
    category: str = "Général"
    notes: str = ""


class PaymentIn(BaseModel):
    amount: float = Field(gt=0)
    paid_on: date | None = None
    method: Literal["virement", "cheque", "especes", "prelevement"] = "virement"


class RegularizationIn(BaseModel):
    property_id: str
    period_start: date
    period_end: date
    occupation_start: date | None = None
    occupation_end: date | None = None
    months_paid: float | None = None


class IrlIn(BaseModel):
    year: int = Field(ge=1998)
    quarter: Literal["T1", "T2", "T3", "T4"]
    value: float = Field(gt=0)
    yoy_pct: float | None = None
    zone: Literal["Hexagone", "Outre-mer", "Corse"] = "Hexagone"
    jo_date: date | None = None
    insee_date: date | None = None
    source_url: str = "https://www.insee.fr/fr/statistiques/serie/001515333"


class MemoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)
    scope: str = "general"
    property_id: str | None = None


class RespondIn(BaseModel):
    answer: str = Field(min_length=1)
    sensitive: bool = False


class ExportIn(BaseModel):
    format: Literal["json", "markdown", "pdf"] = "json"
    categories: list[str] = ["baux", "charges", "comptabilite", "fiscalite", "rappels", "memoire", "veille"]
    property_ids: list[str] | None = None
    year: int = 2026
    anonymize: bool = False


class DocumentGenIn(BaseModel):
    kind: Literal["auto", "avis_echeance", "quittance", "recu"] = "auto"
    save_eml: bool = False
