from __future__ import annotations

import json
import math
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Literal, Protocol

Season = Literal["wet", "dry", "transition"]
EnvSource = Literal["open_meteo", "open_meteo_cache"]

_OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
_WET_14D_MM_THRESHOLD = 100.0
_DRY_14D_MM_THRESHOLD = 25.0


class EnvironmentLookupError(RuntimeError):
    """Raised when live elevation or rainfall lookup cannot produce valid data."""


@dataclass(frozen=True, slots=True)
class EnvironmentSnapshot:
    elevation_m: int
    recent_14d_rainfall_mm: float
    inferred_season: Season
    source: EnvSource


class EnvironmentLookup(Protocol):
    def lookup(self, *, latitude: float, longitude: float) -> EnvironmentSnapshot: ...


def infer_season_from_14d_rainfall(rainfall_mm: float) -> Season:
    """Map rolling 14-day rainfall total (mm) to an Indonesian planting season band.

    Thresholds align with BMKG monthly rainfall conventions scaled to 14 days:
    >= 100 mm (~215 mm/month) -> wet; <= 25 mm (~54 mm/month) -> dry; else transition.
    """
    if rainfall_mm >= _WET_14D_MM_THRESHOLD:
        return "wet"
    if rainfall_mm <= _DRY_14D_MM_THRESHOLD:
        return "dry"
    return "transition"


def _cache_key(latitude: float, longitude: float) -> tuple[float, float]:
    # Quantize to 0.05 degree (~5.5 km) cells so nearby requests share cached weather data.
    return (round(latitude * 20.0) / 20.0, round(longitude * 20.0) / 20.0)


def _parse_open_meteo_payload(raw_bytes: bytes) -> tuple[int, float]:
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise EnvironmentLookupError("Open-Meteo returned invalid JSON.") from exc

    if not isinstance(payload, dict):
        raise EnvironmentLookupError("Open-Meteo payload must be a JSON object.")

    elevation_raw = payload.get("elevation")
    if not isinstance(elevation_raw, (int, float)) or not math.isfinite(float(elevation_raw)):
        raise EnvironmentLookupError("Open-Meteo payload missing valid elevation.")
    elevation_m = max(0, round(float(elevation_raw)))

    daily = payload.get("daily")
    if not isinstance(daily, dict):
        raise EnvironmentLookupError("Open-Meteo payload missing daily weather block.")
    precip = daily.get("precipitation_sum")
    if not isinstance(precip, list) or not precip:
        raise EnvironmentLookupError("Open-Meteo payload missing daily precipitation_sum.")

    valid_days: list[float] = []
    for item in precip:
        if item is None:
            continue
        if not isinstance(item, (int, float)) or not math.isfinite(float(item)):
            raise EnvironmentLookupError("Open-Meteo precipitation_sum contains non-finite value.")
        val = float(item)
        if val < 0.0:
            raise EnvironmentLookupError("Open-Meteo precipitation_sum contains negative value.")
        valid_days.append(val)

    if not valid_days:
        raise EnvironmentLookupError("Open-Meteo precipitation_sum contained no numeric days.")

    # Use up to the last 14 completed/observed days for a consistent rolling window.
    rainfall_14d = round(sum(valid_days[-14:]), 1)
    return elevation_m, rainfall_14d


class OpenMeteoClient:
    """Thread-safe, TTL-cached Open-Meteo elevation and 14-day rainfall lookup client."""

    def __init__(
        self,
        *,
        base_url: str = _OPEN_METEO_FORECAST_URL,
        timeout_seconds: float = 4.0,
        ttl_seconds: float = 3_600.0,
        max_cache_entries: int = 512,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("OpenMeteoClient base_url must use https://")
        self._base_url = base_url
        self._timeout_seconds = timeout_seconds
        self._ttl_seconds = ttl_seconds
        self._max_cache_entries = max_cache_entries
        self._lock = threading.Lock()
        self._cache: dict[tuple[float, float], tuple[float, int, float]] = {}

    def lookup(self, *, latitude: float, longitude: float) -> EnvironmentSnapshot:
        key = _cache_key(latitude, longitude)
        now = time.monotonic()

        with self._lock:
            cached = self._cache.get(key)
            if cached is not None:
                expires_at, elev_m, rain_mm = cached
                if expires_at > now:
                    return EnvironmentSnapshot(
                        elevation_m=elev_m,
                        recent_14d_rainfall_mm=rain_mm,
                        inferred_season=infer_season_from_14d_rainfall(rain_mm),
                        source="open_meteo_cache",
                    )
                self._cache.pop(key, None)

        query = urllib.parse.urlencode(
            {
                "latitude": f"{latitude:.4f}",
                "longitude": f"{longitude:.4f}",
                "daily": "precipitation_sum",
                "past_days": "14",
                "forecast_days": "1",
                "timezone": "Asia/Jakarta",
            }
        )
        req = urllib.request.Request(  # noqa: S310
            f"{self._base_url}?{query}",
            headers={"Accept": "application/json", "User-Agent": "LeafSentry/1.0"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=self._timeout_seconds) as resp:  # noqa: S310
                raw_bytes = resp.read(65_536)
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise EnvironmentLookupError(f"Open-Meteo request failed: {exc}") from exc

        elevation_m, rainfall_14d = _parse_open_meteo_payload(raw_bytes)

        with self._lock:
            if len(self._cache) >= self._max_cache_entries:
                expired = [k for k, (exp, _, _) in self._cache.items() if exp <= now]
                for k in expired:
                    self._cache.pop(k, None)
                if len(self._cache) >= self._max_cache_entries:
                    oldest_key = next(iter(self._cache))
                    self._cache.pop(oldest_key, None)
            self._cache[key] = (now + self._ttl_seconds, elevation_m, rainfall_14d)

        return EnvironmentSnapshot(
            elevation_m=elevation_m,
            recent_14d_rainfall_mm=rainfall_14d,
            inferred_season=infer_season_from_14d_rainfall(rainfall_14d),
            source="open_meteo",
        )
