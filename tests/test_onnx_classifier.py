"""Tests for fail-closed ONNX Runtime classifier backend, SHA-256 verification, and parity gate."""

from __future__ import annotations

import hashlib
import io
import json
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from leafsentry.api import create_app
from leafsentry.backends.onnx_classifier import (
    OnnxArtifactManifest,
    OnnxImageClassifier,
    preprocess_rgb_nchw,
    verify_logits_parity,
    verify_onnx_sha256,
)
from leafsentry.config import Settings
from leafsentry.errors import ModelOutputError, ModelUnavailableError
from leafsentry.prediction import RawPrediction

_PADDY_LABELS = (
    "bacterial_leaf_blight",
    "blast",
    "brown_spot",
    "downy_mildew",
    "normal",
    "tungro",
)


@dataclass(frozen=True)
class _FakeInput:
    name: str = "pixel_values"


class _FakeOnnxSession:
    def __init__(self, logits: np.ndarray[Any, Any]) -> None:
        self._logits = logits
        self.last_shape: tuple[int, ...] | None = None

    def get_inputs(self) -> Sequence[_FakeInput]:
        return (_FakeInput(),)

    def run(
        self,
        output_names: Sequence[str] | None,
        input_feed: dict[str, np.ndarray[Any, Any]],
    ) -> Sequence[object]:
        del output_names
        tensor = input_feed["pixel_values"]
        self.last_shape = tuple(tensor.shape)
        return (self._logits,)


class _StubBeanPredictor:
    @property
    def is_ready(self) -> bool:
        return True

    def predict(self, image: Image.Image) -> RawPrediction:
        del image
        return RawPrediction(
            labels=("angular_leaf_spot", "bean_rust", "healthy"),
            logits=np.array([-1.0, 0.0, 4.5], dtype=np.float64),
        )


def _sample_leaf_image() -> Image.Image:
    image = Image.new("RGB", (320, 320), (24, 96, 36))
    draw = ImageDraw.Draw(image)
    for x in range(16, 304, 24):
        draw.line((x, 20, x + 12, 300), fill=(195, 225, 110), width=4)
    for y in range(20, 300, 32):
        draw.rectangle((40, y, 280, y + 10), fill=(15, 55, 20))
    return image


def _sample_leaf_bytes() -> bytes:
    buf = io.BytesIO()
    _sample_leaf_image().save(buf, format="PNG")
    return buf.getvalue()


def _write_artifact_bundle(tmp_path: Path, payload: bytes = b"fake-onnx-weights-v1") -> Path:
    onnx_file = tmp_path / "paddy_vit.onnx"
    onnx_file.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "model_id": "leafsentry/paddy-doctor-onnx",
                "revision": "c" * 40,
                "labels": list(_PADDY_LABELS),
                "onnx_filename": "paddy_vit.onnx",
                "sha256": digest,
                "input_size": 224,
                "scope_note": "Test calibrated ONNX paddy bundle.",
            }
        ),
        encoding="utf-8",
    )
    return manifest_path


def test_manifest_rejects_path_traversal_and_bad_sha() -> None:
    with pytest.raises(ValueError, match="traversal"):
        OnnxArtifactManifest(
            model_id="leafsentry/paddy",
            revision="a" * 40,
            labels=("a", "b"),
            onnx_filename="../escape.onnx",
            sha256="0" * 64,
        )
    with pytest.raises(ValueError, match="sha256"):
        OnnxArtifactManifest(
            model_id="leafsentry/paddy",
            revision="a" * 40,
            labels=("a", "b"),
            onnx_filename="model.onnx",
            sha256="not-a-hex-digest",
        )


def test_sha256_verification_fails_closed_on_tampered_artifact(tmp_path: Path) -> None:
    manifest_path = _write_artifact_bundle(tmp_path, b"original-weights")
    manifest = OnnxArtifactManifest.from_file(manifest_path)
    # Tamper with 1 byte on disk
    (tmp_path / "paddy_vit.onnx").write_bytes(b"tampered-weights")
    with pytest.raises(ModelUnavailableError, match="SHA-256 verification failed"):
        verify_onnx_sha256(tmp_path / "paddy_vit.onnx", manifest.sha256)

    classifier = OnnxImageClassifier(
        manifest=manifest,
        artifact_dir=tmp_path,
        session_factory=lambda _: _FakeOnnxSession(np.zeros((1, 6), dtype=np.float32)),
    )
    with pytest.raises(ModelUnavailableError, match="SHA-256 verification failed"):
        classifier.warmup()
    assert not classifier.is_ready


