"""Tests for ADR-0001 multi-crop visual triage contract and fail-closed registry."""

from __future__ import annotations

import io
from collections.abc import Mapping

import numpy as np
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from leafsentry.api import create_app
from leafsentry.config import Settings
from leafsentry.prediction import RawPrediction
from leafsentry.schemas import ModelIdentity
from leafsentry.service import CropModelBinding

_PADDY_REVISION = "b" * 40


class _StubPredictor:
    def __init__(self, logits_by_label: Mapping[str, float], *, ready: bool = True) -> None:
        self._labels = tuple(logits_by_label.keys())
        self._logits = np.array(list(logits_by_label.values()), dtype=np.float64)
        self._ready = ready
        self.calls = 0

    @property
    def is_ready(self) -> bool:
        return self._ready

    def predict(self, image: Image.Image) -> RawPrediction:
        del image
        self.calls += 1
        return RawPrediction(labels=self._labels, logits=self._logits.copy())


def _sample_leaf_bytes() -> bytes:
    image = Image.new("RGB", (320, 320), (24, 96, 36))
    draw = ImageDraw.Draw(image)
    for x in range(16, 304, 24):
        draw.line((x, 20, x + 12, 300), fill=(195, 225, 110), width=4)
    for y in range(20, 300, 32):
        draw.rectangle((40, y, 280, y + 10), fill=(15, 55, 20))
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()


def test_default_prediction_reports_bean_crop() -> None:
    bean = _StubPredictor({"healthy": 5.0, "bean_rust": 0.1, "angular_leaf_spot": -0.5})
    app = create_app(settings=Settings(preload_model=False), predictor=bean)
    with TestClient(app) as client:
        resp = client.post(
            "/v1/predictions",
            files={"file": ("leaf.png", _sample_leaf_bytes(), "image/png")},
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["crop"] == "bean"
    assert body["decision"] == "accepted"
    assert body["prediction"] == "healthy"
    assert bean.calls == 1


def test_unknown_crop_returns_422_without_invoking_bean_model() -> None:
    bean = _StubPredictor({"healthy": 0.95, "bean_rust": 0.03, "angular_leaf_spot": 0.02})
    app = create_app(settings=Settings(preload_model=False), predictor=bean)
    with TestClient(app) as client:
        resp = client.post(
            "/v1/predictions?crop=durian",
            files={"file": ("leaf.png", _sample_leaf_bytes(), "image/png")},
        )
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "unsupported_crop"
    assert bean.calls == 0


def test_unconfigured_paddy_fails_closed_with_503_without_calling_bean() -> None:
    bean = _StubPredictor({"healthy": 0.95, "bean_rust": 0.03, "angular_leaf_spot": 0.02})
    app = create_app(settings=Settings(preload_model=False), predictor=bean)
    with TestClient(app) as client:
        resp = client.post(
            "/v1/predictions?crop=paddy",
            files={"file": ("leaf.png", _sample_leaf_bytes(), "image/png")},
        )
    assert resp.status_code == 503
    assert resp.json()["error"]["code"] == "crop_model_unavailable"
    assert bean.calls == 0


def test_configured_paddy_routes_through_quality_and_abstention_pipeline() -> None:
    bean = _StubPredictor({"healthy": 5.0, "bean_rust": 0.1, "angular_leaf_spot": -0.5})
    paddy = _StubPredictor(
        {
            "blast": 5.2,
            "brown_spot": 0.2,
            "normal": -0.4,
        }
    )
    paddy_binding = CropModelBinding(
        predictor=paddy,
        model_identity=ModelIdentity(id="leafsentry/paddy-onnx-stub", revision=_PADDY_REVISION),
        labels=("bacterial_leaf_blight", "blast", "brown_spot", "downy_mildew", "normal", "tungro"),
        scope_note="Test paddy binding.",
    )
    app = create_app(
        settings=Settings(preload_model=False),
        predictor=bean,
        extra_crops={"paddy": paddy_binding},
    )
    with TestClient(app) as client:
        resp = client.post(
            "/v1/predictions?crop=paddy",
            files={"file": ("paddy.png", _sample_leaf_bytes(), "image/png")},
        )
        crops_resp = client.get("/v1/predictions/crops")

    assert resp.status_code == 200
    body = resp.json()
    assert body["crop"] == "paddy"
    assert body["decision"] == "accepted"
    assert body["prediction"] == "blast"
    assert body["model"]["id"] == "leafsentry/paddy-onnx-stub"
    assert paddy.calls == 1
    assert bean.calls == 0

    assert crops_resp.status_code == 200
    by_crop = {item["crop"]: item for item in crops_resp.json()["crops"]}
    assert by_crop["bean"]["status"] == "ready"
    assert by_crop["paddy"]["status"] == "ready"
    assert by_crop["paddy"]["model"]["revision"] == _PADDY_REVISION


def test_triage_crops_catalog_reports_paddy_unconfigured_by_default() -> None:
    bean = _StubPredictor({"healthy": 0.95, "bean_rust": 0.03, "angular_leaf_spot": 0.02})
    app = create_app(settings=Settings(preload_model=False), predictor=bean)
    with TestClient(app) as client:
        resp = client.get("/v1/predictions/crops")
    assert resp.status_code == 200
    payload = resp.json()
    by_crop = {item["crop"]: item for item in payload["crops"]}
    assert by_crop["bean"]["status"] == "ready"
    assert by_crop["paddy"]["status"] == "unconfigured"
    assert by_crop["paddy"]["model"] is None
    assert "blast" in by_crop["paddy"]["labels"]
