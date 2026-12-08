"""HTTP-independent orchestration for image triage."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

from leafsentry.config import Settings
from leafsentry.errors import CropModelUnavailableError, UnsupportedCropError
from leafsentry.image_guard import inspect_image
from leafsentry.prediction import Predictor, SelectionPolicy, select_prediction
from leafsentry.schemas import (
    Decision,
    ModelIdentity,
    PolicySnapshot,
    PredictionResponse,
    TriageCropId,
    TriageCropStatus,
)

SUPPORTED_TRIAGE_CROPS: tuple[TriageCropId, ...] = ("bean", "paddy")

_DEFAULT_CROP_METADATA: dict[TriageCropId, tuple[str, str, tuple[str, ...], str]] = {
    "bean": (
        "Buncis",
        "Common bean",
        ("angular_leaf_spot", "bean_rust", "healthy"),
        (
            "Calibrated ViT visual triage on pinned upstream bean dataset; "
            "model-level evidence, not field diagnosis."
        ),
    ),
    "paddy": (
        "Padi sawah",
        "Rice (paddy)",
        (
            "bacterial_leaf_blight",
            "blast",
            "brown_spot",
            "downy_mildew",
            "normal",
            "tungro",
        ),
        (
            "Planned per ADR-0001 (Paddy Doctor taxonomy); fails closed until "
            "calibrated ONNX weights pass parity and OOD gates."
        ),
    ),
}


@dataclass(frozen=True)
class CropModelBinding:
    predictor: Predictor
    model_identity: ModelIdentity
    labels: tuple[str, ...]
    scope_note: str


class LeafSentryService:
    def __init__(
        self,
        *,
        settings: Settings,
        predictor: Predictor,
        extra_crops: Mapping[TriageCropId, CropModelBinding] | None = None,
    ) -> None:
        self.settings = settings
        self.predictor = predictor
        self.model_identity = ModelIdentity(
            id=settings.model_id,
            revision=settings.model_revision,
        )
        self.policy = SelectionPolicy(
            min_confidence=settings.min_confidence,
            min_margin=settings.min_margin,
            temperature=settings.temperature,
        )
        bean_meta = _DEFAULT_CROP_METADATA["bean"]
        self._crop_bindings: dict[TriageCropId, CropModelBinding] = {
            "bean": CropModelBinding(
                predictor=predictor,
                model_identity=self.model_identity,
                labels=bean_meta[2],
                scope_note=bean_meta[3],
            ),
        }
        if extra_crops:
            for crop_id, binding in extra_crops.items():
                self._crop_bindings[crop_id] = binding

    @property
    def is_ready(self) -> bool:
        return self.predictor.is_ready

    @property
    def configured_triage_crops(self) -> frozenset[TriageCropId]:
        return frozenset(self._crop_bindings)

    def warmup(self) -> None:
        for binding in self._crop_bindings.values():
            warmup_fn = getattr(binding.predictor, "warmup", None)
            if callable(warmup_fn):
                warmup_fn()

    def _resolve_crop(self, crop: str) -> tuple[TriageCropId, CropModelBinding]:
        normalized = crop.strip().lower()
        if normalized not in SUPPORTED_TRIAGE_CROPS:
            raise UnsupportedCropError(crop, supported=SUPPORTED_TRIAGE_CROPS)
        crop_id: TriageCropId = normalized
        binding = self._crop_bindings.get(crop_id)
        if binding is None:
            raise CropModelUnavailableError(crop_id)
        return crop_id, binding

    def list_triage_crops(self) -> list[TriageCropStatus]:
        statuses: list[TriageCropStatus] = []
        for crop_id in SUPPORTED_TRIAGE_CROPS:
            local_name, english_name, default_labels, default_note = _DEFAULT_CROP_METADATA[crop_id]
            binding = self._crop_bindings.get(crop_id)
            if binding is None:
                statuses.append(
                    TriageCropStatus(
                        crop=crop_id,
                        local_name=local_name,
                        english_name=english_name,
                        status="unconfigured",
                        model=None,
                        labels=list(default_labels),
                        scope_note=default_note,
                    )
                )
            else:
                state: Literal["ready", "not_ready"] = (
                    "ready" if binding.predictor.is_ready else "not_ready"
                )
                statuses.append(
                    TriageCropStatus(
                        crop=crop_id,
                        local_name=local_name,
                        english_name=english_name,
                        status=state,
                        model=binding.model_identity,
                        labels=list(binding.labels),
                        scope_note=binding.scope_note,
                    )
                )
        return statuses

    def predict(
        self,
        data: bytes,
        *,
        media_type: str,
        request_id: str,
        crop: str = "bean",
    ) -> PredictionResponse:
        started = time.perf_counter()
        crop_id, binding = self._resolve_crop(crop)
        inspected = inspect_image(data, media_type=media_type, settings=self.settings)
        policy = PolicySnapshot(
            min_confidence=self.policy.min_confidence,
            min_margin=self.policy.min_margin,
            temperature=self.policy.temperature,
        )

        if not inspected.report.passed:
            return PredictionResponse(
                request_id=request_id,
                crop=crop_id,
                decision=Decision.ABSTAINED,
                prediction=None,
                confidence=None,
                margin=None,
                normalized_entropy=None,
                scores=[],
                quality=inspected.report,
                abstention_reasons=["poor_image_quality"],
                model=binding.model_identity,
                policy=policy,
                latency_ms=(time.perf_counter() - started) * 1_000.0,
            )

        selection = select_prediction(
            binding.predictor.predict(inspected.image),
            policy=self.policy,
        )
        return PredictionResponse(
            request_id=request_id,
            crop=crop_id,
            decision=selection.decision,
            prediction=selection.prediction,
            confidence=selection.confidence,
            margin=selection.margin,
            normalized_entropy=selection.normalized_entropy,
            scores=list(selection.scores),
            quality=inspected.report,
            abstention_reasons=list(selection.abstention_reasons),
            model=binding.model_identity,
            policy=policy,
            latency_ms=(time.perf_counter() - started) * 1_000.0,
        )
