#!/usr/bin/env python3
"""End-to-end field validation auditor for LeafSentry AI.

Submits a labeled directory of field photos (plus an optional OOD directory)
through the real LeafSentry HTTP boundary (or an injected predictor callable
in tests) so image-quality gating, EXIF handling, calibration, and selective
abstention are measured end-to-end against docs/evaluation/INDONESIA_FIELD_PROTOCOL.md.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import urllib.error
import urllib.request
import uuid
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}

DEFAULT_MIN_QUALITY_PASS_RATE = 0.80
DEFAULT_MIN_SELECTIVE_ACCURACY = 0.90
DEFAULT_MIN_COVERAGE = 0.75
DEFAULT_MIN_OOD_REJECTION = 0.90


def discover_labeled_images(root_dir: Path) -> list[tuple[str, Path]]:
    """Return sorted (true_label, image_path) pairs from <root>/<label>/*."""
    if not root_dir.is_dir():
        raise FileNotFoundError(f"In-distribution directory not found: {root_dir}")
    records: list[tuple[str, Path]] = []
    for label_dir in sorted(p for p in root_dir.iterdir() if p.is_dir()):
        label = label_dir.name
        for img_path in sorted(label_dir.rglob("*")):
            if img_path.is_file() and img_path.suffix.lower() in IMAGE_EXTENSIONS:
                records.append((label, img_path))
    if not records:
        raise ValueError(f"No labeled images found under '{root_dir}'.")
    return records


def discover_ood_images(ood_dir: Path | None) -> list[Path]:
    """Return sorted OOD image paths if ood_dir is provided."""
    if ood_dir is None:
        return []
    if not ood_dir.is_dir():
        raise FileNotFoundError(f"OOD directory not found: {ood_dir}")
    paths = sorted(
        p for p in ood_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )
    if not paths:
        raise ValueError(f"No OOD images found under '{ood_dir}'.")
    return paths


def _encode_multipart_file(file_path: Path) -> tuple[bytes, str]:
    boundary = f"----LeafSentryFieldAudit{uuid.uuid4().hex}"
    content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    file_bytes = file_path.read_bytes()
    header = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode()
    footer = f"\r\n--{boundary}--\r\n".encode()
    return header + file_bytes + footer, f"multipart/form-data; boundary={boundary}"


def post_prediction(
    api_url: str, crop: str, image_path: Path, timeout_s: float = 30.0
) -> dict[str, Any]:
    """Send one image to POST /v1/predictions?crop=<crop> using stdlib urllib."""
    if not api_url.startswith(("http://", "https://")):
        raise ValueError(f"Unsupported API URL scheme: {api_url!r}")
    endpoint = f"{api_url.rstrip('/')}/v1/predictions?crop={crop}"
    body, content_type = _encode_multipart_file(image_path)
    req = urllib.request.Request(  # noqa: S310
        endpoint,
        data=body,
        headers={"Content-Type": content_type, "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:  # noqa: S310
            return dict(json.loads(resp.read().decode("utf-8")))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code} for {image_path.name}: {detail}") from exc


def evaluate_field_records(
    *,
    crop: str,
    in_dist_records: list[tuple[str, Path]],
    ood_paths: list[Path],
    predict_fn: Callable[[Path], dict[str, Any]],
    min_quality_pass_rate: float = DEFAULT_MIN_QUALITY_PASS_RATE,
    min_selective_accuracy: float = DEFAULT_MIN_SELECTIVE_ACCURACY,
    min_coverage: float = DEFAULT_MIN_COVERAGE,
    min_ood_rejection: float = DEFAULT_MIN_OOD_REJECTION,
) -> dict[str, Any]:
    """Run end-to-end field evaluation and compute protocol PASS/FAIL gates."""
    total = len(in_dist_records)
    quality_passed = 0
    quality_findings: Counter[str] = Counter()
    accepted_total = 0
    accepted_correct = 0
    abstained_after_quality = 0
    per_class: dict[str, dict[str, int]] = {}
    latencies_ms: list[float] = []
    sample_rows: list[dict[str, Any]] = []

    for true_label, img_path in in_dist_records:
        payload = predict_fn(img_path)
        latencies_ms.append(float(payload.get("latency_ms", 0.0)))
        q_passed = bool(payload.get("quality", {}).get("passed", False))
        findings = list(payload.get("quality", {}).get("findings", []))
        decision = str(payload.get("decision", "abstained"))
        prediction = payload.get("prediction")

        stats = per_class.setdefault(
            true_label,
            {"total": 0, "quality_passed": 0, "accepted": 0, "accepted_correct": 0},
        )
        stats["total"] += 1

        if q_passed:
            quality_passed += 1
            stats["quality_passed"] += 1
            if decision == "accepted":
                accepted_total += 1
                stats["accepted"] += 1
                if prediction == true_label:
                    accepted_correct += 1
                    stats["accepted_correct"] += 1
            else:
                abstained_after_quality += 1
        else:
            for finding in findings:
                quality_findings[str(finding)] += 1

        sample_rows.append(
            {
                "file": img_path.name,
                "true_label": true_label,
                "decision": decision,
                "prediction": prediction,
                "quality_passed": q_passed,
                "quality_findings": findings,
                "confidence": payload.get("confidence"),
                "margin": payload.get("margin"),
            }
        )

    quality_pass_rate = quality_passed / total if total else 0.0
    coverage_on_quality_passed = accepted_total / quality_passed if quality_passed else 0.0
    selective_accuracy = accepted_correct / accepted_total if accepted_total else 0.0

    ood_total = len(ood_paths)
    ood_abstained = 0
    ood_rows: list[dict[str, Any]] = []
    for ood_path in ood_paths:
        payload = predict_fn(ood_path)
        decision = str(payload.get("decision", "abstained"))
        if decision != "accepted":
            ood_abstained += 1
        ood_rows.append(
            {
                "file": ood_path.name,
                "decision": decision,
                "prediction": payload.get("prediction"),
                "confidence": payload.get("confidence"),
                "abstention_reasons": payload.get("abstention_reasons", []),
            }
        )

    ood_rejection_rate = (ood_abstained / ood_total) if ood_total else None

    gates: dict[str, bool] = {
        "quality_pass_rate": quality_pass_rate >= min_quality_pass_rate,
        "selective_accuracy": accepted_total > 0 and selective_accuracy >= min_selective_accuracy,
        "coverage_on_quality_passed": coverage_on_quality_passed >= min_coverage,
    }
    if ood_rejection_rate is not None:
        gates["ood_rejection_rate"] = ood_rejection_rate >= min_ood_rejection

    per_class_summary = {
        label: {
            **counts,
            "accepted_accuracy": (
                round(counts["accepted_correct"] / counts["accepted"], 4)
                if counts["accepted"]
                else None
            ),
        }
        for label, counts in sorted(per_class.items())
    }

    sorted_lat = sorted(latencies_ms)
    p95_idx = min(len(sorted_lat) - 1, int(0.95 * len(sorted_lat))) if sorted_lat else 0

    return {
        "crop": crop,
        "in_distribution": {
            "total": total,
            "quality_passed": quality_passed,
            "quality_pass_rate": round(quality_pass_rate, 4),
            "quality_findings": dict(sorted(quality_findings.items())),
            "accepted": accepted_total,
            "accepted_correct": accepted_correct,
            "abstained_after_quality": abstained_after_quality,
            "coverage_on_quality_passed": round(coverage_on_quality_passed, 4),
            "selective_accuracy": round(selective_accuracy, 4),
            "selective_risk": round(1.0 - selective_accuracy, 4) if accepted_total else None,
            "per_class": per_class_summary,
        },
        "ood": {
            "total": ood_total,
            "abstained": ood_abstained,
            "rejection_rate": (
                round(ood_rejection_rate, 4) if ood_rejection_rate is not None else None
            ),
        },
        "latency_ms": {
            "median": round(sorted_lat[len(sorted_lat) // 2], 2) if sorted_lat else 0.0,
            "p95": round(sorted_lat[p95_idx], 2) if sorted_lat else 0.0,
        },
        "gates": gates,
        "all_gates_passed": all(gates.values()),
        "samples": sample_rows,
        "ood_samples": ood_rows,
    }


def build_local_onnx_predictor(
    onnx_manifest_path: Path,
    *,
    min_confidence: float = 0.75,
    min_margin: float = 0.20,
    temperature: float = 1.0,
) -> Callable[[Path], dict[str, Any]]:
    """Return an offline local ONNX predictor callable matching POST /v1/predictions shape."""
    import time

    from leafsentry.backends.onnx_classifier import OnnxArtifactManifest, OnnxImageClassifier
    from leafsentry.config import Settings
    from leafsentry.errors import ImageInputError
    from leafsentry.image_guard import inspect_image
    from leafsentry.prediction import SelectionPolicy, select_prediction

    manifest = OnnxArtifactManifest.from_file(onnx_manifest_path)
    classifier = OnnxImageClassifier(manifest=manifest, artifact_dir=onnx_manifest_path.parent)
    policy = SelectionPolicy(
        min_confidence=min_confidence,
        min_margin=min_margin,
        temperature=temperature,
    )
    settings = Settings()
    ext_to_media = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }

    def _predict(image_path: Path) -> dict[str, Any]:
        started = time.perf_counter()
        media_type = ext_to_media.get(image_path.suffix.lower(), "application/octet-stream")
        try:
            inspected = inspect_image(
                image_path.read_bytes(), media_type=media_type, settings=settings
            )
        except ImageInputError as exc:
            return {
                "decision": "abstained",
                "prediction": None,
                "confidence": None,
                "margin": None,
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
                "quality": {"passed": False, "findings": [exc.code]},
                "abstention_reasons": ["quality_gate_failed"],
            }
        if not inspected.report.passed:
            return {
                "decision": "abstained",
                "prediction": None,
                "confidence": None,
                "margin": None,
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
                "quality": {
                    "passed": False,
                    "findings": list(inspected.report.findings),
                },
                "abstention_reasons": ["quality_gate_failed"],
            }
        raw = classifier.predict(inspected.image)
        outcome = select_prediction(raw, policy=policy)
        return {
            "decision": str(outcome.decision.value),
            "prediction": outcome.prediction,
            "confidence": outcome.confidence,
            "margin": outcome.margin,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 2),
            "quality": {"passed": True, "findings": []},
            "abstention_reasons": list(outcome.abstention_reasons),
        }

    return _predict


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate LeafSentry on an Indonesian field set.")
    parser.add_argument("--crop", choices=("bean", "paddy"), default="paddy")
    parser.add_argument("--in-dist-dir", type=Path, required=True)
    parser.add_argument("--ood-dir", type=Path, default=None)
    parser.add_argument("--api-url", default="https://leafsentry.syd.my.id")
    parser.add_argument(
        "--onnx-manifest",
        type=Path,
        default=None,
        help="Optional local ONNX artifact manifest for offline in-process evaluation",
    )
    parser.add_argument(
        "--train-split-manifest",
        type=Path,
        default=None,
        help="Optional training split_manifest.json for SHA-256 zero-leakage verification",
    )
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()

    in_dist_records = discover_labeled_images(args.in_dist_dir)
    ood_paths = discover_ood_images(args.ood_dir)

    if args.onnx_manifest is not None:
        predict_fn = build_local_onnx_predictor(args.onnx_manifest)
    else:

        def predict_fn(path: Path) -> dict[str, Any]:
            return post_prediction(args.api_url, args.crop, path, timeout_s=args.timeout)

    report = evaluate_field_records(
        crop=args.crop,
        in_dist_records=in_dist_records,
        ood_paths=ood_paths,
        predict_fn=predict_fn,
    )

    if args.train_split_manifest is not None or args.onnx_manifest is not None:
        from leafsentry.backends.onnx_classifier import OnnxArtifactManifest
        from leafsentry.field_calibration import (
            audit_field_dataset,
            extract_manifest_sha256_digests,
        )

        expected_labels = (
            OnnxArtifactManifest.from_file(args.onnx_manifest).labels
            if args.onnx_manifest is not None
            else tuple(sorted({lbl for lbl, _ in in_dist_records}))
        )
        train_hashes = (
            extract_manifest_sha256_digests(args.train_split_manifest)
            if args.train_split_manifest is not None
            else None
        )
        audit = audit_field_dataset(
            crop=args.crop,
            in_dist_records=in_dist_records,
            ood_paths=ood_paths,
            expected_labels=expected_labels,
            train_split_hashes=train_hashes,
        )
        report["manifest_audit"] = audit.to_dict()
        report["gates"]["protocol_manifest_compliant"] = audit.protocol_compliant
        report["all_gates_passed"] = all(report["gates"].values())

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    summary = {
        k: report[k]
        for k in ("crop", "in_distribution", "ood", "latency_ms", "gates", "all_gates_passed")
    }
    print(json.dumps(summary, indent=2))
    return 0 if report["all_gates_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
