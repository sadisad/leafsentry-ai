#!/usr/bin/env python3
"""Reproducible ADR-0001 Stage 3 pipeline: train, calibrate, export & gate Paddy ONNX weights.

Designed to run on a free Kaggle/Colab T4 GPU (or any CUDA/CPU machine) with PyTorch,
torchvision, and onnxruntime installed. Produces:
  - paddy_v1.onnx       (temperature-calibrated logits, ImageNet RGB NCHW 224x224)
  - manifest.json       (compatible with leafsentry.backends.onnx_classifier.OnnxArtifactManifest)
  - split_manifest.json (SHA-256 pinned train/val/test image paths for reproducibility)
  - gate_report.json    (ADR-0001 quantitative go/no-go verdict)

Example (Kaggle P100/T4):
  python scripts/train_export_paddy_onnx.py \\
    --data-dir /kaggle/input/paddy-disease-classification/train_images \\
    --ood-dir /kaggle/working/beans_ood \\
    --backbone mobilenet_v3_large \\
    --epochs 12 \\
    --output-dir /kaggle/working/paddy_artifact
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from leafsentry.backends.onnx_classifier import (
    OnnxArtifactManifest,
    compute_file_sha256,
    preprocess_rgb_nchw,
    verify_logits_parity,
)
from leafsentry.calibration import evaluate_paddy_gates, fit_temperature
from leafsentry.prediction import SelectionPolicy

PADDY_V1_LABELS: tuple[str, ...] = (
    "bacterial_leaf_blight",
    "blast",
    "brown_spot",
    "downy_mildew",
    "normal",
    "tungro",
)
IMAGENET_MEAN: tuple[float, float, float] = (0.485, 0.456, 0.406)
IMAGENET_STD: tuple[float, float, float] = (0.229, 0.224, 0.225)
INPUT_SIZE = 224
IMAGE_EXTENSIONS = frozenset({".jpg", ".jpeg", ".png", ".webp"})
PADDY_SCOPE_NOTE = (
    "Model-level screening evidence trained on Paddy Doctor (Tamil Nadu, India); "
    "not yet Indonesia field-validated diagnosis."
)


@dataclass(frozen=True)
class SampleRecord:
    path: Path
    label_idx: int
    label_name: str
    sha256: str


def _discover_class_samples(data_dir: Path, labels: tuple[str, ...]) -> list[SampleRecord]:
    records: list[SampleRecord] = []
    for idx, label in enumerate(labels):
        class_dir = data_dir / label
        if not class_dir.is_dir():
            raise FileNotFoundError(
                f"Expected class directory '{class_dir}' under --data-dir '{data_dir}'."
            )
        files = sorted(
            p for p in class_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )
        if not files:
            raise ValueError(f"No images found in '{class_dir}'.")
        for path in files:
            records.append(
                SampleRecord(
                    path=path,
                    label_idx=idx,
                    label_name=label,
                    sha256=compute_file_sha256(path),
                )
            )
    return records


def _stratified_split(
    records: list[SampleRecord],
    *,
    seed: int,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
) -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
    rng = random.Random(seed)  # noqa: S311 - deterministic dataset split shuffle
    by_class: dict[int, list[SampleRecord]] = {}
    for rec in records:
        by_class.setdefault(rec.label_idx, []).append(rec)

    train_split: list[SampleRecord] = []
    val_split: list[SampleRecord] = []
    test_split: list[SampleRecord] = []

    for label_idx in sorted(by_class):
        group = list(by_class[label_idx])
        rng.shuffle(group)
        n = len(group)
        n_test = max(1, round(n * test_ratio))
        n_val = max(1, round(n * val_ratio))
        test_split.extend(group[:n_test])
        val_split.extend(group[n_test : n_test + n_val])
        train_split.extend(group[n_test + n_val :])

    return train_split, val_split, test_split


def _build_backbone(name: str, num_classes: int) -> Any:
    import torch.nn as nn
    from torchvision import models

    if name == "mobilenet_v3_large":
        model = models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.DEFAULT)
        in_features = model.classifier[-1].in_features
        model.classifier[-1] = nn.Linear(in_features, num_classes)
        return model
    if name == "convnext_tiny":
        model = models.convnext_tiny(weights=models.ConvNeXt_Tiny_Weights.DEFAULT)
        in_features = model.classifier[-1].in_features
        model.classifier[-1] = nn.Linear(in_features, num_classes)
        return model
    raise ValueError(f"Unsupported backbone: {name}")


def _collect_logits(
    model: Any, loader: Any, device: Any
) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any]]:
    import torch

    model.eval()
    logits_parts: list[np.ndarray[Any, Any]] = []
    target_parts: list[np.ndarray[Any, Any]] = []
    with torch.no_grad():
        for images, targets in loader:
            outputs = model(images.to(device))
            logits_parts.append(outputs.detach().cpu().numpy().astype(np.float64))
            target_parts.append(targets.detach().cpu().numpy().astype(np.int64))
    return np.concatenate(logits_parts, axis=0), np.concatenate(target_parts, axis=0)


def _collect_ood_logits(
    model: Any, ood_dir: Path | None, device: Any, max_images: int = 256
) -> np.ndarray[Any, Any] | None:
    if ood_dir is None or not ood_dir.is_dir():
        return None
    import torch

    files = sorted(
        p for p in ood_dir.rglob("*") if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
    )[:max_images]
    if not files:
        return None

    model.eval()
    rows: list[np.ndarray[Any, Any]] = []
    with torch.no_grad():
        for path in files:
            with Image.open(path) as img:
                tensor = preprocess_rgb_nchw(
                    img, input_size=INPUT_SIZE, mean=IMAGENET_MEAN, std=IMAGENET_STD
                )
            out = model(torch.from_numpy(tensor).to(device))
            rows.append(out.detach().cpu().numpy().astype(np.float64))
    return np.concatenate(rows, axis=0)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--data-dir", type=Path, required=True, help="Directory with 6 class subdirs"
    )
    parser.add_argument(
        "--ood-dir", type=Path, default=None, help="Directory of cross-crop OOD images (e.g. beans)"
    )
    parser.add_argument(
        "--backbone",
        choices=("mobilenet_v3_large", "convnext_tiny"),
        default="mobilenet_v3_large",
    )
    parser.add_argument("--epochs", type=int, default=12)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--revision", type=str, default="paddy-v1")
    parser.add_argument("--onnx-filename", type=str, default="paddy_v1.onnx")
    parser.add_argument(
        "--split-manifest",
        type=Path,
        default=None,
        help="Optional existing split_manifest.json to reuse exact pinned train/val/test splits.",
    )
    parser.add_argument(
        "--domain-generalization",
        action="store_true",
        help=(
            "Enable v2 domain-generalization recipe: stronger scale/rotation/color/blur/"
            "erasing augmentation plus inverse-sqrt class-balanced cross-entropy loss."
        ),
    )
    parser.add_argument(
        "--freeze-blocks",
        type=int,
        default=0,
        help="Freeze the first N blocks of model.features (0 trains full backbone).",
    )
    parser.add_argument(
        "--mahalanobis-shrinkage",
        type=float,
        default=0.15,
        help="Ledoit-Wolf-style covariance shrinkage toward isotropic variance (0..1).",
    )
    parser.add_argument(
        "--mahalanobis-quantile",
        type=float,
        default=98.0,
        help="Validation percentile used as Mahalanobis attenuation midpoint.",
    )
    parser.add_argument(
        "--allow-failed-gates",
        action="store_true",
        help="Exit 0 even if an ADR-0001 gate fails (for exploratory runs only).",
    )
    return parser.parse_args(argv)


def _records_from_split_manifest(
    manifest_path: Path, data_dir: Path, labels: tuple[str, ...]
) -> tuple[list[SampleRecord], list[SampleRecord], list[SampleRecord]]:
    payload = json.loads(manifest_path.read_text(encoding="utf-8"))
    label_to_idx = {name: idx for idx, name in enumerate(labels)}
    splits: dict[str, list[SampleRecord]] = {}
    for split_name in ("train", "val", "test"):
        items: list[SampleRecord] = []
        for entry in payload["splits"][split_name]:
            path = data_dir / entry["relpath"]
            if not path.is_file():
                raise FileNotFoundError(
                    f"Split manifest image '{path}' missing under '{data_dir}'."
                )
            label_name = str(entry["label"])
            items.append(
                SampleRecord(
                    path=path,
                    label_idx=label_to_idx[label_name],
                    label_name=label_name,
                    sha256=str(entry["sha256"]),
                )
            )
        splits[split_name] = items
    return splits["train"], splits["val"], splits["test"]


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    import onnxruntime as ort
    import torch
    import torch.nn as nn
    from torch.utils.data import DataLoader, Dataset
    from torchvision import transforms

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    random.seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    if device.type == "cpu":
        import os

        torch.set_num_threads(max(1, os.cpu_count() or 2))

    if args.split_manifest is not None:
        train_recs, val_recs, test_recs = _records_from_split_manifest(
            args.split_manifest, args.data_dir, PADDY_V1_LABELS
        )
    else:
        records = _discover_class_samples(args.data_dir, PADDY_V1_LABELS)
        train_recs, val_recs, test_recs = _stratified_split(records, seed=args.seed)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    split_manifest = {
        "seed": args.seed,
        "labels": list(PADDY_V1_LABELS),
        "counts": {"train": len(train_recs), "val": len(val_recs), "test": len(test_recs)},
        "splits": {
            name: [
                {
                    "relpath": str(r.path.relative_to(args.data_dir)),
                    "label": r.label_name,
                    "sha256": r.sha256,
                }
                for r in split
            ]
            for name, split in (("train", train_recs), ("val", val_recs), ("test", test_recs))
        },
    }
    split_manifest_path = args.output_dir / "split_manifest.json"
    split_manifest_path.write_text(json.dumps(split_manifest, indent=2) + "\n", encoding="utf-8")
    split_digest = hashlib.sha256(split_manifest_path.read_bytes()).hexdigest()[:12]

    if args.domain_generalization:
        train_tf = transforms.Compose(
            [
                transforms.RandomResizedCrop(INPUT_SIZE, scale=(0.45, 1.0), ratio=(0.75, 1.33)),
                transforms.RandomHorizontalFlip(p=0.5),
                transforms.RandomVerticalFlip(p=0.25),
                transforms.RandomRotation(25),
                transforms.ColorJitter(brightness=0.30, contrast=0.30, saturation=0.25, hue=0.06),
                transforms.RandomAutocontrast(p=0.25),
                transforms.RandomApply([transforms.GaussianBlur(3, sigma=(0.1, 1.2))], p=0.20),
                transforms.ToTensor(),
                transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
                transforms.RandomErasing(p=0.15, scale=(0.02, 0.12)),
            ]
        )
    else:
        train_tf = transforms.Compose(
            [
                transforms.RandomResizedCrop(INPUT_SIZE, scale=(0.8, 1.0)),
                transforms.RandomHorizontalFlip(),
                transforms.ColorJitter(brightness=0.15, contrast=0.15, saturation=0.1),
                transforms.ToTensor(),
                transforms.Normalize(IMAGENET_MEAN, IMAGENET_STD),
            ]
        )

    class _RecordDataset(Dataset[tuple[Any, int]]):
        def __init__(self, items: list[SampleRecord], train: bool) -> None:
            self.items = items
            self.train = train

        def __len__(self) -> int:
            return len(self.items)

        def __getitem__(self, index: int) -> tuple[Any, int]:
            rec = self.items[index]
            with Image.open(rec.path) as img:
                rgb = img.convert("RGB")
                if self.train:
                    tensor = train_tf(rgb)
                else:
                    arr = preprocess_rgb_nchw(
                        rgb, input_size=INPUT_SIZE, mean=IMAGENET_MEAN, std=IMAGENET_STD
                    )[0]
                    tensor = torch.from_numpy(arr)
            return tensor, rec.label_idx

    train_loader = DataLoader(
        _RecordDataset(train_recs, train=True),
        batch_size=args.batch_size,
        shuffle=True,
        num_workers=2,
    )
    val_loader = DataLoader(
        _RecordDataset(val_recs, train=False),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=2,
    )

    model = _build_backbone(args.backbone, len(PADDY_V1_LABELS)).to(device)
    if args.freeze_blocks > 0:
        for param in model.features[: args.freeze_blocks].parameters():
            param.requires_grad_(False)
    trainable_params = [param for param in model.parameters() if param.requires_grad]
    optimizer = torch.optim.AdamW(trainable_params, lr=args.lr, weight_decay=1e-4)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, args.epochs))
    if args.domain_generalization:
        class_counts = np.bincount(
            [r.label_idx for r in train_recs], minlength=len(PADDY_V1_LABELS)
        ).astype(np.float64)
        inv_sqrt = np.sqrt(len(train_recs) / (len(PADDY_V1_LABELS) * np.maximum(class_counts, 1.0)))
        inv_sqrt = inv_sqrt / inv_sqrt.mean()
        weight_tensor = torch.tensor(inv_sqrt, dtype=torch.float32, device=device)
        criterion = nn.CrossEntropyLoss(weight=weight_tensor, label_smoothing=0.05)
    else:
        criterion = nn.CrossEntropyLoss(label_smoothing=0.05)

    best_val_loss = float("inf")
    best_state: dict[str, Any] | None = None

    for epoch in range(1, args.epochs + 1):
        model.train()
        for images, targets in train_loader:
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(model(images.to(device)), targets.to(device))
            loss.backward()
            optimizer.step()
        scheduler.step()

        val_logits, val_targets = _collect_logits(model, val_loader, device)
        val_loss = float(
            nn.functional.cross_entropy(
                torch.from_numpy(val_logits), torch.from_numpy(val_targets)
            ).item()
        )
        val_acc = float(np.mean(np.argmax(val_logits, axis=1) == val_targets))
        print(f"epoch={epoch}/{args.epochs} val_nll={val_loss:.4f} val_acc={val_acc:.4f}")
        if val_loss < best_val_loss:
            best_val_loss = val_loss
            best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state is not None:
        model.load_state_dict(best_state)

    model.eval()

    # Collect raw logits & pooled penultimate embeddings strictly on train + val (no test/OOD peek)
    def _collect_logits_and_embeddings(
        loader: Any,
    ) -> tuple[np.ndarray[Any, Any], np.ndarray[Any, Any], np.ndarray[Any, Any]]:
        logits_parts: list[np.ndarray[Any, Any]] = []
        emb_parts: list[np.ndarray[Any, Any]] = []
        target_parts: list[np.ndarray[Any, Any]] = []
        with torch.no_grad():
            for images, targets in loader:
                x_dev = images.to(device)
                z = torch.flatten(model.avgpool(model.features(x_dev)), 1)
                lg = model.classifier(z)
                logits_parts.append(lg.cpu().numpy().astype(np.float64))
                emb_parts.append(z.cpu().numpy().astype(np.float64))
                target_parts.append(targets.numpy().astype(np.int64))
        return (
            np.concatenate(logits_parts, axis=0),
            np.concatenate(emb_parts, axis=0),
            np.concatenate(target_parts, axis=0),
        )

    train_eval_loader = DataLoader(
        _RecordDataset(train_recs, train=False),
        batch_size=args.batch_size,
        shuffle=False,
        num_workers=2,
    )
    _, train_emb, train_targets = _collect_logits_and_embeddings(train_eval_loader)
    val_logits_raw, val_emb, val_targets = _collect_logits_and_embeddings(val_loader)
    test_targets = np.array([r.label_idx for r in test_recs], dtype=np.int64)

    # Fit shrunk Ledoit-Wolf-style class-conditional Mahalanobis parameters strictly on train split
    n_classes = len(PADDY_V1_LABELS)
    d_dim = train_emb.shape[1]
    class_means = np.zeros((n_classes, d_dim), dtype=np.float64)
    centered = np.zeros_like(train_emb)
    for c in range(n_classes):
        mask = train_targets == c
        class_means[c] = train_emb[mask].mean(axis=0)
        centered[mask] = train_emb[mask] - class_means[c]

    cov = (centered.T @ centered) / max(1, len(train_emb) - n_classes)
    shrinkage = float(args.mahalanobis_shrinkage)
    avg_var = float(np.trace(cov) / d_dim)
    cov_reg = (1.0 - shrinkage) * cov + shrinkage * avg_var * np.eye(d_dim, dtype=np.float64)
    prec = np.linalg.inv(cov_reg)
    eigvals, eigvecs = np.linalg.eigh(prec)
    eigvals = np.clip(eigvals, 1e-8, None)
    chol_prec = (eigvecs * np.sqrt(eigvals)) @ eigvecs.T

    val_dists_per_class = [
        np.sqrt(np.clip(np.sum(((val_emb - class_means[c]) @ chol_prec) ** 2, axis=1), 1e-6, None))
        for c in range(n_classes)
    ]
    val_min_dists = np.min(np.stack(val_dists_per_class, axis=1), axis=1)
    q50, q_thr, q99 = np.percentile(val_min_dists, [50, float(args.mahalanobis_quantile), 99])
    dist_threshold = float(q_thr)
    dist_scale = float(max(0.5, 0.12 * (q99 - q50)))

    temperature = fit_temperature(val_logits_raw, val_targets)

    class _CalibratedOodWrapper(nn.Module):
        def __init__(
            self,
            inner: nn.Module,
            temp: float,
            means: np.ndarray[Any, Any],
            chol: np.ndarray[Any, Any],
            threshold: float,
            scale: float,
        ) -> None:
            super().__init__()
            self.features = inner.features
            self.avgpool = inner.avgpool
            self.classifier = inner.classifier
            self.register_buffer("inv_temp", torch.tensor(1.0 / temp, dtype=torch.float32))
            self.register_buffer("class_means", torch.tensor(means, dtype=torch.float32))
            self.register_buffer("chol_prec", torch.tensor(chol, dtype=torch.float32))
            self.register_buffer("dist_threshold", torch.tensor(threshold, dtype=torch.float32))
            self.register_buffer("dist_scale", torch.tensor(scale, dtype=torch.float32))

        def forward(self, x: torch.Tensor) -> torch.Tensor:
            z = torch.flatten(self.avgpool(self.features(x)), 1)
            raw_logits = self.classifier(z)
            diff = z.unsqueeze(1) - self.class_means.unsqueeze(0)
            proj = torch.matmul(diff, self.chol_prec)
            sq_dist = torch.sum(proj * proj, dim=-1)
            min_dist = torch.sqrt(
                torch.clamp(torch.min(sq_dist, dim=-1, keepdim=True).values, min=1e-6)
            )
            alpha = torch.sigmoid((self.dist_threshold - min_dist) / self.dist_scale)
            return (raw_logits * self.inv_temp) * alpha

    cpu_calibrated = _CalibratedOodWrapper(
        model.to("cpu").eval(),
        temperature,
        class_means,
        chol_prec,
        dist_threshold,
        dist_scale,
    ).eval()
    onnx_filename = str(args.onnx_filename)
    onnx_path = args.output_dir / onnx_filename
    dummy = torch.zeros((1, 3, INPUT_SIZE, INPUT_SIZE), dtype=torch.float32)
    torch.onnx.export(
        cpu_calibrated,
        (dummy,),
        str(onnx_path),
        input_names=["pixel_values"],
        output_names=["logits"],
        opset_version=17,
        do_constant_folding=True,
        dynamo=False,
    )

    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    input_name = session.get_inputs()[0].name

    # Score full validation, test, and OOD splits directly through ONNX Runtime
    def _score_onnx_paths(paths: list[Path]) -> np.ndarray[Any, Any]:
        rows: list[np.ndarray[Any, Any]] = []
        for path in paths:
            with Image.open(path) as img:
                arr = preprocess_rgb_nchw(
                    img, input_size=INPUT_SIZE, mean=IMAGENET_MEAN, std=IMAGENET_STD
                )
            rows.append(np.asarray(session.run(None, {input_name: arr})[0], dtype=np.float64))
        return np.concatenate(rows, axis=0)

    val_logits = _score_onnx_paths([r.path for r in val_recs])
    test_logits = _score_onnx_paths([r.path for r in test_recs])
    ood_logits: np.ndarray[Any, Any] | None = None
    if args.ood_dir is not None and args.ood_dir.is_dir():
        ood_paths = sorted(
            p
            for p in args.ood_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS
        )
        if ood_paths:
            ood_logits = _score_onnx_paths(ood_paths)

    parity_samples = test_recs[: min(32, len(test_recs))]
    max_diff = 0.0
    latencies_ms: list[float] = []
    with torch.no_grad():
        for rec in parity_samples:
            with Image.open(rec.path) as img:
                arr = preprocess_rgb_nchw(
                    img, input_size=INPUT_SIZE, mean=IMAGENET_MEAN, std=IMAGENET_STD
                )
            ref = cpu_calibrated(torch.from_numpy(arr)).numpy()
            started = time.perf_counter()
            cand = np.asarray(session.run(None, {input_name: arr})[0], dtype=np.float64)
            latencies_ms.append((time.perf_counter() - started) * 1000.0)
            diff = verify_logits_parity(ref[0], cand[0], atol=1e-3)
            max_diff = max(max_diff, diff)

    p95_latency_ms = float(np.percentile(latencies_ms, 95))
    gate_report = evaluate_paddy_gates(
        val_logits=val_logits,
        val_targets=val_targets,
        test_logits=test_logits,
        test_targets=test_targets,
        ood_logits=ood_logits,
        parity_max_abs_diff=max_diff,
        p95_latency_ms=p95_latency_ms,
        policy=SelectionPolicy(),
    )

    gate_report_path = args.output_dir / "gate_report.json"
    gate_report_path.write_text(
        json.dumps(gate_report.to_dict(), indent=2) + "\n", encoding="utf-8"
    )

    onnx_sha256 = compute_file_sha256(onnx_path)
    manifest_payload = {
        "model_id": f"leafsentry/paddy-{args.backbone}",
        "revision": onnx_sha256[:40],
        "labels": list(PADDY_V1_LABELS),
        "onnx_filename": onnx_filename,
        "sha256": onnx_sha256,
        "input_size": INPUT_SIZE,
        "mean": list(IMAGENET_MEAN),
        "std": list(IMAGENET_STD),
        "scope_note": (
            f"{PADDY_SCOPE_NOTE} Split digest: {split_digest}; "
            "includes train-fitted Mahalanobis OOD attenuation."
        ),
    }
    manifest_path = args.output_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest_payload, indent=2) + "\n", encoding="utf-8")
    # Self-verify manifest parses cleanly with LeafSentry's production loader.
    OnnxArtifactManifest.from_file(manifest_path)

    print(json.dumps(gate_report.to_dict(), indent=2))
    if not gate_report.passed and not args.allow_failed_gates:
        print(f"ADR-0001 gate check FAILED: {gate_report.failed_gates}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
