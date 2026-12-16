# Indonesian Field Validation Protocol (LeafSentry AI)

## Why this protocol exists

LeafSentry's two active visual triage models were evaluated on public upstream benchmarks:

- **Common bean (`crop=bean`)**: `AI-Lab-Makerere/beans` (Uganda, `n = 128`, `96.875%` top-1).
- **Rice / Padi sawah (`crop=paddy`)**: `Paddy Doctor` (Tamil Nadu, India, `n = 999`, `98.11%` selective accuracy at `95.10%` coverage; `96.88%` cross-crop OOD rejection on beans).

Neither benchmark proves accuracy under Indonesian farm lighting, cultivar mix (e.g., IR64, Ciherang, Inpari 32), smartphone cameras, or local out-of-distribution plants. Before describing LeafSentry as field-validated in Indonesia, every candidate release must be audited on an independent Indonesian field set under this protocol.

## Collection rules (zero-leakage)

1. **Sample size**: minimum **36 in-distribution photos** (at least 6 per active paddy class: `bacterial_leaf_blight`, `blast`, `brown_spot`, `downy_mildew`, `normal`, `tungro`) plus at least **20 Indonesian non-target OOD photos** (e.g., cabai, jagung, tomat, gulma sawah, tanah/air, foto kabur).
2. **Capture realism**: smartphone rear cameras in natural field light; no studio backdrops, no cherry-picking after inference.
3. **Label provenance**: ground-truth labels confirmed by an agronomist / PPL (Penyuluh Pertanian Lapangan) or verified plant pathology reference before running evaluation.
4. **Strict held-out discipline**: never fine-tune weights, temperature, or Mahalanobis thresholds on this folder. If threshold retuning is ever required, split out a separate calibration subset and collect fresh held-out field photos.

## Directory layout

```text
field-validation-id/
  in_distribution/
    bacterial_leaf_blight/
    blast/
    brown_spot/
    downy_mildew/
    normal/
    tungro/
  ood_indonesia/
    cabai_01.jpg
    jagung_01.jpg
    ...
```

## Running the end-to-end field audit

Evaluate through the real HTTP boundary (so pre-inference quality gates, EXIF orientation, calibration, and abstention policy are all measured end-to-end):

```bash
uv run python scripts/evaluate_field_set.py \
  --crop paddy \
  --in-dist-dir /path/to/field-validation-id/in_distribution \
  --ood-dir /path/to/field-validation-id/ood_indonesia \
  --api-url https://leafsentry.syd.my.id \
  --output docs/evaluation/indonesia-paddy-field-report.json
```

For offline local ONNX evaluation with SHA-256 zero-leakage verification against a training `split_manifest.json`:

```bash
uv run --extra ml python scripts/evaluate_field_set.py \
  --crop paddy \
  --onnx-manifest /path/to/paddy-artifact/manifest.json \
  --train-split-manifest /path/to/split_manifest.json \
  --in-dist-dir /path/to/field-validation-id/in_distribution \
  --ood-dir /path/to/field-validation-id/ood_indonesia \
  --output docs/evaluation/indonesia-paddy-field-report.json
```

## Calibration-split domain-shift retuning (zero-leakage)

When real Indonesian field photos are collected and threshold/temperature retuning is needed under Rule 4, use `scripts/calibrate_field_shift.py`. It enforces the dataset manifest audit (minimum counts, SHA-256 deduplication, train-split leakage check, farmer GPS-EXIF detection), performs a deterministic stratified calibration vs untouched held-out test split, fits scalar temperature and `(min_confidence, min_margin)` strictly on the calibration subset, and exits non-zero (`2`) unless every held-out gate passes:

```bash
uv run --extra ml python scripts/calibrate_field_shift.py \
  --crop paddy \
  --onnx-manifest /path/to/paddy-artifact/manifest.json \
  --train-split-manifest /path/to/split_manifest.json \
  --in-dist-dir /path/to/field-validation-id/in_distribution \
  --ood-dir /path/to/field-validation-id/ood_indonesia \
  --output docs/evaluation/indonesia-paddy-calibration-report.json
```

## Indonesian field readiness gates

A model revision may only be labeled **Indonesian field-audited** if it passes all four gates on the held-out Indonesian set:

| Gate | Requirement | Rationale |
| --- | --- | --- |
| End-to-end quality pass rate | `>= 80%` on well-framed field photos | Ensures brightness/contrast/blur thresholds do not over-reject normal tropical daylight phone photos |
| Selective accepted accuracy | `>= 90.0%` overall | Keeps wrong disease calls rare when the system chooses to accept |
| Accepted coverage | `>= 75.0%` of quality-passing photos | Prevents trivial safety via blanket abstention |
| Indonesian OOD rejection | `>= 90.0%` abstained on non-target local plants | Prevents confident misdiagnosis when a farmer points the camera at cabai/jagung/weeds |
