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

## Indonesian field readiness gates

A model revision may only be labeled **Indonesian field-audited** if it passes all four gates on the held-out Indonesian set:

| Gate | Requirement | Rationale |
| --- | --- | --- |
| End-to-end quality pass rate | `>= 80%` on well-framed field photos | Ensures brightness/contrast/blur thresholds do not over-reject normal tropical daylight phone photos |
| Selective accepted accuracy | `>= 90.0%` overall | Keeps wrong disease calls rare when the system chooses to accept |
| Accepted coverage | `>= 75.0%` of quality-passing photos | Prevents trivial safety via blanket abstention |
| Indonesian OOD rejection | `>= 90.0%` abstained on non-target local plants | Prevents confident misdiagnosis when a farmer points the camera at cabai/jagung/weeds |
