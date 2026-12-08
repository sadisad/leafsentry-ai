# Reproduced evaluation evidence

LeafSentry ships two independent held-out benchmark evaluations — one for the pinned common-bean ViT (`crop=bean`) and one for the calibrated rice/paddy ONNX model with in-graph Mahalanobis OOD attenuation (`crop=paddy`, ADR-0001) — plus a zero-leakage CLI protocol for future Indonesian field validation.

## 1. Rice / Padi sawah ONNX + Mahalanobis OOD gate (`crop=paddy`)

[Full gate report](paddy-v1-gate-report.json) for `leafsentry/paddy-mobilenet_v3_large` (`revision: paddy-v1-38d4e2ce23fc`, `paddy_v1.onnx` SHA-256 `a3388fddaedc97161d457a8a3f9c20b5787429e3c705da6e3540afda8ba7e5d0`). Trained on the 6-class subset of Paddy Doctor (`huggingface:anthony2261/paddy-disease-classification@774edfc6...`, CC BY 4.0) with train-only Ledoit-Wolf Mahalanobis centroids/precision (`threshold = 36.4299`, `scale = 1.3769`) and validation-only temperature scaling (`T = 0.639452`) baked directly into the ONNX graph.

### ADR-0001 release gate summary (direct ONNX `T = 1.0`)

| Gate / Metric | ADR-0001 threshold | Observed result | Status |
|---|---:|---:|---|
| Held-out paddy test images (6 classes) | — | `999` | Verified |
| Raw top-1 accuracy | — | `96.897%` (`968 / 999`) | — |
| Accepted-set selective accuracy | `>= 95.0%` | **`98.105%`** (`932 / 950`) | Pass |
| Score-policy coverage (`conf >= 0.75`, `margin >= 0.20`) | — | `95.095%` (`49` abstained) | — |
| Accepted-set risk | — | `1.895%` | — |
| Top-label ECE / Brier / NLL | — | `0.016176` / `0.058580` / `0.145382` | — |
| Cross-crop OOD rejection (`128` Makerere bean images) | `>= 95.0%` | **`96.875%`** (`124 / 128`) | Pass |
| PyTorch vs. ONNX max absolute logit diff | `<= 1e-4` | **`1.958e-5`** | Pass |
| CPU latency (median / P95) | `P95 <= 400 ms` | **`15.14 ms` / `33.61 ms`** | Pass |

### Per-class held-out paddy breakdown (`999` images)

| Class | Test `n` | Top-1 correct | Accepted `n` | Accepted correct | Accepted acc. |
|---|---:|---:|---:|---:|---:|
| `bacterial_leaf_blight` | 72 | 69 | 69 | 68 | 98.55% |
| `blast` | 261 | 254 | 251 | 246 | 98.01% |
| `brown_spot` | 145 | 139 | 138 | 133 | 96.38% |
| `downy_mildew` | 93 | 87 | 83 | 79 | 95.18% |
| `normal` | 265 | 263 | 259 | 258 | 99.61% |
| `tungro` | 163 | 156 | 150 | 148 | 98.67% |

Scope boundary: Paddy Doctor imagery originates from Tamil Nadu, India. Passing ADR-0001 proves benchmark accuracy and cross-crop bean OOD rejection, **not** Indonesian field performance.

## 2. Common bean pinned ViT (`crop=bean`)

[Full report](test-split-report.json), including all 128 sample predictions, confusion matrix, and threshold sweep. Dataset and archive identities are pinned and checksum-verified (`AI-Lab-Makerere/beans@27aa014c`, test ZIP SHA-256 `ca67b15d...`). Runtime: Python 3.12.3, torch 2.13.0+cpu, torchvision 0.28.0+cpu, Transformers 5.10.1; CPU.

| Metric | Observed result |
|---|---:|
| Samples | 128 |
| Top-1 accuracy | 96.875% |
| Macro-F1 | 0.969121 |
| Negative log likelihood | 0.131531 |
| Multiclass Brier | 0.050559 |
| Top-label ECE (10 equal-width bins) | 0.054865 |
| Accepted at confidence 0.75 / margin 0.20 | 127 / 128 |
| Score-policy coverage | 99.219% |
| Accepted-set accuracy | 97.638% |
| Accepted-set risk | 2.362% |

This run measures the unmodified pretrained bean ViT and score policy on the upstream Beans test split. It bypasses service image-quality gates, uses temperature `1.0` (uncalibrated), has no trained OOD detector, and does not measure end-to-end service coverage.

### Bean failure analysis

The bean model made 4 top-1 errors. The default policy abstained on one of them and still accepted three incorrect outputs. Abstention is not a safety guarantee.

| Dataset filename | Target | Top-1 output | Score-policy decision |
|---|---|---|---|
| `angular_leaf_spot_test.14.jpg` | angular_leaf_spot | bean_rust | accepted |
| `angular_leaf_spot_test.36.jpg` | angular_leaf_spot | bean_rust | accepted |
| `angular_leaf_spot_test.42.jpg` | angular_leaf_spot | bean_rust | accepted |
| `healthy_test.35.jpg` | healthy | bean_rust | abstained |

### Coverage versus risk (bean sweep)

