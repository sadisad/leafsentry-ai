# LeafSentry Paddy v2 — Cross-Country Domain-Generalization & OOD Ablation

- **Date:** 2026-12-09
- **Control (v1 Baseline):** `leafsentry/paddy-mobilenet_v3_large` (`paddy_v1.onnx`, SHA-256 `a3388fddaedc…`, retained as atomic rollback backup)
- **Active Production (v2 Domain-Gen):** `leafsentry/paddy-mobilenet_v3_large` (`paddy_v2.onnx`, SHA-256 `f7b354b5a6e7…`, promoted live on `https://leafsentry.syd.my.id` on 2026-12-09)
- **Zero-Leakage Protocol:** Both models were trained, temperature-scaled, and Mahalanobis-calibrated **strictly** on the exact same pinned Tamil Nadu Paddy Doctor SHA-256 split (`train`/`val`/`test`, 6,654 images across 6 classes, `anthony2261/paddy-disease-classification@774edfc6`). The 210 external-domain images (160 Bangladesh Aman 2025 + 50 Tropical Chili) were **100% held-out test-only**.

## 1. Stage A Root-Cause Diagnosis of v1 (`a3388fdd`)

Before training v2, we tapped `paddy_v1.onnx` to separate raw classifier errors from the in-graph Mahalanobis OOD gate on the 120 shared Bangladesh Aman 2025 rice images:

- **Without Mahalanobis OOD attenuation** (raw classifier + temperature scaling `T=0.639` + `SelectionPolicy`): `81/120` accepted (`67.5%` coverage), selective accuracy **collapsed to `69.14%` (56/81)**.
- **With Mahalanobis OOD attenuation** (v1 production): `52/118` quality-passed accepted (`44.07%` coverage), selective accuracy **rose +9.71 pp to `78.85%` (41/52)**, while far-OOD median Mahalanobis distance stayed cleanly separated (`bd_normal p50=26.8` vs `far_chili p50=47.0` and `far_beans p50=47.3`).
- **True root cause — majority-class `blast` collapse under shift:** In Paddy Doctor, `blast` has 3.6× more images than `bacterial_leaf_blight` and 1.8× more than `brown_spot`. Combined with unweighted cross-entropy and mild v1 augmentation (`scale=(0.8, 1.0)`, `ColorJitter(0.15)`), **22/30 `brown_spot`** and **12/30 `bacterial_leaf_blight`** Bangladesh photos collapsed into `blast` in the raw confusion matrix.

## 2. v2 Intervention (`scripts/train_export_paddy_onnx.py`)

Reproducible CLI recipe on the exact v1 `split_manifest.json`:

```bash
uv run --extra ml python scripts/train_export_paddy_onnx.py \
  --data-dir <paddy_data> --ood-dir <beans_ood> \
  --split-manifest <v1_split_manifest.json> \
  --backbone mobilenet_v3_large --epochs 6 --batch-size 64 --lr 6e-4 \
  --freeze-blocks 11 --domain-generalization --mahalanobis-shrinkage 0.25 \
  --onnx-filename paddy_v2.onnx --revision paddy-v2-dg --output-dir <out>
```

1. **Domain-generalization augmentation:** `RandomResizedCrop(scale=(0.45, 1.0))`, horizontal & vertical flips, `RandomRotation(25)`, `ColorJitter(0.30, 0.30, 0.25, hue=0.06)`, `RandomAutocontrast(0.25)`, `GaussianBlur(p=0.20)`, and `RandomErasing(p=0.15)`.
2. **Inverse-sqrt class-balanced cross-entropy** (`weight_c = sqrt(N / (K * n_c))`, normalized to mean 1.0) with `label_smoothing=0.05`.
3. **Regularized fine-tuning (`--freeze-blocks 11`)** keeping ImageNet low-level edge/color filters frozen while training 96% of MobileNetV3-Large parameters (`5.29M / 5.48M`).
4. **Stronger covariance shrinkage (`0.25` vs `0.15`)** fitted strictly on Tamil Nadu `train`/`val`.

## 3. Side-by-Side Controlled Ablation Results

