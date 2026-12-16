from __future__ import annotations

import hashlib
import importlib.util
import json
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from leafsentry.backends.onnx_classifier import OnnxArtifactManifest, OnnxImageClassifier
from leafsentry.field_calibration import (
    audit_field_dataset,
    extract_manifest_sha256_digests,
    run_field_shift_calibration,
    stratified_calibration_split,
)
from leafsentry.prediction import SelectionPolicy

PADDY_LABELS = (
    "bacterial_leaf_blight",
    "blast",
    "brown_spot",
    "downy_mildew",
    "normal",
    "tungro",
)
CALIBRATE_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "calibrate_field_shift.py"


def _write_textured_jpeg(path: Path, seed: int, *, with_gps: bool = False) -> None:
    rng = np.random.default_rng(seed)
    arr = rng.integers(40, 220, size=(240, 240, 3), dtype=np.uint8)
    img = Image.fromarray(arr, mode="RGB")
    exif = img.getexif()
    if with_gps:
        exif[34853] = {1: "S", 3: "E"}
    img.save(path, format="JPEG", quality=90, exif=exif.tobytes() if with_gps else b"")


def _build_protocol_tree(
    tmp_path: Path, *, per_class: int = 6, ood_count: int = 20
) -> tuple[Path, Path]:
    in_dir = tmp_path / "in_distribution"
    ood_dir = tmp_path / "ood_indonesia"
    ood_dir.mkdir(parents=True)
    seed = 100
    for lbl in PADDY_LABELS:
        cls_dir = in_dir / lbl
        cls_dir.mkdir(parents=True)
        for i in range(per_class):
            _write_textured_jpeg(cls_dir / f"{lbl}_{i:02d}.jpg", seed=seed)
            seed += 1
    for i in range(ood_count):
        _write_textured_jpeg(ood_dir / f"cabai_{i:02d}.jpg", seed=seed, with_gps=(i == 0))
        seed += 1
    return in_dir, ood_dir


def test_audit_field_dataset_enforces_protocol_leakage_and_gps_privacy(tmp_path: Path) -> None:
    in_dir, ood_dir = _build_protocol_tree(tmp_path)
    records = [(p.parent.name, p) for p in sorted(in_dir.rglob("*.jpg"))]
    ood_paths = sorted(ood_dir.glob("*.jpg"))

    audit = audit_field_dataset(
        crop="paddy",
        in_dist_records=records,
        ood_paths=ood_paths,
        expected_labels=PADDY_LABELS,
    )
    assert audit.protocol_compliant is True
    assert audit.violations == ()
    assert audit.in_dist_total == 36
    assert audit.ood_total == 20
    assert audit.gps_exif_files == ("ood/cabai_00.jpg",)

    # Leakage against a pinned training split manifest must fail closed
    leaked_hash = hashlib.sha256(records[0][1].read_bytes()).hexdigest()
    split_manifest = tmp_path / "split_manifest.json"
    split_manifest.write_text(
        json.dumps({"train": [{"file": "x.jpg", "sha256": leaked_hash}]}),
        encoding="utf-8",
    )
    train_hashes = extract_manifest_sha256_digests(split_manifest)
    leaked_audit = audit_field_dataset(
        crop="paddy",
        in_dist_records=records,
        ood_paths=ood_paths,
        expected_labels=PADDY_LABELS,
        train_split_hashes=train_hashes,
    )
    assert leaked_audit.protocol_compliant is False
    assert leaked_audit.train_leakage_hashes == (leaked_hash,)
    assert any(v.startswith("train_split_leakage:") for v in leaked_audit.violations)


def test_audit_field_dataset_rejects_undersampled_and_duplicate_images(tmp_path: Path) -> None:
    in_dir, ood_dir = _build_protocol_tree(tmp_path, per_class=2, ood_count=4)
    dup_src = next((in_dir / "blast").glob("*.jpg"))
    (in_dir / "normal" / "dup_from_blast.jpg").write_bytes(dup_src.read_bytes())
    records = [(p.parent.name, p) for p in sorted(in_dir.rglob("*.jpg"))]
    ood_paths = sorted(ood_dir.glob("*.jpg"))

    audit = audit_field_dataset(
        crop="paddy",
        in_dist_records=records,
        ood_paths=ood_paths,
        expected_labels=PADDY_LABELS,
    )
    assert audit.protocol_compliant is False
    assert any(v.startswith("in_dist_below_minimum:") for v in audit.violations)
    assert any(v.startswith("undersampled_classes:") for v in audit.violations)
    assert any(v.startswith("ood_below_minimum:") for v in audit.violations)
    assert any(v.startswith("duplicate_in_dist_images:") for v in audit.violations)


