# Engineering case study

## Problem and scope

A classifier can always emit a label, even when an uploaded image is corrupted, blurred, dark, ambiguous, or shows the wrong plant species entirely. LeafSentry focuses on the decision and operational boundary around vision models: what to accept, when to abstain, how to verify artifacts fail-closed, and how to separate benchmark evidence from field claims.

Production scope covers two visual leaf-triage crops (`bean` with 3 classes and `paddy` / rice with 6 classes under [ADR-0001](adr/0001-second-crop-visual-triage.md)), paired with deterministic Indonesian smallholder crop-suitability screening (`POST /v1/suitability` with TTL-cached Open-Meteo elevation and 14-day rainfall lookup) and a bilingual English / Bahasa Indonesia field workbench with direct mobile rear-camera capture.

## Implemented decisions

1. **Stateless modular monolith with fail-closed crop registry.**
   Image safety, predictor backends, calibration/OOD gating, suitability scoring, and HTTP delivery are decoupled behind protocols. Deterministic tests run without weights, while production mounts verified artifacts. Any crop without a configured, checksum-verified backend returns `HTTP 503 (crop_model_unavailable)` rather than silently running another crop's classifier.

2. **Image-quality gating before inference.**
   Magic-byte/MIME validation, pixel/dimension bounds, EXIF orientation normalization, and brightness/contrast/sharpness heuristics reject unusable photos before touching model compute, returning explicit abstention reasons (`poor_image_quality`).

3. **Dual-backend serving: pinned HuggingFace ViT (`bean`) + SHA-256 ONNX Runtime with in-graph Mahalanobis OOD (`paddy`).**
   - `crop=bean` serves the pinned upstream ViT (`nateraw/vit-base-beans@41f85ace`) with serialized worker-thread execution and opt-in startup preloading (`LEAFSENTRY_PRELOAD_MODEL=1`) so `/health/ready` never lies by omission after container restarts.
   - `crop=paddy` solves the cross-crop OOD failure mode directly inside the exported `mobilenet_v3_large` ONNX graph (`paddy_v1.onnx`, verified in constant time against its manifest SHA-256). During export (`scripts/train_export_paddy_onnx.py`), class centroids and Ledoit-Wolf shrinkage precision are fitted strictly on training penultimate features, while temperature scaling (`T = 0.639452`) and the Mahalanobis attenuation threshold (`36.4299`) are calibrated strictly on validation data. Wrong-plant images collapse smoothly toward uniform logits (`~16.7%` across 6 classes, `0.0%` margin) and abstain automatically under the shared score policy at `15.14 ms` median / `33.61 ms` P95 CPU latency.

4. **Hardened runtime and zero-CDN CSP.**
   CPU-only dependency lock, fail-closed `pip-audit` wrapper that checks upstream release numbers for `+cpu` wheels, non-root read-only container runtime, self-hosted IBM Plex typography and MIT/CC-BY test samples under strict `default-src 'self'` CSP, and zero `innerHTML` DOM construction in `app.js`.

## Evidence and interpretation

- **Common bean (`docs/evaluation/test-split-report.json`):** 128 held-out Makerere bean images (`96.875%` top-1, `97.638%` accepted accuracy at `99.219%` coverage, `2.362%` selective risk). Uncalibrated `T = 1.0`, no trained OOD detector, and bypasses the HTTP image-quality guard.
- **Rice / Padi sawah (`docs/evaluation/paddy-v1-gate-report.json`):** 999 held-out Paddy Doctor test images (`96.90%` top-1, `98.11%` accepted accuracy at `95.10%` coverage, `0.016` ECE), `96.88%` (`124/128`) cross-crop bean OOD rejection, `1.96e-5` max abs PyTorch-vs-ONNX logit diff, and `33.61 ms` CPU P95 latency — clearing all four ADR-0001 release gates.
- Full tables and per-class breakdowns live in [Reproduced evaluation evidence](evaluation/README.md).

## What remains unvalidated

- **Indonesian field generalization:** Paddy Doctor imagery was collected in Tamil Nadu, India. Real Indonesian paddy varieties, phone optics, harsh sunlight, and local non-paddy distractors (chili, maize, weeds) have not yet been field-validated. [`docs/evaluation/INDONESIA_FIELD_PROTOCOL.md`](evaluation/INDONESIA_FIELD_PROTOCOL.md) and `scripts/evaluate_field_set.py` provide the end-to-end HTTP field-audit harness to measure real field sets before making any field-accuracy claim.
- **Bean OOD detector & production auth:** The upstream bean ViT still relies on score policy alone (no Mahalanobis OOD gate), and the public demo intentionally omits authentication/rate limiting (documented in `SECURITY.md` as prerequisites for multi-tenant deployment).

## Interview walkthrough

1. Start in the live workbench (`https://leafsentry.syd.my.id`) with **Rice (paddy)** active: run the 1-click **Rice blast leaf** sample (`Accepted`, ~15–35 ms ONNX CPU), then run the **Cross-crop OOD test** (`Abstained`, uniform ~16.7% logits via the in-graph Mahalanobis gate).
2. Switch to **Common bean** and run **Underexposed photo** to show pre-inference quality rejection (`poor_image_quality`), then toggle **ID / EN** to show the Indonesian smallholder workflow and **Crop Suitability** (`Open-Meteo` auto-lookup + fail-closed out-of-Indonesia abstention).
3. Walk through `docs/evaluation/paddy-v1-gate-report.json`, `docs/evaluation/test-split-report.json`, and `docs/evaluation/INDONESIA_FIELD_PROTOCOL.md` to explain why benchmark pass rates and Indonesian field validity are strictly separated.
4. Close on operational hardening: `/health/live` vs `/health/ready` with `LEAFSENTRY_PRELOAD_MODEL=1`, SHA-256 manifest verification, locked CPU wheels, non-root read-only container, and 199 automated tests in CI.
