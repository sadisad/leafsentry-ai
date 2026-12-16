"""Zero-leakage Indonesian field dataset auditing and domain-shift calibration.

Implements machine-verifiable enforcement of docs/evaluation/INDONESIA_FIELD_PROTOCOL.md:
1. Dataset manifest audit: per-class minimums, OOD minimums, SHA-256 deduplication,
   train/val split zero-leakage checks, and farmer GPS-EXIF privacy detection.
2. Stratified calibration vs untouched held-out test splitting (zero hash overlap).
3. Calibration-only temperature scaling and (min_confidence, min_margin) operating-point
   sweep evaluated strictly on the untouched held-out split with fail-closed gates.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from leafsentry.backends.onnx_classifier import compute_file_sha256
from leafsentry.calibration import (
    CalibrationMetrics,
    compute_ood_rejection_rate,
    evaluate_calibration,
    fit_temperature,
)
from leafsentry.prediction import SelectionPolicy

PROTOCOL_MIN_IN_DIST = 36
PROTOCOL_MIN_PER_CLASS = 6
PROTOCOL_MIN_OOD = 20
PROTOCOL_MIN_QUALITY_PASS_RATE = 0.80
PROTOCOL_MIN_SELECTIVE_ACCURACY = 0.90
PROTOCOL_MIN_COVERAGE = 0.75
PROTOCOL_MIN_OOD_REJECTION = 0.90

_GPS_INFO_EXIF_TAG = 34853


@dataclass(frozen=True, slots=True)
class FieldManifestAudit:
    """Protocol-compliance, zero-leakage, and privacy audit for a field photo set."""

    crop: str
    dataset_sha256: str
    in_dist_total: int
    ood_total: int
    per_class_counts: dict[str, int]
    unknown_labels: tuple[str, ...]
    missing_or_undersampled_classes: dict[str, int]
    duplicate_in_dist_hashes: tuple[str, ...]
    in_dist_ood_overlap_hashes: tuple[str, ...]
    train_leakage_hashes: tuple[str, ...]
    gps_exif_files: tuple[str, ...]
    protocol_compliant: bool
    violations: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "crop": self.crop,
            "dataset_sha256": self.dataset_sha256,
            "in_dist_total": self.in_dist_total,
            "ood_total": self.ood_total,
            "per_class_counts": self.per_class_counts,
            "unknown_labels": list(self.unknown_labels),
            "missing_or_undersampled_classes": self.missing_or_undersampled_classes,
            "duplicate_in_dist_hashes": list(self.duplicate_in_dist_hashes),
            "in_dist_ood_overlap_hashes": list(self.in_dist_ood_overlap_hashes),
            "train_leakage_hashes": list(self.train_leakage_hashes),
            "gps_exif_files": list(self.gps_exif_files),
            "protocol_compliant": self.protocol_compliant,
            "violations": list(self.violations),
        }


@dataclass(frozen=True, slots=True)
class ThresholdSweepCandidate:
    """One operating point scored strictly on the calibration subset."""

    min_confidence: float
    min_margin: float
    cal_coverage: float
    cal_selective_accuracy: float | None
    cal_ood_rejection: float | None
    passes_cal_safety: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "min_confidence": round(self.min_confidence, 4),
            "min_margin": round(self.min_margin, 4),
            "cal_coverage": round(self.cal_coverage, 6),
            "cal_selective_accuracy": (
                None
                if self.cal_selective_accuracy is None
                else round(self.cal_selective_accuracy, 6)
            ),
            "cal_ood_rejection": (
                None if self.cal_ood_rejection is None else round(self.cal_ood_rejection, 6)
            ),
            "passes_cal_safety": self.passes_cal_safety,
        }


@dataclass(frozen=True, slots=True)
class FieldCalibrationReport:
    """Held-out evaluation comparing production baseline vs field-recalibrated policy."""

    labels: tuple[str, ...]
    calibration_in_dist_count: int
    test_in_dist_count: int
    calibration_ood_count: int
    test_ood_count: int
    fitted_temperature: float
    baseline_policy: dict[str, float]
    selected_policy: dict[str, float] | None
    baseline_test_metrics: CalibrationMetrics
    baseline_test_ood_rejection: float | None
    recalibrated_test_metrics: CalibrationMetrics | None
    recalibrated_test_ood_rejection: float | None
    test_per_class_recall: dict[str, float]
    test_confusion_matrix: dict[str, dict[str, int]]
    gates: dict[str, bool]
    all_gates_passed: bool
    certified_indonesia_field_audited: bool
    sweep_candidates_evaluated: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "labels": list(self.labels),
            "splits": {
                "calibration_in_dist": self.calibration_in_dist_count,
                "test_in_dist": self.test_in_dist_count,
                "calibration_ood": self.calibration_ood_count,
                "test_ood": self.test_ood_count,
            },
            "fitted_temperature": round(self.fitted_temperature, 6),
            "baseline_policy": self.baseline_policy,
            "selected_policy": self.selected_policy,
            "baseline_test": {
                "metrics": self.baseline_test_metrics.to_dict(),
                "ood_rejection_rate": (
                    None
                    if self.baseline_test_ood_rejection is None
                    else round(self.baseline_test_ood_rejection, 6)
                ),
            },
            "recalibrated_test": (
                None
                if self.recalibrated_test_metrics is None
                else {
                    "metrics": self.recalibrated_test_metrics.to_dict(),
                    "ood_rejection_rate": (
                        None
                        if self.recalibrated_test_ood_rejection is None
                        else round(self.recalibrated_test_ood_rejection, 6)
                    ),
                }
            ),
            "test_per_class_recall": self.test_per_class_recall,
            "test_confusion_matrix": self.test_confusion_matrix,
            "gates": self.gates,
            "all_gates_passed": self.all_gates_passed,
            "certified_indonesia_field_audited": self.certified_indonesia_field_audited,
            "sweep_candidates_evaluated": self.sweep_candidates_evaluated,
        }


def extract_manifest_sha256_digests(manifest_path: Path) -> set[str]:
    """Recursively extract 64-char hex SHA-256 digests from a split manifest JSON."""
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    digests: set[str] = set()
    hex_chars = frozenset("0123456789abcdef")

    def _walk(node: Any) -> None:
        if isinstance(node, str):
            norm = node.strip().lower()
            if len(norm) == 64 and all(ch in hex_chars for ch in norm):
                digests.add(norm)
        elif isinstance(node, dict):
            for value in node.values():
                _walk(value)
        elif isinstance(node, list):
            for item in node:
                _walk(item)

    _walk(payload)
    return digests


def has_gps_exif(image_path: Path) -> bool:
    """Return True if an image carries a GPSInfo EXIF tag."""
    try:
        with Image.open(image_path) as img:
            exif = img.getexif()
            return _GPS_INFO_EXIF_TAG in exif
    except Exception:
        return False


def audit_field_dataset(
    *,
    crop: str,
    in_dist_records: Sequence[tuple[str, Path]],
    ood_paths: Sequence[Path],
    expected_labels: Sequence[str],
    train_split_hashes: set[str] | None = None,
    min_in_dist: int = PROTOCOL_MIN_IN_DIST,
    min_per_class: int = PROTOCOL_MIN_PER_CLASS,
    min_ood: int = PROTOCOL_MIN_OOD,
) -> FieldManifestAudit:
    """Audit a field photo set for protocol minimums, zero leakage, and GPS EXIF."""
    expected_set = set(expected_labels)
    per_class: Counter[str] = Counter()
    in_dist_hashes: list[tuple[str, str]] = []
    hash_to_labels: defaultdict[str, set[str]] = defaultdict(set)
    hash_counts: Counter[str] = Counter()
    gps_files: list[str] = []

    for label, path in in_dist_records:
        per_class[label] += 1
        digest = compute_file_sha256(path)
        in_dist_hashes.append((label, digest))
        hash_to_labels[digest].add(label)
        hash_counts[digest] += 1
        if has_gps_exif(path):
            gps_files.append(f"in_distribution/{label}/{path.name}")

    ood_hash_set: set[str] = set()
    ood_entries: list[str] = []
    for path in ood_paths:
        digest = compute_file_sha256(path)
        ood_hash_set.add(digest)
        ood_entries.append(digest)
        if has_gps_exif(path):
            gps_files.append(f"ood/{path.name}")

    unknown_labels = tuple(sorted(lbl for lbl in per_class if lbl not in expected_set))
    undersampled = {
        lbl: per_class.get(lbl, 0)
        for lbl in sorted(expected_set)
        if per_class.get(lbl, 0) < min_per_class
    }

    duplicate_in_dist = tuple(sorted(h for h, cnt in hash_counts.items() if cnt > 1))
    in_dist_hash_set = {digest for _, digest in in_dist_hashes}
    overlap_ood = tuple(sorted(in_dist_hash_set & ood_hash_set))
    known_train = {h.strip().lower() for h in (train_split_hashes or set())}
    train_leakage = tuple(sorted((in_dist_hash_set | ood_hash_set) & known_train))

    manifest_hasher = hashlib.sha256()
    for label, digest in sorted(in_dist_hashes):
        manifest_hasher.update(f"in:{label}:{digest}\n".encode())
    for digest in sorted(ood_entries):
        manifest_hasher.update(f"ood:{digest}\n".encode())
    dataset_sha256 = manifest_hasher.hexdigest()

    violations: list[str] = []
    if len(in_dist_records) < min_in_dist:
        violations.append(f"in_dist_below_minimum:{len(in_dist_records)}<{min_in_dist}")
    if unknown_labels:
        violations.append(f"unknown_labels:{','.join(unknown_labels)}")
    if undersampled:
        violations.append(
            "undersampled_classes:"
            + ",".join(f"{lbl}={cnt}<{min_per_class}" for lbl, cnt in undersampled.items())
        )
    if len(ood_paths) < min_ood:
        violations.append(f"ood_below_minimum:{len(ood_paths)}<{min_ood}")
    if duplicate_in_dist:
        violations.append(f"duplicate_in_dist_images:{len(duplicate_in_dist)}")
    if overlap_ood:
        violations.append(f"in_dist_ood_overlap:{len(overlap_ood)}")
    if train_leakage:
        violations.append(f"train_split_leakage:{len(train_leakage)}")

    return FieldManifestAudit(
        crop=crop,
        dataset_sha256=dataset_sha256,
        in_dist_total=len(in_dist_records),
        ood_total=len(ood_paths),
        per_class_counts={
            lbl: per_class.get(lbl, 0) for lbl in sorted(expected_set | set(per_class))
        },
        unknown_labels=unknown_labels,
        missing_or_undersampled_classes=undersampled,
        duplicate_in_dist_hashes=duplicate_in_dist,
        in_dist_ood_overlap_hashes=overlap_ood,
        train_leakage_hashes=train_leakage,
        gps_exif_files=tuple(sorted(gps_files)),
        protocol_compliant=len(violations) == 0,
        violations=tuple(violations),
    )


def stratified_calibration_split(
    targets: np.ndarray[Any, Any],
    sample_ids: Sequence[str],
    *,
    cal_fraction: float = 0.4,
    seed: str = "leafsentry-id-v1",
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    """Deterministically split sample indices into disjoint calibration and held-out test sets.

    Orders each class by SHA-256(seed + sample_id) so split membership is reproducible across
    platforms and insensitive to directory listing order. Every class with >= 2 samples receives
    at least 1 sample in calibration and at least 1 sample in held-out test.
    """
    y = np.asarray(targets, dtype=np.int64)
    if y.ndim != 1 or len(y) != len(sample_ids):
        raise ValueError("targets and sample_ids must have identical 1D length")
    if not (0.0 < cal_fraction < 1.0):
        raise ValueError("cal_fraction must be strictly between 0 and 1")

    by_class: defaultdict[int, list[int]] = defaultdict(list)
    for idx, cls_idx in enumerate(y.tolist()):
        by_class[int(cls_idx)].append(idx)

    cal_indices: list[int] = []
    test_indices: list[int] = []
    for cls_idx in sorted(by_class):
        members = by_class[cls_idx]
        if len(members) < 2:
            raise ValueError(
                f"Class index {cls_idx} has only {len(members)} sample(s); "
                "at least 2 samples per class are required for a zero-leakage "
                "calibration/test split."
            )
        ranked = sorted(
            members,
            key=lambda i: hashlib.sha256(f"{seed}:{sample_ids[i]}".encode()).hexdigest(),
        )
        n_cal = max(1, min(len(ranked) - 1, round(len(ranked) * cal_fraction)))
        cal_indices.extend(ranked[:n_cal])
        test_indices.extend(ranked[n_cal:])

    cal_arr = np.asarray(sorted(cal_indices), dtype=np.int64)
    test_arr = np.asarray(sorted(test_indices), dtype=np.int64)
    cal_id_set = {sample_ids[i] for i in cal_arr.tolist()}
    test_id_set = {sample_ids[i] for i in test_arr.tolist()}
    if cal_id_set & test_id_set:
        raise ValueError("Duplicate sample_ids detected across calibration and test splits")
    return cal_arr, test_arr


def _deterministic_ood_split(
    ood_count: int,
    ood_ids: Sequence[str],
    *,
    cal_fraction: float = 0.4,
    seed: str = "leafsentry-id-v1",
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    if ood_count < 2:
        raise ValueError("At least 2 OOD samples are required for calibration/test splitting")
    ranked = sorted(
        range(ood_count),
        key=lambda i: hashlib.sha256(f"{seed}:ood:{ood_ids[i]}".encode()).hexdigest(),
    )
    n_cal = max(1, min(ood_count - 1, round(ood_count * cal_fraction)))
    return (
        np.asarray(sorted(ranked[:n_cal]), dtype=np.int64),
        np.asarray(sorted(ranked[n_cal:]), dtype=np.int64),
    )


def sweep_operating_points(
    *,
    cal_logits: np.ndarray[Any, Any],
    cal_targets: np.ndarray[Any, Any],
    cal_ood_logits: np.ndarray[Any, Any] | None,
    temperature: float,
    confidence_grid: Sequence[float] = (0.55, 0.60, 0.65, 0.70, 0.75, 0.80, 0.85, 0.90),
    margin_grid: Sequence[float] = (0.10, 0.15, 0.20, 0.25, 0.30, 0.40),
    min_selective_accuracy: float = PROTOCOL_MIN_SELECTIVE_ACCURACY,
    min_ood_rejection: float = PROTOCOL_MIN_OOD_REJECTION,
) -> tuple[ThresholdSweepCandidate | None, list[ThresholdSweepCandidate]]:
    """Sweep (min_confidence, min_margin) strictly on calibration data and pick highest coverage."""
    candidates: list[ThresholdSweepCandidate] = []
    passing: list[ThresholdSweepCandidate] = []

    for conf in confidence_grid:
        for margin in margin_grid:
            policy = SelectionPolicy(min_confidence=conf, min_margin=margin, temperature=1.0)
            metrics = evaluate_calibration(
                cal_logits, cal_targets, temperature=temperature, policy=policy
            )
            ood_rej = (
                compute_ood_rejection_rate(cal_ood_logits, temperature=temperature, policy=policy)
                if cal_ood_logits is not None and cal_ood_logits.shape[0] > 0
                else None
            )
            acc_ok = (
                metrics.accepted_accuracy is not None
                and metrics.accepted_accuracy >= min_selective_accuracy
            )
            ood_ok = ood_rej is None or ood_rej >= min_ood_rejection
            safe = acc_ok and ood_ok
            cand = ThresholdSweepCandidate(
                min_confidence=conf,
                min_margin=margin,
                cal_coverage=metrics.coverage,
                cal_selective_accuracy=metrics.accepted_accuracy,
                cal_ood_rejection=ood_rej,
                passes_cal_safety=safe,
            )
            candidates.append(cand)
            if safe:
                passing.append(cand)

    if not passing:
        return None, candidates

    best = max(
        passing,
        key=lambda c: (
            c.cal_coverage,
            c.cal_selective_accuracy or 0.0,
            c.cal_ood_rejection or 0.0,
            c.min_confidence,
            c.min_margin,
        ),
    )
    return best, candidates


def run_field_shift_calibration(
    *,
    labels: Sequence[str],
    in_dist_logits: np.ndarray[Any, Any],
    in_dist_targets: np.ndarray[Any, Any],
    in_dist_ids: Sequence[str],
    ood_logits: np.ndarray[Any, Any] | None = None,
    ood_ids: Sequence[str] | None = None,
    baseline_policy: SelectionPolicy | None = None,
    cal_fraction: float = 0.4,
    protocol_compliant: bool = True,
    quality_pass_rate: float = 1.0,
    min_quality_pass_rate: float = PROTOCOL_MIN_QUALITY_PASS_RATE,
    min_selective_accuracy: float = PROTOCOL_MIN_SELECTIVE_ACCURACY,
    min_coverage: float = PROTOCOL_MIN_COVERAGE,
    min_ood_rejection: float = PROTOCOL_MIN_OOD_REJECTION,
) -> FieldCalibrationReport:
    """Fit calibration-only temperature/thresholds and score strictly on untouched held-out test."""
    active_baseline = baseline_policy or SelectionPolicy()
    label_tuple = tuple(labels)
    logits_arr = np.asarray(in_dist_logits, dtype=np.float64)
    targets_arr = np.asarray(in_dist_targets, dtype=np.int64)

    cal_idx, test_idx = stratified_calibration_split(
        targets_arr, in_dist_ids, cal_fraction=cal_fraction
    )
    cal_logits, cal_targets = logits_arr[cal_idx], targets_arr[cal_idx]
    test_logits, test_targets = logits_arr[test_idx], targets_arr[test_idx]

    cal_ood: np.ndarray[Any, Any] | None = None
    test_ood: np.ndarray[Any, Any] | None = None
    if ood_logits is not None and ood_logits.shape[0] > 0:
        ood_arr = np.asarray(ood_logits, dtype=np.float64)
        eff_ood_ids = (
            list(ood_ids)
            if ood_ids is not None
            else [f"ood-{idx}" for idx in range(ood_arr.shape[0])]
        )
        ood_cal_idx, ood_test_idx = _deterministic_ood_split(
            ood_arr.shape[0], eff_ood_ids, cal_fraction=cal_fraction
        )
        cal_ood = ood_arr[ood_cal_idx]
        test_ood = ood_arr[ood_test_idx]

    baseline_test_metrics = evaluate_calibration(
        test_logits,
        test_targets,
        temperature=active_baseline.temperature,
        policy=active_baseline,
    )
    baseline_test_ood = (
        compute_ood_rejection_rate(
            test_ood, temperature=active_baseline.temperature, policy=active_baseline
        )
        if test_ood is not None
        else None
    )

    fitted_temp = fit_temperature(cal_logits, cal_targets, min_temp=0.5, max_temp=5.0)
    best_cand, all_cands = sweep_operating_points(
        cal_logits=cal_logits,
        cal_targets=cal_targets,
        cal_ood_logits=cal_ood,
        temperature=fitted_temp,
        min_selective_accuracy=min_selective_accuracy,
        min_ood_rejection=min_ood_rejection,
    )
    # Guard small high-accuracy calibration sets: if NLL sharpening (T < 1.0) collapses OOD
    # separation on cal_ood while unscaled T = 1.0 preserves safety, prefer T = 1.0.
    active_temp = fitted_temp
    if best_cand is None or (fitted_temp < 1.0 and cal_ood is not None):
        unscaled_cand, unscaled_cands = sweep_operating_points(
            cal_logits=cal_logits,
            cal_targets=cal_targets,
            cal_ood_logits=cal_ood,
            temperature=1.0,
            min_selective_accuracy=min_selective_accuracy,
            min_ood_rejection=min_ood_rejection,
        )
        if unscaled_cand is not None and (
            best_cand is None or unscaled_cand.cal_coverage > best_cand.cal_coverage
        ):
            active_temp = 1.0
            best_cand = unscaled_cand
            all_cands = unscaled_cands

    # Raw confusion matrix and per-class recall on held-out test logits (argmax invariant to T > 0)
    preds = np.argmax(test_logits, axis=1)
    confusion: dict[str, dict[str, int]] = {
        true_lbl: dict.fromkeys(label_tuple, 0) for true_lbl in label_tuple
    }
    for t_idx, p_idx in zip(test_targets.tolist(), preds.tolist(), strict=True):
        confusion[label_tuple[int(t_idx)]][label_tuple[int(p_idx)]] += 1

    per_class_recall: dict[str, float] = {}
    for lbl in label_tuple:
        row_total = sum(confusion[lbl].values())
        per_class_recall[lbl] = round(confusion[lbl][lbl] / row_total, 4) if row_total else 0.0

    recal_metrics: CalibrationMetrics | None = None
    recal_ood: float | None = None
    selected_policy_dict: dict[str, float] | None = None
    if best_cand is not None:
        recal_policy = SelectionPolicy(
            min_confidence=best_cand.min_confidence,
            min_margin=best_cand.min_margin,
            temperature=active_temp,
        )
        selected_policy_dict = {
            "min_confidence": round(recal_policy.min_confidence, 4),
            "min_margin": round(recal_policy.min_margin, 4),
            "temperature": round(active_temp, 6),
        }
        recal_metrics = evaluate_calibration(
            test_logits,
            test_targets,
            temperature=active_temp,
            policy=recal_policy,
        )
        recal_ood = (
            compute_ood_rejection_rate(test_ood, temperature=active_temp, policy=recal_policy)
            if test_ood is not None
            else None
        )

    gates: dict[str, bool] = {
        "protocol_manifest_compliant": protocol_compliant,
        "quality_pass_rate": quality_pass_rate >= min_quality_pass_rate,
        "calibration_operating_point_found": best_cand is not None,
        "held_out_selective_accuracy": (
            recal_metrics is not None
            and recal_metrics.accepted_accuracy is not None
            and recal_metrics.accepted_accuracy >= min_selective_accuracy
        ),
        "held_out_coverage": (recal_metrics is not None and recal_metrics.coverage >= min_coverage),
    }
    if test_ood is not None:
        gates["held_out_ood_rejection"] = recal_ood is not None and recal_ood >= min_ood_rejection
    else:
        gates["held_out_ood_rejection"] = False

    all_passed = all(gates.values())
    return FieldCalibrationReport(
        labels=label_tuple,
        calibration_in_dist_count=int(cal_idx.shape[0]),
        test_in_dist_count=int(test_idx.shape[0]),
        calibration_ood_count=0 if cal_ood is None else int(cal_ood.shape[0]),
        test_ood_count=0 if test_ood is None else int(test_ood.shape[0]),
        fitted_temperature=fitted_temp,
        baseline_policy={
            "min_confidence": active_baseline.min_confidence,
            "min_margin": active_baseline.min_margin,
            "temperature": active_baseline.temperature,
        },
        selected_policy=selected_policy_dict,
        baseline_test_metrics=baseline_test_metrics,
        baseline_test_ood_rejection=baseline_test_ood,
        recalibrated_test_metrics=recal_metrics,
        recalibrated_test_ood_rejection=recal_ood,
        test_per_class_recall=per_class_recall,
        test_confusion_matrix=confusion,
        gates=gates,
        all_gates_passed=all_passed,
        certified_indonesia_field_audited=all_passed,
        sweep_candidates_evaluated=len(all_cands),
    )
