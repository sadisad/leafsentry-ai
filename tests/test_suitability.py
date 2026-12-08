from __future__ import annotations

import asyncio

import httpx
import pytest
from pydantic import ValidationError

from leafsentry.api import create_app
from leafsentry.schemas import Decision, SuitabilityRequest, SuitabilityResponse
from leafsentry.suitability import (
    INDONESIA_CROP_PROFILES,
    classify_agro_zone,
    evaluate_suitability,
    list_crop_profiles,
)
from tests.fakes import FakePredictor


def test_classify_agro_zone_boundaries() -> None:
    assert classify_agro_zone(0) == "lowland"
    assert classify_agro_zone(399) == "lowland"
    assert classify_agro_zone(400) == "midland"
    assert classify_agro_zone(999) == "midland"
    assert classify_agro_zone(1_000) == "highland"


def test_abstains_outside_indonesia_bounds() -> None:
    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=48.8566,
            longitude=2.3522,
            elevation_m=50,
            season="wet",
        ),
        request_id="req-paris",
    )

    assert response.decision is Decision.ABSTAINED
    assert response.agro_zone is None
    assert response.recommendations == []
    assert "out_of_coverage_region" in response.abstention_reasons


def test_abstains_on_extreme_elevation() -> None:
    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=-7.21,
            longitude=109.91,
            elevation_m=3_000,
            season="dry",
        ),
        request_id="req-peak",
    )

    assert response.decision is Decision.ABSTAINED
    assert response.abstention_reasons == ["extreme_elevation"]


def test_highland_lembang_ranks_cool_crops_high_and_paddy_low() -> None:
    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=-6.81,
            longitude=107.61,
            elevation_m=1_300,
            season="transition",
            soil_drainage="well_drained",
            water_access="irrigated",
        ),
        request_id="req-lembang",
    )

    assert response.decision is Decision.ACCEPTED
    assert response.agro_zone == "highland"
    by_id = {item.crop_id: item for item in response.recommendations}
    assert by_id["kentang"].suitability_tier == "high"
    assert by_id["kubis"].suitability_tier == "high"
    assert by_id["buncis"].suitability_tier == "high"
    assert by_id["buncis"].leafsentry_triage_supported is True
    assert by_id["padi_sawah"].suitability_tier == "low"
    assert by_id["kangkung"].suitability_tier == "low"
    assert sum(1 for item in response.recommendations if item.leafsentry_triage_supported) == 1


def test_lowland_wet_irrigated_favors_paddy_and_water_spinach() -> None:
    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=-6.30,
            longitude=107.30,
            elevation_m=25,
            season="wet",
            soil_drainage="poor",
            water_access="irrigated",
        ),
        request_id="req-karawang",
    )

    assert response.decision is Decision.ACCEPTED
    assert response.agro_zone == "lowland"
    top_ids = [item.crop_id for item in response.recommendations[:2]]
    assert set(top_ids) == {"padi_sawah", "kangkung"}
    by_id = {item.crop_id: item for item in response.recommendations}
    assert by_id["kentang"].suitability_tier == "low"


def test_dry_rainfed_flags_water_stress_on_irrigation_sensitive_crops() -> None:
    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=-7.80,
            longitude=110.36,
            elevation_m=120,
            season="dry",
            soil_drainage="well_drained",
            water_access="rainfed",
        ),
        request_id="req-dry-rainfed",
    )

    by_id = {item.crop_id: item for item in response.recommendations}
    assert "dry_season_water_stress" in by_id["cabai_rawit"].risk_factors
    assert "dry_season_water_stress" not in by_id["singkong"].risk_factors
    assert by_id["singkong"].score > by_id["cabai_rawit"].score


def test_catalog_matches_curated_profiles() -> None:
    catalog = list_crop_profiles()
    assert len(catalog) == len(INDONESIA_CROP_PROFILES) == 10
    assert [crop.crop_id for crop in catalog if crop.leafsentry_triage_supported] == ["buncis"]


def test_suitability_response_schema_invariants() -> None:
    with pytest.raises(ValidationError):
        SuitabilityResponse(
            request_id="bad-1",
            decision=Decision.ACCEPTED,
            agro_zone=None,
            recommendations=[],
            abstention_reasons=[],
        )
    with pytest.raises(ValidationError):
        SuitabilityResponse(
            request_id="bad-2",
            decision=Decision.ABSTAINED,
            agro_zone="lowland",
            recommendations=[],
            abstention_reasons=["out_of_coverage_region"],
        )


def test_suitability_http_endpoints() -> None:
    app = create_app(predictor=FakePredictor())

    async def run() -> tuple[httpx.Response, httpx.Response, httpx.Response, httpx.Response]:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            catalog = await client.get("/v1/suitability/crops")
            accepted = await client.post(
                "/v1/suitability",
                json={
                    "latitude": -6.91,
                    "longitude": 107.61,
                    "elevation_m": 750,
                    "season": "transition",
                    "soil_drainage": "well_drained",
                    "water_access": "irrigated",
                },
            )
            abstained = await client.post(
                "/v1/suitability",
                json={
                    "latitude": 35.68,
                    "longitude": 139.69,
                    "elevation_m": 40,
                    "season": "wet",
                },
            )
            invalid = await client.post(
                "/v1/suitability",
                json={"latitude": 200.0, "longitude": 107.0, "elevation_m": 100, "season": "wet"},
            )
            return catalog, accepted, abstained, invalid

    catalog, accepted, abstained, invalid = asyncio.run(run())
    assert catalog.status_code == 200
    assert catalog.json()["region"] == "Indonesia"
    assert len(catalog.json()["crops"]) == 10

    assert accepted.status_code == 200
    assert accepted.json()["decision"] == "accepted"
    assert accepted.json()["agro_zone"] == "midland"

    assert abstained.status_code == 200
    assert abstained.json()["decision"] == "abstained"
    assert abstained.json()["abstention_reasons"] == ["out_of_coverage_region"]

    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "invalid_request"
    assert "schema validation" in invalid.json()["error"]["message"]


def test_dynamic_triage_support_enables_padi_sawah_when_paddy_is_active() -> None:
    default_crops = {item.crop_id: item for item in list_crop_profiles()}
    assert default_crops["buncis"].leafsentry_triage_supported is True
    assert default_crops["padi_sawah"].leafsentry_triage_supported is False

    active_crops = {
        item.crop_id: item
        for item in list_crop_profiles(active_triage_crops=frozenset({"bean", "paddy"}))
    }
    assert active_crops["buncis"].leafsentry_triage_supported is True
    assert active_crops["padi_sawah"].leafsentry_triage_supported is True
    assert active_crops["cabai_rawit"].leafsentry_triage_supported is False

    response = evaluate_suitability(
        SuitabilityRequest(
            latitude=-6.91,
            longitude=107.61,
            elevation_m=50,
            season="wet",
            soil_drainage="poor",
            water_access="irrigated",
        ),
        request_id="req-paddy-active",
        active_triage_crops=frozenset({"bean", "paddy"}),
    )
    by_id = {item.crop_id: item for item in response.recommendations}
    assert by_id["padi_sawah"].leafsentry_triage_supported is True
    assert by_id["buncis"].leafsentry_triage_supported is True
    assert by_id["cabai_rawit"].leafsentry_triage_supported is False
