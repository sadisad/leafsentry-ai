"""Fail-closed ONNX Runtime image-classification backend with SHA-256 manifest verification."""

from __future__ import annotations

import hashlib
import hmac
import importlib
import json
import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np
from PIL import Image

from leafsentry.errors import ModelOutputError, ModelUnavailableError
from leafsentry.prediction import RawPrediction

_SHA256_HEX_LEN = 64
_HEX_CHARS = frozenset("0123456789abcdef")


class OnnxInputInfo(Protocol):
    name: str


class OnnxSession(Protocol):
    def get_inputs(self) -> Sequence[OnnxInputInfo]: ...

    def run(
        self,
        output_names: Sequence[str] | None,
        input_feed: dict[str, np.ndarray[Any, Any]],
    ) -> Sequence[object]: ...


SessionFactory = Callable[[Path], OnnxSession]


@dataclass(frozen=True, slots=True)
class OnnxArtifactManifest:
    """Verified metadata pinning an exported ONNX image classifier artifact."""

    model_id: str
    revision: str
    labels: tuple[str, ...]
    onnx_filename: str
    sha256: str
    input_size: int = 224
    mean: tuple[float, float, float] = (0.485, 0.456, 0.406)
    std: tuple[float, float, float] = (0.229, 0.224, 0.225)
    scope_note: str = "Calibrated ONNX visual triage; model-level evidence, not field diagnosis."

    def __post_init__(self) -> None:
        if not self.model_id.strip():
            raise ValueError("model_id must be non-empty")
        if not self.revision.strip():
            raise ValueError("revision must be non-empty")
        if len(self.labels) < 2 or len(set(self.labels)) != len(self.labels):
            raise ValueError("labels must contain at least two unique entries")
        if any(not label.strip() for label in self.labels):
            raise ValueError("labels must be non-empty strings")
        candidate = Path(self.onnx_filename)
        if (
            candidate.is_absolute()
            or candidate.name != self.onnx_filename
            or ".." in candidate.parts
        ):
            raise ValueError(
                "onnx_filename must be a plain relative filename without directory traversal"
            )
        digest = self.sha256.strip().lower()
        if len(digest) != _SHA256_HEX_LEN or any(ch not in _HEX_CHARS for ch in digest):
            raise ValueError("sha256 must be a 64-character lowercase hex digest")
        if self.input_size < 32 or self.input_size > 1024:
            raise ValueError("input_size must be between 32 and 1024")
        if len(self.mean) != 3 or any(not math.isfinite(v) for v in self.mean):
            raise ValueError("mean must contain 3 finite floats")
        if len(self.std) != 3 or any(not math.isfinite(v) or v <= 0.0 for v in self.std):
            raise ValueError("std must contain 3 positive finite floats")

    @classmethod
    def from_file(cls, manifest_path: Path) -> OnnxArtifactManifest:
        try:
            raw = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ModelUnavailableError(
                f"Failed to read ONNX manifest at '{manifest_path}'."
            ) from exc
        if not isinstance(raw, dict):
            raise ModelUnavailableError("ONNX manifest must be a JSON object.")
        try:
            mean_raw = raw.get("mean", [0.485, 0.456, 0.406])
            std_raw = raw.get("std", [0.229, 0.224, 0.225])
            return cls(
                model_id=str(raw["model_id"]),
                revision=str(raw["revision"]),
                labels=tuple(str(item) for item in raw["labels"]),
                onnx_filename=str(raw["onnx_filename"]),
                sha256=str(raw["sha256"]).strip().lower(),
                input_size=int(raw.get("input_size", 224)),
                mean=(float(mean_raw[0]), float(mean_raw[1]), float(mean_raw[2])),
                std=(float(std_raw[0]), float(std_raw[1]), float(std_raw[2])),
                scope_note=str(
                    raw.get(
                        "scope_note",
                        "Calibrated ONNX visual triage; model-level evidence, not field diagnosis.",
                    )
                ),
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise ModelUnavailableError(
                f"ONNX manifest at '{manifest_path}' is invalid: {exc}"
            ) from exc


def compute_file_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def verify_onnx_sha256(model_path: Path, expected_sha256: str) -> None:
    if not model_path.is_file():
        raise ModelUnavailableError(f"ONNX model artifact not found at '{model_path}'.")
    actual = compute_file_sha256(model_path)
    if not hmac.compare_digest(actual.lower(), expected_sha256.strip().lower()):
        raise ModelUnavailableError(
            f"SHA-256 verification failed for '{model_path.name}'; refusing to load weights."
        )


def preprocess_rgb_nchw(
    image: Image.Image,
    *,
    input_size: int,
    mean: tuple[float, float, float],
    std: tuple[float, float, float],
) -> np.ndarray[Any, np.dtype[np.float32]]:
    rgb = image.convert("RGB").resize((input_size, input_size), Image.Resampling.BILINEAR)
    arr = np.asarray(rgb, dtype=np.float32) / 255.0
    mean_arr = np.asarray(mean, dtype=np.float32).reshape(1, 1, 3)
    std_arr = np.asarray(std, dtype=np.float32).reshape(1, 1, 3)
    normalized = (arr - mean_arr) / std_arr
    chw = np.transpose(normalized, (2, 0, 1))
    return np.expand_dims(chw, axis=0).astype(np.float32, copy=False)


def verify_logits_parity(
    reference_logits: np.ndarray[Any, Any],
    candidate_logits: np.ndarray[Any, Any],
    *,
    atol: float = 1e-4,
) -> float:
    """Assert numeric & argmax parity between PyTorch reference and ONNX candidate logits."""
    ref = np.asarray(reference_logits, dtype=np.float64)
    cand = np.asarray(candidate_logits, dtype=np.float64)
    if ref.shape != cand.shape or ref.size == 0:
        raise ValueError(f"Logits shape mismatch: reference {ref.shape} vs candidate {cand.shape}")
    if not np.all(np.isfinite(ref)) or not np.all(np.isfinite(cand)):
        raise ValueError("Logits must be finite for parity verification")
    max_abs_diff = float(np.max(np.abs(ref - cand)))
    if max_abs_diff > atol:
        raise ValueError(
            f"ONNX parity gate failed: max_abs_diff={max_abs_diff:.6g} exceeds atol={atol:.6g}"
        )
    if int(np.argmax(ref)) != int(np.argmax(cand)):
        raise ValueError("ONNX parity gate failed: argmax class disagrees with reference logits")
    return max_abs_diff


def _default_session_factory(model_path: Path) -> OnnxSession:
    try:
        ort = importlib.import_module("onnxruntime")
    except Exception as exc:
        raise ModelUnavailableError(
            "onnxruntime is required to run ONNX crop classifiers but is not installed."
        ) from exc
    session: OnnxSession = ort.InferenceSession(
        str(model_path),
        providers=["CPUExecutionProvider"],
    )
    return session


class OnnxImageClassifier:
    """Lazy, SHA-256-verified ONNX Runtime image classifier returning raw logits."""

    def __init__(
        self,
        *,
        manifest: OnnxArtifactManifest,
        artifact_dir: Path,
        session_factory: SessionFactory | None = None,
    ) -> None:
        self.manifest = manifest
        self.artifact_dir = artifact_dir
        self.model_path = artifact_dir / manifest.onnx_filename
        self._session_factory = session_factory or _default_session_factory
        self._session: OnnxSession | None = None
        self._input_name: str | None = None

    @property
    def is_ready(self) -> bool:
        return self._session is not None and self._input_name is not None

    def warmup(self) -> None:
        self._load()

    def _load(self) -> None:
        if self.is_ready:
            return
        verify_onnx_sha256(self.model_path, self.manifest.sha256)
        try:
            session = self._session_factory(self.model_path)
            inputs = session.get_inputs()
            if not inputs:
                raise ModelUnavailableError("ONNX model exposes no inputs.")
            self._input_name = inputs[0].name
            self._session = session
        except ModelUnavailableError:
            raise
        except Exception as exc:
            raise ModelUnavailableError(
                f"Failed to initialize ONNX Runtime session for '{self.manifest.model_id}'."
            ) from exc

    def predict(self, image: Image.Image) -> RawPrediction:
        self._load()
        assert self._session is not None and self._input_name is not None
        tensor = preprocess_rgb_nchw(
            image,
            input_size=self.manifest.input_size,
            mean=self.manifest.mean,
            std=self.manifest.std,
        )
        try:
            outputs = self._session.run(None, {self._input_name: tensor})
        except Exception as exc:
            raise ModelOutputError("ONNX Runtime inference failed.") from exc
        if not outputs:
            raise ModelOutputError("ONNX Runtime returned no output tensors.")
        raw_logits = np.asarray(outputs[0], dtype=np.float64)
        if raw_logits.ndim == 2 and raw_logits.shape[0] == 1:
            logits = raw_logits[0]
        elif raw_logits.ndim == 1:
            logits = raw_logits
        else:
            raise ModelOutputError(f"Unexpected ONNX logits shape: {raw_logits.shape}.")
        if logits.shape[0] != len(self.manifest.labels):
            raise ModelOutputError(
                f"ONNX logits length ({logits.shape[0]}) does not match "
                f"manifest labels ({len(self.manifest.labels)})."
            )
        return RawPrediction(labels=self.manifest.labels, logits=logits)
