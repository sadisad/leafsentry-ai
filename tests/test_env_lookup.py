from __future__ import annotations

import json
import urllib.error
from typing import Any

import pytest
from fastapi.testclient import TestClient

from leafsentry.api import create_app
from leafsentry.env_lookup import (
    EnvironmentLookupError,
    EnvironmentSnapshot,
    OpenMeteoClient,
    _parse_open_meteo_payload,
    infer_season_from_14d_rainfall,
)
from leafsentry.schemas import Decision, SuitabilityRequest
from leafsentry.suitability import evaluate_suitability
from tests.fakes import FakePredictor


class _StubLookup:
    def __init__(self, snapshot: EnvironmentSnapshot | Exception) -> None:
        self._snapshot = snapshot
        self.calls = 0

    def lookup(self, *, latitude: float, longitude: float) -> EnvironmentSnapshot:
        del latitude, longitude
        self.calls += 1
        if isinstance(self._snapshot, Exception):
            raise self._snapshot
        return self._snapshot


class _FakeHTTPResponse:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self, _limit: int = -1) -> bytes:
        return self._payload

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def test_infer_season_from_14d_rainfall_thresholds() -> None:
    assert infer_season_from_14d_rainfall(0.0) == "dry"
    assert infer_season_from_14d_rainfall(25.0) == "dry"
    assert infer_season_from_14d_rainfall(60.0) == "transition"
    assert infer_season_from_14d_rainfall(100.0) == "wet"
    assert infer_season_from_14d_rainfall(180.5) == "wet"


def test_parse_open_meteo_payload_valid_and_errors() -> None:
    good = json.dumps(
        {
            "elevation": 1252.4,
            "daily": {"precipitation_sum": [10.0, 5.5, None, 20.0]},
        }
    ).encode()
    assert _parse_open_meteo_payload(good) == (1252, 35.5)

    for bad in [
        b"not-json",
        b"[]",
        json.dumps({"elevation": "high", "daily": {"precipitation_sum": [1.0]}}).encode(),
        json.dumps({"elevation": 100, "daily": {}}).encode(),
        json.dumps({"elevation": 100, "daily": {"precipitation_sum": [-1.0]}}).encode(),
        json.dumps({"elevation": 100, "daily": {"precipitation_sum": [None]}}).encode(),
    ]:
        with pytest.raises(EnvironmentLookupError):
            _parse_open_meteo_payload(bad)


def test_open_meteo_client_requires_https_and_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError, match="https://"):
        OpenMeteoClient(base_url="http://api.open-meteo.com/v1/forecast")

    calls = 0

    def fake_urlopen(_req: Any, timeout: float = 4.0) -> _FakeHTTPResponse:
        nonlocal calls
        del timeout
        calls += 1
        body = json.dumps(
            {
                "elevation": 1250.0,
                "daily": {"precipitation_sum": [12.0] * 14},
            }
        ).encode()
        return _FakeHTTPResponse(body)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = OpenMeteoClient(ttl_seconds=60.0, max_cache_entries=2)

    first = client.lookup(latitude=-6.81, longitude=107.61)
    second = client.lookup(latitude=-6.812, longitude=107.611)
    assert calls == 1
    assert first.source == "open_meteo"
    assert first.elevation_m == 1250
    assert first.recent_14d_rainfall_mm == 168.0
    assert first.inferred_season == "wet"
    assert second.source == "open_meteo_cache"


def test_open_meteo_client_handles_network_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_urlopen(_req: Any, timeout: float = 4.0) -> Any:
        del timeout
        raise urllib.error.URLError("timeout")

    monkeypatch.setattr("urllib.request.urlopen", failing_urlopen)
    client = OpenMeteoClient()
    with pytest.raises(EnvironmentLookupError):
        client.lookup(latitude=-6.81, longitude=107.61)


def test_evaluate_suitability_auto_lookup_and_fail_closed() -> None:
    snap = EnvironmentSnapshot(
        elevation_m=1252,
        recent_14d_rainfall_mm=62.5,
        inferred_season="transition",
        source="open_meteo",
    )
    stub = _StubLookup(snap)

    # Coordinate-only request triggers lookup automatically.
    res = evaluate_suitability(
        SuitabilityRequest(latitude=-6.81, longitude=107.61),
        request_id="req-auto",
        env_lookup=stub,
    )
    assert res.decision is Decision.ACCEPTED
    assert res.agro_zone == "highland"
    assert res.environment is not None
    assert res.environment.elevation_m == 1252
    assert res.environment.elevation_source == "open_meteo"
    assert res.environment.season == "transition"
    assert res.environment.recent_14d_rainfall_mm == 62.5
    assert stub.calls == 1

    # Out-of-coverage short-circuits BEFORE any lookup call.
    paris = evaluate_suitability(
        SuitabilityRequest(latitude=48.8566, longitude=2.3522, auto_lookup=True),
        request_id="req-paris",
        env_lookup=stub,
    )
    assert paris.decision is Decision.ABSTAINED
    assert paris.abstention_reasons == ["out_of_coverage_region"]
    assert stub.calls == 1

    # Upstream failure WITHOUT manual values abstains fail-closed.
    failing = _StubLookup(EnvironmentLookupError("upstream down"))
    abstained = evaluate_suitability(
        SuitabilityRequest(latitude=-6.81, longitude=107.61),
        request_id="req-fail",
        env_lookup=failing,
    )
    assert abstained.decision is Decision.ABSTAINED
    assert abstained.abstention_reasons == ["environment_lookup_unavailable"]

    # Upstream failure WITH manual fallback values still succeeds cleanly.
    fallback = evaluate_suitability(
        SuitabilityRequest(
            latitude=-6.81,
            longitude=107.61,
            elevation_m=1300,
            season="transition",
            auto_lookup=True,
        ),
        request_id="req-fallback",
        env_lookup=failing,
    )
    assert fallback.decision is Decision.ACCEPTED
    assert fallback.environment is not None
    assert fallback.environment.lookup_fallback_used is True
    assert fallback.environment.elevation_source == "manual"
    assert fallback.environment.season_source == "manual"


def test_evaluate_suitability_abstains_on_extreme_looked_up_elevation() -> None:
    peak = _StubLookup(
        EnvironmentSnapshot(
            elevation_m=3100,
            recent_14d_rainfall_mm=120.0,
            inferred_season="wet",
            source="open_meteo",
        )
    )
    res = evaluate_suitability(
        SuitabilityRequest(latitude=-4.08, longitude=137.18),
        request_id="req-peak",
        env_lookup=peak,
    )
    assert res.decision is Decision.ABSTAINED
    assert res.abstention_reasons == ["extreme_elevation"]


def test_api_suitability_uses_injected_env_lookup() -> None:
    stub = _StubLookup(
        EnvironmentSnapshot(
            elevation_m=1252,
            recent_14d_rainfall_mm=45.0,
            inferred_season="transition",
            source="open_meteo",
        )
    )
    app = create_app(predictor=FakePredictor(), env_lookup=stub)
    client = TestClient(app)
    resp = client.post(
        "/v1/suitability",
        json={"latitude": -6.81, "longitude": 107.61, "auto_lookup": True},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["decision"] == "accepted"
    assert body["agro_zone"] == "highland"
    assert body["environment"]["elevation_source"] == "open_meteo"
    assert body["environment"]["recent_14d_rainfall_mm"] == 45.0
