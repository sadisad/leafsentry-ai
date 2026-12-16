"""Versioned public and internal domain schemas."""

from __future__ import annotations

from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Decision(StrEnum):
    ACCEPTED = "accepted"
    ABSTAINED = "abstained"


class PredictionScore(StrictModel):
    label: str
    probability: float = Field(ge=0.0, le=1.0)


class QualityMetrics(StrictModel):
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    format: str
    mean_brightness: float = Field(ge=0.0, le=255.0)
    contrast: float = Field(ge=0.0)
    sharpness: float = Field(ge=0.0)


class QualityReport(StrictModel):
    passed: bool
    findings: list[str]
    metrics: QualityMetrics


class ModelIdentity(StrictModel):
    id: str
    revision: str = Field(min_length=40, max_length=40, pattern=r"^[0-9a-f]{40}$")


class PolicySnapshot(StrictModel):
    min_confidence: float = Field(default=0.75, gt=0.0, lt=1.0)
    min_margin: float = Field(default=0.20, gt=0.0, lt=1.0)
    temperature: float = Field(default=1.0, gt=0.0)


TriageCropId = Literal["bean", "paddy"]


class PredictionResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    request_id: str
    crop: TriageCropId = "bean"
    decision: Decision
    prediction: str | None
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    margin: float | None = Field(default=None, ge=0.0, le=1.0)
    normalized_entropy: float | None = Field(default=None, ge=0.0, le=1.0)
    scores: list[PredictionScore]
    quality: QualityReport
    abstention_reasons: list[str] = Field(default_factory=list)
    model: ModelIdentity
    policy: PolicySnapshot = Field(default_factory=PolicySnapshot)
    latency_ms: float = Field(ge=0.0)
    disclaimer: str = "Educational decision-support demo; this is not a field-validated diagnosis."

    @model_validator(mode="after")
    def decision_fields_are_consistent(self) -> PredictionResponse:
        if self.decision is Decision.ACCEPTED:
            if self.prediction is None or self.confidence is None:
                raise ValueError("accepted decisions require a prediction and confidence")
            if self.abstention_reasons:
                raise ValueError("accepted decisions cannot have abstention reasons")
        elif self.prediction is not None:
            raise ValueError("abstained decisions cannot expose a prediction")
        elif not self.abstention_reasons:
            raise ValueError("abstained decisions require at least one reason")
        return self


class ErrorDetail(StrictModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(StrictModel):
    error: ErrorDetail


class HealthResponse(StrictModel):
    status: Literal["ok", "ready", "not_ready"]
    model: ModelIdentity


class StatsResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    model: ModelIdentity
    predictions_total: int = Field(ge=0)
    predictions_by_outcome: dict[str, int]
    uptime_seconds: int = Field(ge=0)


class SuitabilityRequest(StrictModel):
    latitude: float = Field(ge=-90.0, le=90.0)
    longitude: float = Field(ge=-180.0, le=180.0)
    elevation_m: int | None = Field(default=None, ge=0, le=5_000)
    season: Literal["wet", "dry", "transition"] | None = None
    auto_lookup: bool = False
    soil_drainage: Literal["poor", "moderate", "well_drained"] = "moderate"
    water_access: Literal["rainfed", "irrigated"] = "rainfed"


class EnvironmentResolution(StrictModel):
    elevation_m: int | None = Field(default=None, ge=0, le=5_000)
    elevation_source: Literal["manual", "open_meteo", "open_meteo_cache"] | None = None
    season: Literal["wet", "dry", "transition"] | None = None
    season_source: Literal["manual", "open_meteo", "open_meteo_cache"] | None = None
    recent_14d_rainfall_mm: float | None = Field(default=None, ge=0.0)
    lookup_fallback_used: bool = False


class CropSuitabilityItem(StrictModel):
    crop_id: str
    local_name: str
    english_name: str
    suitability_tier: Literal["high", "moderate", "low"]
    score: float = Field(ge=0.0, le=1.0)
    leafsentry_triage_supported: bool
    planting_notes: str
    risk_factors: list[str] = Field(default_factory=list)


class SuitabilityResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    request_id: str
    decision: Decision
    agro_zone: Literal["lowland", "midland", "highland"] | None
    environment: EnvironmentResolution | None = None
    recommendations: list[CropSuitabilityItem]
    abstention_reasons: list[str] = Field(default_factory=list)
    disclaimer: str = (
        "Rule-based agro-climatic screening for Indonesian family farms; "
        "not a substitute for local soil testing or agricultural extension advice."
    )

    @model_validator(mode="after")
    def suitability_fields_are_consistent(self) -> SuitabilityResponse:
        if self.decision is Decision.ACCEPTED:
            if self.agro_zone is None or not self.recommendations:
                raise ValueError("accepted suitability requires agro_zone and recommendations")
            if self.abstention_reasons:
                raise ValueError("accepted suitability cannot have abstention reasons")
        elif self.recommendations or self.agro_zone is not None:
            raise ValueError("abstained suitability cannot expose agro_zone or recommendations")
        elif not self.abstention_reasons:
            raise ValueError("abstained suitability requires at least one reason")
        return self


class CropProfileSummary(StrictModel):
    crop_id: str
    local_name: str
    english_name: str
    optimal_elevation_min_m: int = Field(ge=0)
    optimal_elevation_max_m: int = Field(ge=0)
    preferred_seasons: list[Literal["wet", "dry", "transition"]]
    preferred_drainage: list[Literal["poor", "moderate", "well_drained"]]
    leafsentry_triage_supported: bool


class CropCatalogResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    region: Literal["Indonesia"] = "Indonesia"
    crops: list[CropProfileSummary]


class TriageCropStatus(StrictModel):
    crop: TriageCropId
    local_name: str
    english_name: str
    status: Literal["ready", "not_ready", "unconfigured"]
    model: ModelIdentity | None = None
    labels: list[str]
    scope_note: str


class TriageCropCatalogResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    crops: list[TriageCropStatus]


PlotSignal = Literal[
    "healthy_consensus",
    "symptomatic_detected",
    "mixed_or_inconclusive",
    "insufficient_evidence",
]


class BatchPredictionItem(StrictModel):
    index: int = Field(ge=0)
    filename: str
    result: PredictionResponse


class BatchPlotSummary(StrictModel):
    total_images: int = Field(ge=1)
    accepted_count: int = Field(ge=0)
    abstained_count: int = Field(ge=0)
    healthy_count: int = Field(ge=0)
    symptomatic_count: int = Field(ge=0)
    abstention_rate: float = Field(ge=0.0, le=1.0)
    label_counts: dict[str, int] = Field(default_factory=dict)
    dominant_label: str | None = None
    plot_signal: PlotSignal


class BatchPredictionResponse(StrictModel):
    schema_version: Literal["1.0"] = "1.0"
    request_id: str
    crop: TriageCropId = "bean"
    summary: BatchPlotSummary
    items: list[BatchPredictionItem]
    total_latency_ms: float = Field(ge=0.0)
    disclaimer: str = "Educational decision-support demo; this is not a field-validated diagnosis."