At confidence `0.80` (margin `0.20`), coverage is `98.438%` and selective risk `1.587%`. At confidence `0.90`, coverage is `92.188%` and risk `1.695%`. At confidence `0.95`, coverage drops to `28.906%` with zero observed errors in that small accepted subset. This sweep is descriptive only; zero errors in a small subset is not evidence of zero population risk.

## 3. Independent external-domain field & tropical OOD stress test (`crop=paddy`)

[Full stress-test report](external-domain-field-audit.json) run end-to-end against the live production Docker HTTP API (`POST /v1/predictions?crop=paddy`, commit `921d42c`) via `scripts/evaluate_field_set.py` using **210 unseen CC-BY-4.0 field photos** with zero overlap against Tamil Nadu Paddy Doctor or Makerere Beans:

- **External-domain field rice (`120` images):** deterministic 30/class sample from Bangladesh Aman 2025 real field imagery (`Project-AgML/rice_leaf_disease_classification_bd@5c959470`, CC-BY-4.0) across the 4 shared classes (`bacterial_leaf_blight`, `blast`, `brown_spot`, `normal`).
- **Far-OOD unseen tropical crop (`50` images):** deterministic 10/class sample from raw chili leaves (`Project-AgML/COLD_chili_leaf_disease_classification@621010d7`, CC-BY-4.0) — a crop never seen during training or Mahalanobis threshold tuning.
- **Near-OOD unseen rice diseases (`40` images):** deterministic 20/class sample of two Bangladesh rice diseases excluded from LeafSentry's 6-class taxonomy (`leaf_scald` and `narrow_brown_spot`).

| Stress-test dimension | Protocol gate | Observed result | Status |
|---|---:|---:|---|
| Image-quality gate pass rate (`120` Bangladesh field photos) | `>= 80.0%` | **`98.33%`** (`118 / 120`, 2 blurry caught) | Pass |
| Far-OOD rejection on unseen **chili leaves** (`50` images) | `>= 90.0%` | **`98.00%`** (`49 / 50` abstained) | Pass |
| Near-OOD rejection on unseen rice diseases (`40` images) | `>= 90.0%` | `80.00%` (`narrow_brown_spot` **95.0%**, `leaf_scald` 65.0%) | Fail |
| Cross-country coverage on quality-passed Bangladesh rice | `>= 75.0%` | `44.07%` (`52` accepted, `66` defensively abstained) | Fail |
| Cross-country selective accuracy (`52` accepted predictions) | `>= 90.0%` | `78.85%` (`normal` **91.67%**, `blast` **90.91%**, `bacterial_leaf_blight` 75.00%, `brown_spot` 0/5) | Fail |
| End-to-end live HTTP latency (median / P95) | `P95 <= 400 ms` | **`15.49 ms` / `24.89 ms`** | Pass |

**Takeaway:** The in-graph Mahalanobis OOD gate generalizes strongly to an unseen tropical crop (`98.0%` chili rejection) and defensively abstains on `55.9%` of cross-country shifted paddy photos rather than guessing blindly, while holding `>90%` selective accuracy on accepted `blast` and `normal` leaves. However, cross-country domain shift sharply reduces coverage and breaks `brown_spot` (`0/5` accepted correct, `25/30` abstained) — empirically confirming why local Indonesian field data collection and domain fine-tuning are required before claiming field validity.

## 4. Indonesian field validation protocol (next gate)

[`INDONESIA_FIELD_PROTOCOL.md`](INDONESIA_FIELD_PROTOCOL.md) defines the zero-leakage collection and scoring checklist for real Indonesian smartphone photos (in-distribution paddy leaves plus local non-paddy distractors such as chili, maize, cassava, weeds, soil, and hand shots) using `scripts/evaluate_field_set.py` directly against the live HTTP inference boundary (exercising EXIF normalization, image-quality gating, and Mahalanobis OOD end-to-end).

## 5. Wiring smoke, synthetic fixture, and engineering checks

- **Three-sample wiring smoke ([`model-smoke.json`](model-smoke.json)):** proves real CPU model loading, preprocessing, label mapping, and score-policy wiring on three checksum-verified examples.
- **Synthetic metric fixture ([`example-report.json`](example-report.json)):** derived from `examples/predictions.example.jsonl` to validate metric semantics (not a model-performance result).
- **Engineering verification ([`local-verification.json`](local-verification.json), [`browser-qa.json`](browser-qa.json), [`upstream-advisory-audit.json`](upstream-advisory-audit.json)):** records local test matrix, real-model browser QA, and fail-closed CPU-wheel advisory audits with zero skipped packages. Live CI status is shown on the repository Actions badge.

## Reproduce

- Bean smoke & benchmark: `make model-smoke` and `make benchmark` (see root `README.md`).
- Paddy ONNX training, calibration, Mahalanobis OOD fit, and ADR-0001 gate check: `scripts/train_export_paddy_onnx.py` and `notebooks/paddy_onnx_kaggle_colab.ipynb`.
- End-to-end Indonesian field audit against live HTTP API: `uv run python scripts/evaluate_field_set.py --manifest <field.csv> --base-url https://leafsentry.syd.my.id --crop paddy`.