def test_preprocess_rgb_nchw_shape_and_normalization() -> None:
    img = Image.new("RGBA", (128, 128), (255, 0, 128, 255))
    tensor = preprocess_rgb_nchw(
        img,
        input_size=224,
        mean=(0.5, 0.5, 0.5),
        std=(0.5, 0.5, 0.5),
    )
    assert tensor.shape == (1, 3, 224, 224)
    assert tensor.dtype == np.float32
    assert np.isclose(tensor[0, 0, 0, 0], 1.0, atol=1e-4)
    assert np.isclose(tensor[0, 1, 0, 0], -1.0, atol=1e-4)


def test_verify_logits_parity_enforces_atol_and_argmax() -> None:
    ref = np.array([-0.5, 4.2, 0.3, -1.1, 0.1, 0.0], dtype=np.float64)
    close = ref + np.array([1e-5, -2e-5, 0.0, 1e-5, 0.0, 0.0], dtype=np.float64)
    diff = verify_logits_parity(ref, close, atol=1e-4)
    assert diff <= 1e-4

    drifted = ref + np.array([0.0, -0.01, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    with pytest.raises(ValueError, match="max_abs_diff"):
        verify_logits_parity(ref, drifted, atol=1e-4)

    flipped_ref = np.array([1.0, 1.00001], dtype=np.float64)
    flipped_cand = np.array([1.00001, 1.0], dtype=np.float64)
    with pytest.raises(ValueError, match="argmax"):
        verify_logits_parity(flipped_ref, flipped_cand, atol=1e-3)


def test_onnx_classifier_rejects_mismatched_label_count(tmp_path: Path) -> None:
    manifest_path = _write_artifact_bundle(tmp_path)
    manifest = OnnxArtifactManifest.from_file(manifest_path)
    classifier = OnnxImageClassifier(
        manifest=manifest,
        artifact_dir=tmp_path,
        session_factory=lambda _: _FakeOnnxSession(np.array([[1.0, 2.0]], dtype=np.float32)),
    )
    with pytest.raises(ModelOutputError, match="does not match manifest labels"):
        classifier.predict(_sample_leaf_image())


def test_settings_and_api_wire_onnx_paddy_manifest_end_to_end(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    manifest_path = _write_artifact_bundle(tmp_path)
    monkeypatch.setenv("LEAFSENTRY_PADDY_MANIFEST_PATH", str(manifest_path))
    settings = Settings.from_env()
    assert settings.paddy_manifest_path == str(manifest_path)

    fake_session = _FakeOnnxSession(np.array([[-0.5, 5.1, 0.2, -0.3, -0.8, 0.0]], dtype=np.float32))
    app = create_app(
        settings=Settings(preload_model=True, paddy_manifest_path=str(manifest_path)),
        predictor=_StubBeanPredictor(),
        onnx_session_factory=lambda _: fake_session,
    )
    with TestClient(app) as client:
        crops_resp = client.get("/v1/predictions/crops")
        pred_resp = client.post(
            "/v1/predictions?crop=paddy",
            files={"file": ("paddy.png", _sample_leaf_bytes(), "image/png")},
        )

    assert crops_resp.status_code == 200
    by_crop = {item["crop"]: item for item in crops_resp.json()["crops"]}
    assert by_crop["paddy"]["status"] == "ready"
    assert by_crop["paddy"]["model"]["id"] == "leafsentry/paddy-doctor-onnx"

    assert pred_resp.status_code == 200
    body = pred_resp.json()
    assert body["crop"] == "paddy"
    assert body["decision"] == "accepted"
    assert body["prediction"] == "blast"
    assert fake_session.last_shape == (1, 3, 224, 224)
