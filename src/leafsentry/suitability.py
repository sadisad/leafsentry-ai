"""Deterministic Indonesian family-farm crop suitability screening.

Evaluates smallholder crop suitability from location coordinates (Indonesia bounds),
elevation band, planting season, soil drainage, and water access. When inputs fall
outside the supported Indonesian agro-climatic envelope, the module abstains
explicitly rather than guessing.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from leafsentry.schemas import (
    CropProfileSummary,
    CropSuitabilityItem,
    Decision,
    SuitabilityRequest,
    SuitabilityResponse,
)

AgroZone = Literal["lowland", "midland", "highland"]
Season = Literal["wet", "dry", "transition"]
SoilDrainage = Literal["poor", "moderate", "well_drained"]
WaterAccess = Literal["rainfed", "irrigated"]

# Indonesia bounding box (inclusive): Sabang to Merauke, Miangas to Rote.
INDONESIA_LAT_MIN = -11.5
INDONESIA_LAT_MAX = 6.5
INDONESIA_LON_MIN = 94.5
INDONESIA_LON_MAX = 141.5
MAX_SUPPORTED_ELEVATION_M = 2_600


@dataclass(frozen=True, slots=True)
class CropProfile:
    crop_id: str
    local_name: str
    english_name: str
    optimal_elevation_min_m: int
    optimal_elevation_max_m: int
    tolerable_elevation_min_m: int
    tolerable_elevation_max_m: int
    preferred_seasons: tuple[Season, ...]
    preferred_drainage: tuple[SoilDrainage, ...]
    needs_irrigation_in_dry: bool
    leafsentry_triage_supported: bool
    planting_notes: str


INDONESIA_CROP_PROFILES: tuple[CropProfile, ...] = (
    CropProfile(
        crop_id="buncis",
        local_name="Buncis",
        english_name="Common Bean",
        optimal_elevation_min_m=600,
        optimal_elevation_max_m=1_500,
        tolerable_elevation_min_m=200,
        tolerable_elevation_max_m=1_900,
        preferred_seasons=("transition", "dry"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=True,
        planting_notes=(
            "Grows best in cool midland-to-highland plots with raised beds and trellising; "
            "monitor for angular leaf spot and bean rust during humid periods."
        ),
    ),
    CropProfile(
        crop_id="cabai_rawit",
        local_name="Cabai Rawit",
        english_name="Bird's Eye Chili",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=1_000,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=1_400,
        preferred_seasons=("dry", "transition"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "High household value across lowlands and midlands; use mulched raised beds to "
            "reduce root rot and anthracnose in heavy rainfall."
        ),
    ),
    CropProfile(
        crop_id="tomat",
        local_name="Tomat",
        english_name="Tomato",
        optimal_elevation_min_m=500,
        optimal_elevation_max_m=1_400,
        tolerable_elevation_min_m=100,
        tolerable_elevation_max_m=1_800,
        preferred_seasons=("dry", "transition"),
        preferred_drainage=("well_drained",),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Favors cooler midland/highland temperatures and well-drained loamy beds; "
            "avoid waterlogged plots to limit bacterial wilt."
        ),
    ),
    CropProfile(
        crop_id="padi_sawah",
        local_name="Padi Sawah",
        english_name="Lowland Paddy Rice",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=600,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=1_000,
        preferred_seasons=("wet", "transition"),
        preferred_drainage=("poor", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Well suited to lowland bunded paddies with standing water during the wet season "
            "or reliable technical irrigation in the dry season."
        ),
    ),
    CropProfile(
        crop_id="jagung",
        local_name="Jagung",
        english_name="Maize",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=1_000,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=1_500,
        preferred_seasons=("transition", "wet", "dry"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=False,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Versatile rotation crop after paddy rice; prefers good drainage and full sunlight "
            "during cob filling."
        ),
    ),
    CropProfile(
        crop_id="kangkung",
        local_name="Kangkung",
        english_name="Water Spinach",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=500,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=900,
        preferred_seasons=("wet", "transition"),
        preferred_drainage=("poor", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Fast 25-35 day harvest for home gardens (pekarangan) in warm lowlands; tolerates "
            "moist soils well."
        ),
    ),
    CropProfile(
        crop_id="bayam",
        local_name="Bayam",
        english_name="Amaranth Spinach",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=700,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=1_200,
        preferred_seasons=("dry", "transition"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Short-cycle leafy green suited to family garden beds; keep soil evenly moist "
            "without standing water."
        ),
    ),
    CropProfile(
        crop_id="kentang",
        local_name="Kentang",
        english_name="Potato",
        optimal_elevation_min_m=1_000,
        optimal_elevation_max_m=2_100,
        tolerable_elevation_min_m=800,
        tolerable_elevation_max_m=2_400,
        preferred_seasons=("dry", "transition"),
        preferred_drainage=("well_drained",),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Requires cool highland night temperatures for tuberization and loose, well-drained "
            "volcanic soil."
        ),
    ),
    CropProfile(
        crop_id="kubis",
        local_name="Kubis",
        english_name="Cabbage",
        optimal_elevation_min_m=900,
        optimal_elevation_max_m=2_000,
        tolerable_elevation_min_m=700,
        tolerable_elevation_max_m=2_300,
        preferred_seasons=("dry", "transition"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=True,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Performs reliably in highland vegetable belts; rotate with legumes such as buncis "
            "to reduce clubroot pressure."
        ),
    ),
    CropProfile(
        crop_id="singkong",
        local_name="Singkong",
        english_name="Cassava",
        optimal_elevation_min_m=0,
        optimal_elevation_max_m=800,
        tolerable_elevation_min_m=0,
        tolerable_elevation_max_m=1_300,
        preferred_seasons=("transition", "dry", "wet"),
        preferred_drainage=("well_drained", "moderate"),
        needs_irrigation_in_dry=False,
        leafsentry_triage_supported=False,
        planting_notes=(
            "Drought-tolerant staple for rainfed upland plots; requires drainage to avoid "
            "tuber rot."
        ),
    ),
)


def classify_agro_zone(elevation_m: int) -> AgroZone:
    """Classify elevation into standard Indonesian smallholder agro-elevation bands."""
    if elevation_m < 400:
        return "lowland"
    if elevation_m < 1_000:
        return "midland"
    return "highland"


def list_crop_profiles() -> list[CropProfileSummary]:
    """Return the transparent catalog of supported Indonesian smallholder crop rules."""
    return [
        CropProfileSummary(
            crop_id=profile.crop_id,
            local_name=profile.local_name,
            english_name=profile.english_name,
            optimal_elevation_min_m=profile.optimal_elevation_min_m,
            optimal_elevation_max_m=profile.optimal_elevation_max_m,
            preferred_seasons=list(profile.preferred_seasons),
            preferred_drainage=list(profile.preferred_drainage),
            leafsentry_triage_supported=profile.leafsentry_triage_supported,
        )
        for profile in INDONESIA_CROP_PROFILES
    ]


def _score_profile(profile: CropProfile, request: SuitabilityRequest) -> CropSuitabilityItem:
    risks: list[str] = []

    if profile.optimal_elevation_min_m <= request.elevation_m <= profile.optimal_elevation_max_m:
        elevation_score = 0.45
    elif (
        profile.tolerable_elevation_min_m
        <= request.elevation_m
        <= profile.tolerable_elevation_max_m
    ):
        elevation_score = 0.25
        risks.append("marginal_elevation")
    else:
        elevation_score = 0.0
        risks.append("outside_elevation_band")

    if request.season in profile.preferred_seasons:
        season_score = 0.25
    else:
        season_score = 0.10
        risks.append(f"off_season_{request.season}")

    if request.soil_drainage in profile.preferred_drainage:
        drainage_score = 0.20
    else:
        drainage_score = 0.05
        risks.append(f"suboptimal_drainage_{request.soil_drainage}")

    if request.season == "dry" and profile.needs_irrigation_in_dry:
        if request.water_access == "irrigated":
            water_score = 0.10
        else:
            water_score = 0.0
            risks.append("dry_season_water_stress")
    else:
        water_score = 0.10

    raw_score = elevation_score + season_score + drainage_score + water_score
    if elevation_score == 0.0:
        raw_score = min(raw_score, 0.35)
    score = round(min(max(raw_score, 0.0), 1.0), 3)

    if score >= 0.75:
        tier: Literal["high", "moderate", "low"] = "high"
    elif score >= 0.50:
        tier = "moderate"
    else:
        tier = "low"

    return CropSuitabilityItem(
        crop_id=profile.crop_id,
        local_name=profile.local_name,
        english_name=profile.english_name,
        suitability_tier=tier,
        score=score,
        leafsentry_triage_supported=profile.leafsentry_triage_supported,
        planting_notes=profile.planting_notes,
        risk_factors=risks,
    )


def evaluate_suitability(request: SuitabilityRequest, *, request_id: str) -> SuitabilityResponse:
    """Evaluate Indonesian crop suitability or abstain cleanly when out of coverage."""
    abstention_reasons: list[str] = []

    if not (
        INDONESIA_LAT_MIN <= request.latitude <= INDONESIA_LAT_MAX
        and INDONESIA_LON_MIN <= request.longitude <= INDONESIA_LON_MAX
    ):
        abstention_reasons.append("out_of_coverage_region")

    if request.elevation_m > MAX_SUPPORTED_ELEVATION_M:
        abstention_reasons.append("extreme_elevation")

    if abstention_reasons:
        return SuitabilityResponse(
            request_id=request_id,
            decision=Decision.ABSTAINED,
            agro_zone=None,
            recommendations=[],
            abstention_reasons=abstention_reasons,
        )

    zone = classify_agro_zone(request.elevation_m)
    ranked = sorted(
        (_score_profile(profile, request) for profile in INDONESIA_CROP_PROFILES),
        key=lambda item: (-item.score, item.crop_id),
    )
    return SuitabilityResponse(
        request_id=request_id,
        decision=Decision.ACCEPTED,
        agro_zone=zone,
        recommendations=ranked,
        abstention_reasons=[],
    )