| Benchmark & Metric | v1 Production (`a3388fdd`) | v2 Domain-Gen (`f7b354b5`) | Delta |
| --- | ---: | ---: | ---: |
| **ADR-0001 Gates (4/4)** | PASS | **PASS** | — |
| Tamil Nadu Held-out Top-1 (999) | **96.90%** | 93.79% | -3.11 pp |
| Tamil Nadu Selective Acc (999) | **98.12%** @ 95.90% cov | 97.13% @ 90.69% cov | -0.99 pp |
| Tamil Nadu ECE (calibrated) | 0.0158 | 0.0163 | +0.0005 |
| CPU P95 Inference Latency | 33.61 ms | **15.65 ms** | -17.96 ms |
| **Makerere Bean Far-OOD Rejection (128)** | 96.09% (123/128) | **100.00% (128/128)** | **+3.91 pp** |
| **Bangladesh Aman 2025 Selective Acc (118)** | 78.85% (41/52) | **92.86% (39/42)** | **+14.01 pp** |
| **Bangladesh Accepted Error Rate (Risk)** | 21.15% (11 errors) | **7.14% (3 errors)** | **-66% risk** |
| Bangladesh Aman 2025 Coverage | **44.07%** (52/118) | 35.59% (42/118) | -8.48 pp |
| Bangladesh `brown_spot` Raw Top-1 | 6.67% (2/30; 22→`blast`) | **16.67% (5/30; 8→`blast`)** | **2.5× lift** |
| Bangladesh `brown_spot` Confident Errors | 5 wrong (0/5) | **1 wrong (0/1)** | **-80% errors** |
| Bangladesh `bacterial_leaf_blight` Raw Top-1 | 34.48% (10/29) | **44.83% (13/29)** | **+10.35 pp** |
| Bangladesh `bacterial_leaf_blight` Sel Acc | 75.00% (9/12) | **80.00% (8/10)** | **+5.00 pp** |
| Bangladesh `normal` Sel Acc | 91.67% (22/24) | **100.00% (25/25)** | **+8.33 pp** |
| Bangladesh `blast` Sel Acc | 90.91% (10/11) | **100.00% (6/6)** | **+9.09 pp** |
| **Bangladesh Unseen Near-OOD Rejection (40)** | 80.00% (32/40; `leaf_scald` 65%) | **97.50% (39/40; `leaf_scald` 95%, `narrow_brown_spot` 100%)** | **+17.50 pp** |
| **Tropical Chili Far-OOD Rejection (50)** | 98.00% (49/50) | **100.00% (50/50)** | **+2.00 pp** |

## 4. Honest Scientific Conclusions & Deployment Decision

1. **Massive safety win under real cross-country shift:** Without touching a single Bangladesh or Chili image during training or calibration, v2 cut accepted diagnostic errors on unseen Bangladesh rice by **66%** (`21.15% → 7.14%` risk, `92.86%` selective accuracy), raised unseen rice near-OOD rejection from `80.0% → 97.5%`, and reached **100.0% far-OOD rejection** on both Makerere Beans (`128/128`) and Tropical Chili (`50/50`).
2. **Clear boundary of single-region augmentation:** Augmentation + class balancing broke `blast` collapse (`brown_spot → blast` dropped from `22/30` to `8/30`), yet raw `brown_spot` recall on Bangladesh only rose `6.67% → 16.67%` and cross-country coverage traded down `44.07% → 35.59%`. Raising cross-country recall **and** coverage simultaneously requires **multi-region training data (e.g., Indonesian/Southeast Asian paddy field photos)** — augmentation alone is a safety improver, not a substitute for local field data.
3. **Production status:** Because v2 introduces an explicit operating-point trade-off (**higher cross-country safety & 100% OOD rejection** vs **-3.11 pp in-domain Tamil Nadu top-1 and -8.48 pp Bangladesh coverage**), promotion was gated on explicit operator approval and executed on 2026-12-09 (`paddy_v2.onnx`, revision `f7b354b5`, now active on `https://leafsentry.syd.my.id`), with an atomic backup of `paddy_v1.onnx` (`a3388fdd`) preserved on disk for instant rollback.
