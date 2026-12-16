# LeafSentry AI

[![CI](https://github.com/sadisad/leafsentry-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/sadisad/leafsentry-ai/actions/workflows/ci.yml)
[![CodeQL](https://github.com/sadisad/leafsentry-ai/actions/workflows/codeql.yml/badge.svg)](https://github.com/sadisad/leafsentry-ai/actions/workflows/codeql.yml)

[Live demo](https://leafsentry.syd.my.id) · [API reference](https://leafsentry.syd.my.id/docs) · [Evaluation evidence](docs/evaluation/README.md)

A selective-abstention leaf disease triage and Indonesian agro-climatic crop suitability service. Upload a leaf photo (or run a 1-click sample) to inspect image quality and calibrated uncertainty, or screen smallholder crop compatibility from coordinates with live Open-Meteo elevation and 14-day rainfall lookup.

**Educational decision-support demo; this is not a field-validated diagnosis.**

The public demo runs the pinned CPU model behind HTTPS, a 6 MiB request limit, bounded prediction rate/concurrency, and a loopback-only origin. `/metrics` is not public. It is a portfolio demonstration, not an availability or agricultural-safety commitment.

![LeafSentry operational workbench](docs/assets/result-desktop.png)

The screenshot above shows the live operational workbench (Leaf Triage and Crop Suitability modes). Production visual triage runs the pinned Vision Transformer; its measured outputs are recorded separately in [evaluation evidence](docs/evaluation/README.md).

## Measured evidence

- **Common bean (`crop=bean`, pinned ViT `nateraw/vit-base-beans@41f85ace`)**: reproduced **96.875% top-1 accuracy on 128 upstream test images**. At the default score policy (`confidence >= 0.75`, `margin >= 0.20`), coverage was **99.219%**, accepted-set accuracy **97.638%**, and accepted-set risk **2.362%**. [Full bean report and failure analysis](docs/evaluation/README.md).
- **Rice / Padi sawah (`crop=paddy`, calibrated MobileNetV3-Large ONNX `leafsentry/paddy-mobilenet_v3_large@f7b354b5`, active in production)**: trained on the exact same 6-class [Paddy Doctor](https://huggingface.co/datasets/anthony2261/paddy-disease-classification) SHA-256 split (CC BY 4.0) with stronger photometric/spatial domain-generalization augmentations, inverse-sqrt class balancing, baked temperature scaling, and a train-fitted Ledoit-Wolf Mahalanobis OOD gate (`shrinkage=0.25`, zero test/OOD leakage). On **999 held-out Paddy test images**: **93.79% top-1 accuracy**, **97.13% accepted-set accuracy** at **90.69% coverage** (**1.63% ECE**), warm CPU P95 latency **15.65 ms**. Under real cross-country shift (**Bangladesh Aman 2025**, zero training leakage), accepted diagnostic errors dropped **66%** (`21.15% -> 7.14%`, selective accuracy **92.86%**), unseen rice near-OOD rejection rose to **97.50%**, and far-OOD rejection reached **100.0%** on both Makerere beans (128/128) and tropical chili (50/50). Atomic backup of `paddy_v1.onnx` (`a3388fdd`) is preserved for instant rollback. [Full v1 vs v2 ablation report](docs/evaluation/paddy-v2-domain-generalization.md).

Both are model-level screening evidence, not Indonesian field-validated diagnoses. Before claiming Indonesian field validity, audit any local smartphone photo set end-to-end with `scripts/evaluate_field_set.py` under the zero-leakage [Indonesian Field Validation Protocol](docs/evaluation/INDONESIA_FIELD_PROTOCOL.md).

## What this project demonstrates

The engineering work covers the production safety, calibration, and serving system around revision-pinned CPU vision models:

- An untrusted-image boundary: byte, format, pixel and dimension limits, EXIF orientation, complete decoding, and quality heuristics before inference.
- Explicit uncertainty: temperature-scaled softmax, top-two margin, normalized entropy, and an accepted/abstained policy (`min_confidence=0.75`, `min_margin=0.20`).
- Multi-crop fail-closed registry (`GET /v1/predictions/crops`) serving both a HuggingFace ViT (`bean`) and a SHA-256 manifest-verified ONNX Runtime classifier with in-graph Mahalanobis OOD attenuation (`paddy`, per [ADR-0001](docs/adr/0001-second-crop-visual-triage.md)); unconfigured crops return HTTP 503 rather than misrouting to the wrong plant model.
- Location-based Indonesian crop suitability (`POST /v1/suitability`): deterministic lowland/midland/highland agro-climate rules with live Open-Meteo elevation and 14-day rainfall lookup, out-of-coverage abstention, and dynamic deep-links into active triage crops (`buncis` and `padi_sawah`).
- A FastAPI contract with safe errors, request correlation, independent liveness/readiness, and Prometheus metrics with bounded labels.
- CPU inference behind a predictor protocol. Normal tests inject deterministic predictors; real weights are exercised separately.
- Reproducible evaluation, a non-root container, locked dependencies, SHA-pinned Actions, security checks, and installable Python distributions.

Active classes:
- `bean`: `angular_leaf_spot`, `bean_rust`, `healthy`.
- `paddy`: `bacterial_leaf_blight`, `blast`, `brown_spot`, `downy_mildew`, `normal`, `tungro`.

The system does **not** guarantee detection of every out-of-distribution image in unconstrained field conditions, diagnose unlisted crops, or recommend agricultural treatment.

## Run locally

Python 3.11 or 3.12 and [uv](https://docs.astral.sh/uv/) are required. The verified ML runtime is Linux x86-64 CPU.

```bash
git clone https://github.com/sadisad/leafsentry-ai.git
cd leafsentry-ai
uv sync --frozen --extra ml
uv run --no-sync leafsentry-api
```

Open `http://127.0.0.1:8000`. API reference: `/docs`; machine-readable schema: `/openapi.json`.

The first valid, quality-passing upload downloads about 343 MB of pinned model weights. Under default lazy loading, `/health/ready` returns 503 until weights are loaded; setting `LEAFSENTRY_PRELOAD_MODEL=1` preloads weights during startup so `/health/ready` transitions cleanly from 503 to 200 before serving traffic. `/health/live` always returns 200 without loading weights. A working Internet connection is needed for the initial download. Subsequent predictions reuse the local model and cache.

For a loopback-only container:

```bash
docker compose up --build
```

The container runs as UID 10001 with a read-only root filesystem, dropped capabilities, a writable model-cache volume, and a temporary filesystem. No GPU is required. See [operations](docs/OPERATIONS.md) before exposing the service publicly; the app has no authentication or built-in rate limiter.

## Inspect through the API

```bash
curl --fail-with-body   -H 'X-Request-ID: portfolio-demo'   -F 'file=@leaf.jpg;type=image/jpeg'   http://127.0.0.1:8000/v1/predictions
```

Both accepted and abstained decisions return HTTP 200. An abstained response has `prediction: null` and machine-readable reasons. Poor image quality skips model inference entirely. Invalid, unsupported, oversized, or unavailable-model requests use 4xx/503 responses.

Images are not retained by application code. Multipart parsing can use temporary spooled files, which are closed after the request. Do not upload private or identifying imagery to an untrusted deployment.

## Architecture and trade-offs

```mermaid
flowchart LR
    C[Operator console / API client] --> A[FastAPI input boundary]
    A --> G[Decode and quality guard]
    G -->|poor quality| X[Abstain before inference]
    G -->|quality passed| P[Predictor protocol]
    P --> H[Pinned Bean ViT / Paddy ONNX + OOD]
    H --> U[Logits / temperature / uncertainty]
    U --> S[Confidence + margin policy]
    S --> R[Accepted or abstained response]
    A --> M[Bounded metrics + request logs]
```

A stateless modular monolith keeps HTTP, model loading, decision policy, and evaluation separable. Inference is serialized per process in a worker thread so lazy loading is not raced and CPU work does not block health requests. This favors predictable resource use over throughput; it is not a high-volume inference server.

The model and dataset revisions are immutable source pins. Runtime environment overrides only operational thresholds. Confidence and margin defaults are author-selected demonstration settings, not field-validated safety thresholds. A test-set threshold sweep is descriptive analysis, not a basis for choosing production thresholds.

## Reproduce the evidence

```bash
# Fast, network-free application tests; no model weights are downloaded
uv sync --frozen --extra dev --no-install-project
make verify

# Reinstall ML extras and exercise the real pinned model
uv sync --frozen --extra dev --extra ml --no-install-project
make model-smoke

# Download the immutable held-out test archive (128 images)
mkdir -p .cache/dataset-eval
curl --fail --location --retry 3   https://huggingface.co/datasets/AI-Lab-Makerere/beans/resolve/27aa014ce09b193e1a6f58112d4a66e0eddb69c5/data/test.zip   --output .cache/dataset-eval/test.zip
make benchmark

# Evaluate your own JSONL probabilities
PYTHONPATH=src uv run --no-sync python -c   'from leafsentry.cli import main; main()'   evaluate examples/predictions.example.jsonl
```

The benchmark validates the archive SHA-256, expected sample count, class names, and archive paths. It records top-1 accuracy, macro-F1, NLL, Brier score, ECE, selective coverage/risk, confusion matrix, and a threshold sweep. It evaluates the **model and score policy**, not end-to-end image-quality gating or an independent field dataset.

Normal CI checks Python 3.11/3.12, formatting, lint, strict typing, coverage (minimum 90%), clean wheel installation, container build, and dependency security. The manual [pinned model evaluation workflow](.github/workflows/model-evaluation.yml) produces smoke or held-out-test JSON artifacts. CI never needs a GPU.

## Evidence, limitations, and ownership

Read [evaluation results](docs/evaluation/README.md), [model/system card](MODEL_CARD.md), [security boundary](SECURITY.md), and [operations runbook](docs/OPERATIONS.md). The [case study](docs/CASE_STUDY.md) explains the engineering decisions and what remains unvalidated.

The bean weights are from [nateraw/vit-base-beans](https://huggingface.co/nateraw/vit-base-beans) (Apache-2.0) and the bean dataset is [AI-Lab-Makerere/beans](https://huggingface.co/datasets/AI-Lab-Makerere/beans) (MIT). The paddy ONNX classifier is trained on the 6-class subset of [Paddy Doctor](https://huggingface.co/datasets/anthony2261/paddy-disease-classification) (CC BY 4.0) via `scripts/train_export_paddy_onnx.py`. Five small attributed test samples (three MIT bean samples and two CC BY 4.0 paddy samples; see `src/leafsentry/static/samples/ATTRIBUTION.md`) are bundled under `src/leafsentry/static/samples/` for 1-click demo verification; full datasets and model weights are not redistributed in git.

Built by [Irsyad Dzulfikar](https://github.com/sadisad). [Contributing](CONTRIBUTING.md).