def test_stratified_split_is_deterministic_and_disjoint() -> None:
    targets = np.repeat(np.arange(6), 10)
    ids = [f"sha-{i:03d}" for i in range(60)]
    cal1, test1 = stratified_calibration_split(targets, ids, cal_fraction=0.4)
    cal2, test2 = stratified_calibration_split(targets, ids, cal_fraction=0.4)
    assert np.array_equal(cal1, cal2)
    assert np.array_equal(test1, test2)
    assert set(cal1.tolist()).isdisjoint(set(test1.tolist()))
    assert len(cal1) == 24
    assert len(test1) == 36


def test_run_field_shift_calibration_passes_clean_shift_and_fails_closed_on_collapsed_model() -> (
    None
):
    rng = np.random.default_rng(42)
    n_per_class = 10
    targets = np.repeat(np.arange(6), n_per_class)
    # Well-separated over-temperature logits (needs calibration + threshold sweep)
    logits = rng.normal(0.0, 0.25, size=(60, 6))
    for i, cls_idx in enumerate(targets):
        logits[i, cls_idx] += 3.2
    ood_logits = rng.normal(0.0, 0.35, size=(20, 6))

    report = run_field_shift_calibration(
        labels=PADDY_LABELS,
        in_dist_logits=logits,
        in_dist_targets=targets,
        in_dist_ids=[f"in-{i:03d}" for i in range(60)],
        ood_logits=ood_logits,
        ood_ids=[f"ood-{i:03d}" for i in range(20)],
        protocol_compliant=True,
    )
    assert report.all_gates_passed is True
    assert report.certified_indonesia_field_audited is True
    assert report.selected_policy is not None
    assert report.recalibrated_test_metrics is not None
    assert report.recalibrated_test_metrics.accepted_accuracy is not None
    assert report.recalibrated_test_metrics.accepted_accuracy >= 0.90
    assert report.recalibrated_test_ood_rejection is not None
    assert report.recalibrated_test_ood_rejection >= 0.90

    # Collapsed/random model must fail closed (never certified!)
    bad_logits = rng.normal(0.0, 0.2, size=(60, 6))
    bad_report = run_field_shift_calibration(
        labels=PADDY_LABELS,
        in_dist_logits=bad_logits,
        in_dist_targets=targets,
        in_dist_ids=[f"in-{i:03d}" for i in range(60)],
        ood_logits=ood_logits,
        ood_ids=[f"ood-{i:03d}" for i in range(20)],
        protocol_compliant=True,
    )
    assert bad_report.all_gates_passed is False
    assert bad_report.certified_indonesia_field_audited is False


def test_offline_calibration_script_end_to_end_with_injected_onnx_classifier(
    tmp_path: Path,
) -> None:
    spec = importlib.util.spec_from_file_location("calibrate_field_shift", CALIBRATE_SCRIPT)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    in_dir, ood_dir = _build_protocol_tree(tmp_path, per_class=6, ood_count=20)
    onnx_bytes = b"synthetic-onnx-artifact-for-test"
    onnx_path = tmp_path / "paddy_v2.onnx"
    onnx_path.write_bytes(onnx_bytes)
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(
        json.dumps(
            {
                "model_id": "leafsentry/paddy-test",
                "revision": "test-rev",
                "labels": list(PADDY_LABELS),
                "onnx_filename": "paddy_v2.onnx",
                "sha256": hashlib.sha256(onnx_bytes).hexdigest(),
            }
        ),
        encoding="utf-8",
    )
    manifest = OnnxArtifactManifest.from_file(manifest_path)

    class _FakeInput:
        name = "pixel_values"

    class _FakeSession:
        def __init__(self) -> None:
            self._call_idx = 0

        def get_inputs(self) -> Sequence[_FakeInput]:
            return [_FakeInput()]

        def run(
            self,
            output_names: Sequence[str] | None,
            input_feed: dict[str, np.ndarray[Any, Any]],
        ) -> Sequence[object]:
            del output_names, input_feed
            idx = self._call_idx
            self._call_idx += 1
            if idx < 36:
                cls_idx = idx // 6
                row = np.full((1, 6), -1.0, dtype=np.float32)
                row[0, cls_idx] = 3.5
                return [row]
            return [np.zeros((1, 6), dtype=np.float32)]

    classifier = OnnxImageClassifier(
        manifest=manifest,
        artifact_dir=tmp_path,
        session_factory=lambda _p: _FakeSession(),
    )
    report = mod.run_offline_field_calibration(
        crop="paddy",
        onnx_manifest_path=manifest_path,
        in_dist_dir=in_dir,
        ood_dir=ood_dir,
        baseline_policy=SelectionPolicy(min_confidence=0.75, min_margin=0.20),
        classifier=classifier,
    )
    assert report["manifest_audit"]["protocol_compliant"] is True
    assert report["quality_gate"]["quality_pass_rate"] == 1.0
    assert report["certified_indonesia_field_audited"] is True
    assert report["calibration_evaluation"]["all_gates_passed"] is True
