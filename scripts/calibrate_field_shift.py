#!/usr/bin/env python3
"""Offline Indonesian field-photo manifest audit and domain-shift calibration runner.

Runs a pinned local ONNX classifier + ImageGuard over an Indonesian field photo directory,
enforces docs/evaluation/INDONESIA_FIELD_PROTOCOL.md (sample minimums, SHA-256 zero-leakage
checks, farmer GPS EXIF detection), fits temperature and operating thresholds strictly on
a deterministic stratified calibration subset, and reports fail-closed PASS/FAIL gates on
the untouched held-out test split.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from leafsentry.backends.onnx_classifier import (
    OnnxArtifactManifest,
    OnnxImageClassifier,
    compute_file_sha256,
)
from leafsentry.config import Settings
from leafsentry.errors import ImageInputError
from leafsentry.field_calibration import (
    audit_field_dataset,
    extract_manifest_sha256_digests,
    run_field_shift_calibration,
)
from leafsentry.image_guard import inspect_image
from leafsentry.prediction import SelectionPolicy

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
_EXT_TO_MEDIA_TYPE = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
}


def _discover_in_dist(root_dir: Path) -> list[tuple[str, Path]]:
    if not root_dir.is_dir():
        raise FileNotFoundError(f"In-distribution directory not found: {root_dir}")
    records: list[tuple[str, Path]] = []
    for label_dir in sorted(p for p in root_dir.iterdir() if p.is_dir()):
        for img_path in sorted(label_dir.rglob("*")):
            if img_path.is_file() and img_path.suffix.lower() in IMAGE_EXTENSIONS:
                records.append((label_dir.name, img_path))
    if not records:
        raise ValueError(f"No labeled images found under '{root_dir}'.")
    return records


def _discover_ood(ood_dir: Path) -> list[Path]:
    if not ood_dir.is_dir():
        raise FileNotFoundError(f"OOD directory not found: {ood_dir}")
    paths = sorted(
        p for p in ood_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )
    if not paths:
        raise ValueError(f"No OOD images found under '{ood_dir}'.")
    return paths


def run_offline_field_calibration(
    *,
    crop: str,
    onnx_manifest_path: Path,
    in_dist_dir: Path,
    ood_dir: Path,
    train_split_manifest: Path | None = None,
    cal_fraction: float = 0.4,
    baseline_policy: SelectionPolicy | None = None,
    classifier: OnnxImageClassifier | None = None,
) -> dict[str, Any]:
    """Audit field photos and run offline ONNX calibration/held-out evaluation."""
    manifest = OnnxArtifactManifest.from_file(onnx_manifest_path)
    active_classifier = classifier or OnnxImageClassifier(
        manifest=manifest,
        artifact_dir=onnx_manifest_path.parent,
    )
    in_dist_records = _discover_in_dist(in_dist_dir)
    ood_paths = _discover_ood(ood_dir)
    train_hashes = (
        extract_manifest_sha256_digests(train_split_manifest)
        if train_split_manifest is not None
        else None
    )

    audit = audit_field_dataset(
        crop=crop,
        in_dist_records=in_dist_records,
        ood_paths=ood_paths,
        expected_labels=manifest.labels,
        train_split_hashes=train_hashes,
    )

    label_to_idx = {lbl: idx for idx, lbl in enumerate(manifest.labels)}
    settings = Settings()
    quality_findings: Counter[str] = Counter()
    in_logits_rows: list[np.ndarray[Any, Any]] = []
    in_targets: list[int] = []
    in_ids: list[str] = []

    for label, path in in_dist_records:
        if label not in label_to_idx:
            continue
        media_type = _EXT_TO_MEDIA_TYPE.get(path.suffix.lower(), "application/octet-stream")
        try:
            inspected = inspect_image(path.read_bytes(), media_type=media_type, settings=settings)
        except ImageInputError as exc:
            quality_findings[exc.code] += 1
            continue
        if not inspected.report.passed:
            for finding in inspected.report.findings:
                quality_findings[finding] += 1
            continue
        raw = active_classifier.predict(inspected.image)
        in_logits_rows.append(np.asarray(raw.logits, dtype=np.float64))
        in_targets.append(label_to_idx[label])
        in_ids.append(compute_file_sha256(path))

    ood_logits_rows: list[np.ndarray[Any, Any]] = []
    ood_ids: list[str] = []
    ood_quality_rejected = 0
    for path in ood_paths:
        media_type = _EXT_TO_MEDIA_TYPE.get(path.suffix.lower(), "application/octet-stream")
        try:
            inspected = inspect_image(path.read_bytes(), media_type=media_type, settings=settings)
        except ImageInputError:
            ood_quality_rejected += 1
            continue
        if not inspected.report.passed:
            ood_quality_rejected += 1
            continue
        raw = active_classifier.predict(inspected.image)
        ood_logits_rows.append(np.asarray(raw.logits, dtype=np.float64))
        ood_ids.append(compute_file_sha256(path))

    quality_pass_rate = len(in_logits_rows) / len(in_dist_records) if in_dist_records else 0.0
    calibration_report = run_field_shift_calibration(
        labels=manifest.labels,
        in_dist_logits=np.vstack(in_logits_rows),
        in_dist_targets=np.asarray(in_targets, dtype=np.int64),
        in_dist_ids=in_ids,
        ood_logits=np.vstack(ood_logits_rows) if ood_logits_rows else None,
        ood_ids=ood_ids,
        baseline_policy=baseline_policy,
        cal_fraction=cal_fraction,
        protocol_compliant=audit.protocol_compliant,
        quality_pass_rate=quality_pass_rate,
    )

    return {
        "crop": crop,
        "model_id": manifest.model_id,
        "model_revision": manifest.revision,
        "model_sha256": manifest.sha256,
        "manifest_audit": audit.to_dict(),
        "quality_gate": {
            "in_dist_total": len(in_dist_records),
            "in_dist_quality_passed": len(in_logits_rows),
            "quality_pass_rate": round(quality_pass_rate, 4),
            "quality_findings": dict(sorted(quality_findings.items())),
            "ood_quality_rejected": ood_quality_rejected,
        },
        "calibration_evaluation": calibration_report.to_dict(),
        "certified_indonesia_field_audited": calibration_report.certified_indonesia_field_audited,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit Indonesian field photos and evaluate held-out domain-shift calibration."
    )
    parser.add_argument("--crop", choices=("bean", "paddy"), default="paddy")
    parser.add_argument("--onnx-manifest", type=Path, required=True)
    parser.add_argument("--in-dist-dir", type=Path, required=True)
    parser.add_argument("--ood-dir", type=Path, required=True)
    parser.add_argument("--train-split-manifest", type=Path, default=None)
    parser.add_argument("--cal-fraction", type=float, default=0.4)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    report = run_offline_field_calibration(
        crop=args.crop,
        onnx_manifest_path=args.onnx_manifest,
        in_dist_dir=args.in_dist_dir,
        ood_dir=args.ood_dir,
        train_split_manifest=args.train_split_manifest,
        cal_fraction=args.cal_fraction,
    )
    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(json.dumps(report, indent=2))
    return 0 if report["certified_indonesia_field_audited"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
