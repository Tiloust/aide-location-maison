"""Veille légale : sources officielles, mots-clés, dédup par hash d'URL, résumé simple."""
from __future__ import annotations
import hashlib, re
import xml.etree.ElementTree as ET
from abc import ABC, abstractmethod
from datetime import datetime
import httpx
from sqlalchemy import select
from ..config import get_settings
from ..models import LegalWatchItem, Property
from . import audit

SOURCES = [
    ("Service-Public", "https://www.service-public.fr/rss/actualites.rss"),
    ("Légifrance", "https://www.legifrance.gouv.fr/"),
    ("ANIL", "https://www.anil.org/actualites/"),
    ("INSEE IRL", "https://www.insee.fr/fr/statistiques/serie/001515333"),
    ("impots.gouv.fr", "https://www.impots.gouv.fr/actualites"),
    ("Ecologie.gouv", "https://www.ecologie.gouv.fr/actualites"),
]
KEYWORDS = ["irl", "indice de référence des loyers", "zone tendue", "87-713", "charges récupérables", "quittance", "dpe", "passoire",
            "alur", "micro-foncier", "2044", "lmnp", "micro-bic", "impayé", "trêve hivernale", "nailloux", "toulouse"]
HIGH = ("irl", "zone tendue", "dpe", "passoire", "décret", "loi")


class WebSearchProvider(ABC):
    name = "base"

    @abstractmethod
    def fetch(self) -> list[dict]: ...


class RssProvider(WebSearchProvider):
    """Flux RSS ou scraping léger de liens (sans dépendance lourde)."""
    name = "rss"

    def fetch(self) -> list[dict]:
        out: list[dict] = []
        with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": "Locus/1.0 (veille locale)"}) as c:
            for src, url in SOURCES:
                try:
                    r = c.get(url)
                    r.raise_for_status()
                except Exception:
                    continue
                txt = r.text
                try:
                    root = ET.fromstring(r.content)
                    for it in root.iter("item"):
                        out.append({"source": src, "title": (it.findtext("title") or "").strip(), "url": (it.findtext("link") or url).strip(),
                                    "desc": re.sub("<[^>]+>", " ", it.findtext("description") or ""), "published": it.findtext("pubDate") or ""})
                except ET.ParseError:
                    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', txt, re.S):
                        title = re.sub("<[^>]+>", " ", m.group(2)).strip()
                        if len(title) > 25:
                            href = m.group(1)
                            if href.startswith("/"):
                                href = "/".join(url.split("/")[:3]) + href
                            out.append({"source": src, "title": re.sub(r"\s+", " ", title), "url": href, "desc": "", "published": ""})
        return out


class ApiProvider(WebSearchProvider):
    """Branchement optionnel : LOCUS_SEARCH_API_URL (GET ?q=) retournant [{title,url,snippet,source}]."""
    name = "api"

    def fetch(self) -> list[dict]:
        s = get_settings()
        res: list[dict] = []
        if not s.search_api_url:
            return res
        with httpx.Client(timeout=20, headers={"Authorization": f"Bearer {s.search_api_key}"} if s.search_api_key else {}) as c:
            for kw in KEYWORDS[:8]:
                try:
                    for r in c.get(s.search_api_url, params={"q": f"{kw} location logement"}).json():
                        res.append({"source": r.get("source", "API"), "title": r.get("title", ""), "url": r.get("url", ""), "desc": r.get("snippet", ""), "published": ""})
                except Exception:
                    continue
        return res


def providers() -> list[WebSearchProvider]:
    ps: list[WebSearchProvider] = [RssProvider()]
    if get_settings().search_api_url:
        ps.append(ApiProvider())
    return ps


def simple_summary(title: str, desc: str, props: list[str]) -> str:
    base = re.sub(r"\s+", " ", desc or title).strip()[:260]
    concerned = ", ".join(props) if props else "vos biens (à vérifier)"
    return f"{base} Ce que ça change pour vos biens : à examiner pour {concerned}."


def run_watch(db, items: list[dict] | None = None) -> dict:
    items = items if items is not None else [i for p in providers() for i in p.fetch()]
    props = list(db.scalars(select(Property)))
    new = 0
    for it in items:
        blob = f"{it['title']} {it.get('desc','')}".lower()
        hits = [k for k in KEYWORDS if k in blob]
        if not hits or not it.get("url"):
            continue
        h = hashlib.sha256(it["url"].encode()).hexdigest()
        if db.scalar(select(LegalWatchItem.id).where(LegalWatchItem.url_hash == h)):
            continue
        concerned = [p.name for p in props if p.city.lower() in blob or p.postal in blob or "dpe" in hits or "irl" in hits]
        db.add(LegalWatchItem(source=it["source"], url=it["url"], url_hash=h, title=it["title"][:400],
                              summary=simple_summary(it["title"], it.get("desc", ""), concerned),
                              impact_level="high" if any(x in blob for x in HIGH) else "info", properties_concerned=concerned,
                              published=it.get("published", "")))
        new += 1
    audit.log(db, "scheduler", "watch_run", f"{datetime.now():%d/%m/%Y %H:%M} - {len(items)} éléments lus, {new} nouveaux")
    return {"checked": len(items), "new": new}
