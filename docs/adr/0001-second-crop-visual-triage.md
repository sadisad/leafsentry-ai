# ADR-0001: Selecting Paddy (Rice, *Oryza sativa*) as LeafSentry's Second Visual Triage Crop

- **Status:** Proposed (Ready for Milestone Implementation)
- **Date:** 2026-12-08
- **Author:** Irsyad Dzulfikar
- **Applies to:** `sadisad/leafsentry-ai` (`/v1/predict`, `/v1/suitability`)

## Context

LeafSentry currently combines two capabilities for Indonesian family farms:

1. **Visual leaf triage (`POST /v1/predict`)**: calibrated ViT classification (`angular_leaf_spot`, `bean_rust`, `healthy`) for common bean (*Phaseolus vulgaris* / *buncis*), gated by image-quality checks and selective abstention (`confidence >= 0.75`, `margin >= 0.20`).
2. **Location-based crop suitability (`POST /v1/suitability`)**: deterministic agro-climatic screening across 10 curated Indonesian smallholder crops with TTL-cached Open-Meteo elevation and 14-day rainfall lookup.

Only `buncis` currently sets `leafsentry_triage_supported: true`. To expand visual triage meaningfully for Indonesian family farmers without compromising LeafSentry's license clarity, fail-closed calibration standards, or `1.5 GB` CPU container memory budget, we evaluated the two highest-priority candidate crops: **Paddy / Rice (`padi_sawah`)** and **Chili (`cabai`)**.

## Dataset & License Evaluation

| Criterion | Candidate A: Paddy (*Oryza sativa*) — **Paddy Doctor** | Candidate B: Chili (*Capsicum annuum*) — Mendeley / Kaggle |
| --- | --- | --- |
| Primary dataset | Paddy Doctor (`github.com/paddydoc/paddydoc.github.io`, ACM CODS-COMAD 2023 DOI `10.1145/3570991.3570994`, IEEE DataPort & Kaggle 10,407-image subset) | Mendeley Bangladesh Smartphone Chili (`wzc6r6w5w5`) / Mendeley India Chili (`10.17632/tf9dtfz9m6.3`) |
| Scale & capture domain | **16,225 RGB real-field smartphone images** (480x640, downscaled from 1080x1440) collected in working paddy fields and annotated with agricultural officers; Kaggle subset has 10,407 train / 3,469 test | Smaller (~4–5 classes, ~1k–6k images across fragmented sources), inconsistent resolution and background curation |
| License clarity | **Apache-2.0** on code/benchmark repository; peer-reviewed public research provenance compatible with LeafSentry's Apache-2.0 posture (verify exact IEEE DataPort/Kaggle redistribution terms before mirroring any raw files) | `wzc6r6w5w5` is explicitly **non-commercial only**, creating license friction for Apache-2.0 commercial-friendly reuse |
| Indonesian agronomy alignment | Indonesia's #1 smallholder staple crop and already the #1 lowland crop (`padi_sawah`) in `/v1/suitability`. Classes directly map to major Indonesian rice threats: Bacterial Leaf Blight (*Hawar Daun Bakteri / kresek*), Blast (*Blas*), Brown Spot (*Bercak Coklat*), Tungro, Downy Mildew, Hispa, Healthy | High economic value in Indonesian midlands/lowlands, but lacks a single large, cleanly licensed, real-field benchmark dataset |

## Decision

Select **Paddy (`padi_sawah`) using the Paddy Doctor taxonomy** as LeafSentry's second visual triage crop, while deferring Chili (`cabai`) until an Apache/CC-BY real-field dataset is verified.

### Initial Production Class Scope (V1 Paddy Head)

Start with a focused, agronomically actionable 6-class subset (or full 10-class Kaggle split mapped with explicit "other/unknown" abstention) verified on held-out field splits:

- `normal` (Healthy / Sehat)
- `bacterial_leaf_blight` (Hawar Daun Bakteri / Kresek)
- `blast` (Blas Padi)
- `brown_spot` (Bercak Coklat)
- `tungro` (Virus Tungro)
- `downy_mildew` (Bulai / Downy Mildew)

*(Pest-damage classes such as `hispa` and `dead_heart` can be grouped or retained in the 10-class head if calibration stays well-behaved — final taxonomy must be frozen before training and pinned in a SHA-256 dataset manifest.)*

## API & Architecture Contract

1. **Backward-compatible routing**:
   - Keep `POST /v1/predict` defaulting to `crop="bean"` so all existing clients and portfolio demos continue working unchanged.
   - Support explicit query/form field `crop: Literal["bean", "paddy"] = "bean"` and expose `crop` + `model_revision` in the response payload.
   - Return `422 Unprocessable Entity` for unknown crop IDs (never silently fall back to the bean model on a paddy leaf).
2. **Memory budget (`<= 1.5 GB` container limit)**:
   - Do **not** hold two full FP32 PyTorch ViT models simultaneously in RAM.
   - Export both models to **ONNX Runtime** (FP32 verified parity first, optionally INT8 quantized only if max probability delta and selective risk pass the parity gate) and use MobileNetV3-Large / ConvNeXt-Tiny / ViT-Tiny (~15–110 MB ONNX) for the paddy model so dual-model resident RSS remains under `900 MB` with `LEAFSENTRY_PRELOAD_MODEL=1`.
3. **Suitability integration**:
   - Only flip `padi_sawah.leafsentry_triage_supported` from `false` to `true` **after** the paddy model passes every go/no-go gate below and is deployed behind `/health/ready`.

## Mandatory Go / No-Go Acceptance Gates

The paddy visual triage model MUST NOT be enabled in production until every gate is verified in CI and committed to `docs/evaluation/`:

1. **Provenance & offline integrity**:
   - Training/evaluation splits pinned by SHA-256 manifest; inference weights pinned to exact immutable commit SHA with `HF_HUB_OFFLINE=1` (or verified local ONNX SHA-256 digest).
2. **Calibration & selective risk**:
   - Temperature scaling fitted on validation split; reliability diagram / ECE and full `(confidence, margin)` threshold sweep recorded on a held-out test set.
   - Selective accuracy at production thresholds must meet or exceed `>= 95.0%` with explicit abstention coverage reported honestly (no cherry-picking).
3. **Cross-crop / out-of-distribution rejection**:
   - Sending bean leaves, chili leaves, or non-leaf natural images to `crop=paddy` must trigger `quality_rejected` or `abstained` (never high-confidence false-positive disease labels).
4. **Dual-runtime parity & latency**:
   - PyTorch vs ONNX Runtime top-1 agreement `100%` (or documented delta `<= 1e-4` max probability difference) on the pinned test manifest, with warm CPU P95 latency `<= 400 ms` on the production VPS.
5. **Honest geographic scope disclaimer**:
   - Paddy Doctor was collected in Tamil Nadu, India. Until an Indonesian farmer-field validation set (e.g., West Java / Central Java paddy varieties under local smartphone lighting) is collected and scored, API responses and UI copy MUST explicitly label results as **model-level screening evidence from non-Indonesian training data, not Indonesia field-validated diagnosis**.

## Consequences

- **Positive:** Doubles LeafSentry's real smallholder relevance (covering both highland *buncis* and lowland *padi sawah*), preserves Apache-2.0 cleanliness, and establishes a reusable multi-crop ONNX architecture for future crops.
- **Trade-offs:** Requires careful ONNX memory budgeting and cross-crop OOD testing so adding a second model never degrades cold-start readiness or causes false positives when farmers photograph unsupported leaves.
