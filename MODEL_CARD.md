# LeafSentry model and system card

## Intended use

A portfolio and engineering reference for CPU image inference, input validation, selective prediction, out-of-distribution (OOD) abstention, and Indonesian agro-climatic crop-suitability screening. Intended users are engineers evaluating the API and system design, plus field-audit workflows collecting held-out local imagery. It is not a certified agronomic diagnostic tool or treatment recommender.

Educational decision-support demo; this is not a field-validated diagnosis.

## Model and data provenance

| Crop (`crop=`) | Artifact | Immutable identity | Declared license |
|---|---|---|---|
| `bean` (Common bean, 3 classes) | Model | `nateraw/vit-base-beans` at `41f85ace09a4613c2c65495b3b8465c4ceee1d00` | Apache-2.0 |
| `bean` | Dataset | `AI-Lab-Makerere/beans` at `27aa014ce09b193e1a6f58112d4a66e0eddb69c5` (test ZIP SHA-256 `ca67b15d960d1e2fd9d23fd8498ce86818ead90755c630a43baf19ec4af09312`) | MIT |
| `paddy` (Rice / Padi sawah, 6 classes) | Model | `leafsentry/paddy-mobilenet_v3_large` at `paddy-v1-38d4e2ce23fc` (`paddy_v1.onnx` SHA-256 `a3388fddaedc97161d457a8a3f9c20b5787429e3c705da6e3540afda8ba7e5d0`) | Apache-2.0 (code & export) |
| `paddy` | Dataset | `anthony2261/paddy-disease-classification` at `774edfc6bf92e9ca0ad29aeb5c1eccf4e9968182` (6-class subset of Paddy Doctor) | CC BY 4.0 |
| `paddy` | Cross-crop OOD split | `AI-Lab-Makerere/beans` held-out test split (128 images) | MIT |

Sources: [pinned bean model card](https://huggingface.co/nateraw/vit-base-beans/blob/41f85ace09a4613c2c65495b3b8465c4ceee1d00/README.md), [pinned beans dataset card](https://huggingface.co/datasets/AI-Lab-Makerere/beans/blob/27aa014ce09b193e1a6f58112d4a66e0eddb69c5/README.md), [ADR-0001 multi-crop design](docs/adr/0001-second-crop-visual-triage.md), and [paddy gate report](docs/evaluation/paddy-v1-gate-report.json).

- **Common bean (`crop=bean`):** 1,034 training, 133 validation, and 128 test images across 3 classes (`angular_leaf_spot`, `bean_rust`, `healthy`). The upstream ViT is served unmodified; reproduced metrics (`96.875%` top-1, `97.638%` accepted accuracy at `99.219%` coverage) reflect the pinned runtime/preprocessing rather than a claimed improvement over the upstream card (`94.53125%`).
- **Rice / Padi sawah (`crop=paddy`):** fine-tuned `mobilenet_v3_large` exported to ONNX across 6 ADR-0001 classes (`bacterial_leaf_blight`, `blast`, `brown_spot`, `downy_mildew`, `normal`, `tungro`) with SHA-256 constant-time manifest verification, validation-fitted temperature scaling (`T = 0.639452`), and a train-fitted Ledoit-Wolf Mahalanobis OOD gate baked directly inside the ONNX graph (`threshold = 36.4299`, `scale = 1.3769`).

## Inference and decision policy

The input guard checks encoded size (`<= 5 MB`), supported MIME/format agreement, complete decode, dimensions, pixel count, and brightness/contrast/sharpness heuristics. EXIF orientation is normalized before RGB conversion. Poor image quality returns an immediate abstention without invoking either model.

- **Common bean (`crop=bean`):** loads the pinned HuggingFace processor (`use_fast=False`, `trust_remote_code=False`) and ViT model. Temperature defaults to `1.0` (uncalibrated); no trained OOD detector is attached to the bean ViT.
- **Rice / Padi sawah (`crop=paddy`):** loads a SHA-256-verified ONNX Runtime session (`OnnxArtifactManifest.from_file()`). Because calibration and Mahalanobis OOD attenuation are baked into the ONNX graph, far-from-cluster inputs (such as wrong-plant images) collapse smoothly toward uniform logits and abstain under the standard score policy without crop-specific runtime branching.
- **Fail-closed crop registry:** any unconfigured or planned crop returns `HTTP 503 (crop_model_unavailable)` rather than silently falling back to another crop's model.
- **Indonesian crop suitability (`POST /v1/suitability`):** deterministic agro-climatic screening for 10 smallholder crops using coordinates plus optional TTL-cached Open-Meteo elevation and 14-day rainfall lookup; abstains fail-closed outside Indonesia or above `2,600 m`.

Default score policy: `confidence >= 0.75` and `margin >= 0.20`. Both must pass.

## Evaluation boundaries

[Evidence](docs/evaluation/README.md) records both held-out benchmark evaluations:

- **Bean (`docs/evaluation/test-split-report.json`):** 128 held-out Makerere bean images (`96.875%` top-1, `97.638%` accepted accuracy at `99.219%` coverage, `2.362%` selective risk). Bypasses the HTTP image-quality guard and uses uncalibrated `T = 1.0`.
- **Paddy (`docs/evaluation/paddy-v1-gate-report.json`):** 999 held-out Paddy Doctor test images (`96.90%` top-1, `98.11%` accepted accuracy at `95.10%` coverage, `1.89%` selective risk, `0.016` ECE) plus 128 cross-crop bean OOD images (`96.88%` rejected cleanly as abstained), PyTorch-vs-ONNX max abs logit diff `1.96e-5`, and CPU latency `15.14 ms` median / `33.61 ms` P95.

**Important scope distinction:** Paddy Doctor imagery comes from Tamil Nadu, India, and Makerere Beans imagery comes from Uganda. Neither dataset proves field generalization on Indonesian paddy plots, Indonesian chili/maize OOD distractors, or diverse smallholder phone cameras. Before claiming Indonesian field validity, run the zero-leakage end-to-end HTTP field-audit CLI documented in [`docs/evaluation/INDONESIA_FIELD_PROTOCOL.md`](docs/evaluation/INDONESIA_FIELD_PROTOCOL.md).

## Failure costs and responsible use

A confident false healthy prediction could delay crop intervention; a false disease prediction could prompt unnecessary spraying. The service therefore avoids pesticide/treatment prescriptions and exposes uncertainty, thresholds, crop scope, and limitations transparently in both English and Bahasa Indonesia (`?lang=en` / `?lang=id`). Abstention reduces forced predictions but does not guarantee agronomic safety. Always consult local agricultural extension officers (*PPL / penyuluh pertanian*) for field decisions.
