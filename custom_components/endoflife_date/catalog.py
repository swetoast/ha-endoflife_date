"""Local database/cache and search helpers for endoflife.date."""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
import re
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

from .const import (
    API_BASE_URL,
    CATALOG_TTL_SECONDS,
    DOMAIN,
    STORAGE_KEY_CATALOG,
    STORAGE_VERSION,
)

_LOGGER = logging.getLogger(__name__)

# Common aliases that map user/hardware queries to endoflife.date product slugs
PRODUCT_ALIASES: dict[str, str] = {
    "pixel 8 pro": "pixel",
    "pixel 9 pro": "pixel",
    "pixel phone": "pixel",
    "google tv streamer": "chromecast",
    "google tv streamer 4k": "chromecast",
    "tv streamer": "chromecast",
    "ubuntu lts": "ubuntu",
    "ubuntu 22.04": "ubuntu",
    "ubuntu 24.04": "ubuntu",
    "ubuntu 26.04": "ubuntu",
    "node": "nodejs",
    "postgres": "postgresql",
    "k8s": "kubernetes",
}


def _normalize(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


class CatalogStore:
    """Persistent local cache for products and release cycles."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, STORAGE_KEY_CATALOG
        )
        self._data: dict[str, Any] = {
            "products_updated_at": None,
            "products": [],
            "cycles": {},  # product -> {"updated_at": iso, "releases": [str]}
        }
        self._lock = asyncio.Lock()
        self._loaded = False

    async def async_load(self) -> None:
        """Load cached catalog from .storage."""
        async with self._lock:
            if self._loaded:
                return
            stored = await self._store.async_load()
            if isinstance(stored, dict):
                self._data["products_updated_at"] = stored.get("products_updated_at")
                self._data["products"] = list(stored.get("products") or [])
                self._data["cycles"] = dict(stored.get("cycles") or {})
            self._loaded = True

    @staticmethod
    def _is_fresh(iso_ts: str | None, ttl: int = CATALOG_TTL_SECONDS) -> bool:
        if not iso_ts:
            return False
        try:
            dt = datetime.fromisoformat(iso_ts)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return (datetime.now(timezone.utc) - dt).total_seconds() < ttl
        except ValueError:
            return False

    async def async_get_products(self, force_refresh: bool = False) -> list[str]:
        """Return cached product slugs, refreshing from API only when stale or forced."""
        await self.async_load()
        products = list(self._data.get("products") or [])
        if not force_refresh and products and self._is_fresh(self._data.get("products_updated_at")):
            return products

        try:
            fetched = await self._fetch_products_from_api()
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Catalog product refresh failed, using local cache: %s", err)
            return products

        async with self._lock:
            if fetched:
                self._data["products"] = fetched
                self._data["products_updated_at"] = datetime.now(timezone.utc).isoformat()
                await self._store.async_save(self._data)
            return list(self._data.get("products") or [])

    async def async_get_cycles(self, product: str, force_refresh: bool = False) -> list[str]:
        """Return cached release cycles for a product."""
        await self.async_load()
        slug = self.resolve_alias(product)
        cycles_map: dict[str, Any] = self._data.setdefault("cycles", {})
        entry = cycles_map.get(slug) or {}
        cached = list(entry.get("releases") or [])

        if not force_refresh and cached and self._is_fresh(entry.get("updated_at")):
            return cached

        try:
            fetched = await self._fetch_cycles_from_api(slug)
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("Catalog cycle refresh for %s failed: %s", slug, err)
            return cached

        async with self._lock:
            cycles_map[slug] = {
                "updated_at": datetime.now(timezone.utc).isoformat(),
                "releases": fetched,
            }
            await self._store.async_save(self._data)
        return fetched

    async def async_refresh_all(self, include_existing_cycles: bool = True) -> dict[str, int]:
        """Force refresh product database and cached cycles."""
        products = await self.async_get_products(force_refresh=True)
        refreshed_cycles = 0
        if include_existing_cycles:
            cached_slugs = list((self._data.get("cycles") or {}).keys())
            for slug in cached_slugs:
                await self.async_get_cycles(slug, force_refresh=True)
                refreshed_cycles += 1
        return {"products": len(products), "cycles_refreshed": refreshed_cycles}

    def resolve_alias(self, query: str) -> str:
        """Map known aliases to canonical endoflife.date product slugs."""
        norm = _normalize(query)
        if norm in PRODUCT_ALIASES:
            return PRODUCT_ALIASES[norm]
        return query.strip().lower()

    def search_products(self, query: str, limit: int = 25) -> list[str]:
        """Rank local cached products by exact, prefix, alias, and token matches."""
        products: list[str] = list(self._data.get("products") or [])
        if not query.strip():
            return products[:limit]

        resolved = self.resolve_alias(query)
        q_norm = _normalize(resolved)
        tokens = [t for t in q_norm.split() if t]

        scored: list[tuple[int, str]] = []
        for slug in products:
            s_norm = _normalize(slug)
            score = 0
            if slug == resolved:
                score += 100
            if s_norm.startswith(q_norm):
                score += 60
            if q_norm in s_norm:
                score += 40
            if tokens and all(t in s_norm for t in tokens):
                score += 25
            if score > 0:
                scored.append((score, slug))

        scored.sort(key=lambda item: (-item[0], item[1]))
        return [slug for _, slug in scored[:limit]]

    async def _fetch_products_from_api(self) -> list[str]:
        session = async_get_clientsession(self._hass)
        async with session.get(
            API_BASE_URL,
            timeout=aiohttp.ClientTimeout(total=15),
            headers={"Accept": "application/json"},
        ) as response:
            if response.status != 200:
                raise aiohttp.ClientError(f"HTTP {response.status}")
            payload = await response.json()

        result = payload.get("result", payload)
        if isinstance(result, list):
            names: list[str] = []
            for item in result:
                if isinstance(item, str):
                    names.append(item)
                elif isinstance(item, dict) and item.get("name"):
                    names.append(str(item["name"]))
            return sorted(set(names))
        return []

    async def _fetch_cycles_from_api(self, product: str) -> list[str]:
        session = async_get_clientsession(self._hass)
        url = f"{API_BASE_URL}/{product}"
        async with session.get(
            url,
            timeout=aiohttp.ClientTimeout(total=15),
            headers={"Accept": "application/json"},
        ) as response:
            if response.status == 404:
                return []
            if response.status != 200:
                raise aiohttp.ClientError(f"HTTP {response.status}")
            payload = await response.json()

        result = payload.get("result", payload)
        releases = result.get("releases", []) if isinstance(result, dict) else []
        return [str(r["name"]) for r in releases if isinstance(r, dict) and r.get("name")]


def get_catalog_store(hass: HomeAssistant) -> CatalogStore:
    """Get or create the singleton CatalogStore for this Home Assistant instance."""
    domain_data = hass.data.setdefault(DOMAIN, {})
    store = domain_data.get("catalog_store")
    if not isinstance(store, CatalogStore):
        store = CatalogStore(hass)
        domain_data["catalog_store"] = store
    return store
