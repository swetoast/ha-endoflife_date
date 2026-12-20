"""DataUpdateCoordinator for endoflife.date."""
from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import API_BASE_URL, DOMAIN, SOURCE_API, SOURCE_MANUAL

_LOGGER = logging.getLogger(__name__)


def _parse_date_and_days(raw: Any) -> tuple[str | None, int | None, bool]:
    """Parse an API date or boolean field into (iso_date, days_remaining, is_past)."""
    if isinstance(raw, str):
        try:
            parsed = datetime.strptime(raw[:10], "%Y-%m-%d").date()
            days = (parsed - date.today()).days
            return parsed.isoformat(), days, days <= 0
        except ValueError:
            _LOGGER.debug("Unparseable date value: %s", raw)
            return None, None, False
    if isinstance(raw, bool):
        return None, None, raw
    return None, None, False


class EndOfLifeCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinator to fetch release lifecycle data from API v1 or local manual dates."""

    def __init__(
        self,
        hass: HomeAssistant,
        product: str,
        cycle: str,
        scan_interval_hours: int,
        source: str = SOURCE_API,
        target_date: str | None = None,
        notes: str | None = None,
    ) -> None:
        self.product = product.strip().lower()
        self.cycle = cycle.strip()
        self.source = source
        self.target_date = target_date
        self.notes = notes or ""
        self._session = async_get_clientsession(hass)
        self.url = f"{API_BASE_URL}/{self.product}/releases/{self.cycle}"

        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{self.product}_{self.cycle}",
            update_interval=timedelta(hours=scan_interval_hours),
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch release data from endoflife.date or compute local manual entry."""
        if self.source == SOURCE_MANUAL:
            eol_date_str, days_until_eol, is_eol = _parse_date_and_days(self.target_date)
            return {
                "source": SOURCE_MANUAL,
                "product": self.product,
                "cycle": self.cycle,
                "name": f"{self.product} {self.cycle}",
                "is_eol": is_eol,
                "eol_date": eol_date_str,
                "days_until_eol": days_until_eol,
                "is_eoas": False,
                "eoas_date": None,
                "days_until_eoas": None,
                "is_eoes": False,
                "eoes_date": None,
                "days_until_eoes": None,
                "is_lts": False,
                "is_maintained": not is_eol,
                "release_date": None,
                "latest_version": None,
                "notes": self.notes,
                "link": None,
            }

        try:
            async with self._session.get(
                self.url,
                timeout=aiohttp.ClientTimeout(total=15),
                headers={"Accept": "application/json"},
            ) as response:
                if response.status == 404:
                    raise UpdateFailed(
                        f"Product '{self.product}' or cycle '{self.cycle}' not found (404)"
                    )
                if response.status != 200:
                    raise UpdateFailed(
                        f"Error fetching {self.url}: HTTP {response.status}"
                    )
                payload = await response.json()
        except aiohttp.ClientError as err:
            raise UpdateFailed(f"Network error contacting endoflife.date: {err}") from err
        except TimeoutError as err:
            raise UpdateFailed(f"Timeout contacting endoflife.date: {err}") from err

        result = payload.get("result", payload)

        eol_date_str, days_until_eol, eol_past = _parse_date_and_days(
            result.get("eolFrom") or result.get("eol")
        )
        is_eol = bool(result.get("isEol", False)) or eol_past

        eoas_date_str, days_until_eoas, eoas_past = _parse_date_and_days(
            result.get("eoasFrom") or result.get("support")
        )
        is_eoas = bool(result.get("isEoas", False)) or eoas_past

        eoes_date_str, days_until_eoes, eoes_past = _parse_date_and_days(
            result.get("eoesFrom") or result.get("extendedSupport")
        )
        is_eoes = bool(result.get("isEoes", False)) or eoes_past

        latest = result.get("latest") or {}
        latest_name = latest.get("name") if isinstance(latest, dict) else latest

        return {
            "source": SOURCE_API,
            "product": self.product,
            "cycle": self.cycle,
            "name": result.get("name", self.cycle),
            "is_eol": is_eol,
            "eol_date": eol_date_str,
            "days_until_eol": days_until_eol,
            "is_eoas": is_eoas,
            "eoas_date": eoas_date_str,
            "days_until_eoas": days_until_eoas,
            "is_eoes": is_eoes,
            "eoes_date": eoes_date_str,
            "days_until_eoes": days_until_eoes,
            "is_lts": bool(result.get("isLts", False)),
            "is_maintained": bool(result.get("isMaintained", not is_eol)),
            "release_date": result.get("releaseDate"),
            "latest_version": latest_name,
            "notes": self.notes,
            "link": result.get("link") or f"https://endoflife.date/{self.product}",
        }
