# AGENTS.md — LeafSentry AI

Selective-abstention multi-crop leaf disease triage API (pinned common-bean ViT + calibrated rice/paddy MobileNetV3-Large ONNX with an in-graph Mahalanobis OOD gate) and Indonesian crop suitability screening (`/v1/suitability` + Open-Meteo).

## Invariants & evidence discipline

- **Model-level evidence only**: keep every README, model card, and UI summary explicitly qualified as educational model-level screening evidence, not Indonesian field-validated diagnosis.
- **Zero-leakage evaluation**: fit temperature scaling, Mahalanobis OOD covariance/thresholds, and class balancing strictly on training/validation splits — never tune thresholds on held-out test or external-domain OOD sets. Keep model and dataset revisions SHA-256 pinned.
- **Fail-closed readiness**: when `LEAFSENTRY_PRELOAD_MODEL=1` is set, `/health/ready` returns HTTP `503` until model weights finish loading. Keep warm-inference latency separate from cold-start weight loading in docs and benchmarks.
- **Dependency lockfile**: `uv.lock` is authoritative (`pyproject.toml` + `uv.lock` must move together). Verify container build and dependency audit remain green on PRs.
- **Browser geolocation**: keep location lookup strictly opt-in behind an explicit user click with bounded timeout and explicit error states.

## Verification

Run the test, lint, type, and evaluation checks defined in `.github/workflows/ci.yml` before opening or merging a PR. Wait for all CI checks (`Python 3.11`, `Python 3.12`, `Python analysis`, `Package`, `Container build`, `Dependency audit`, `CodeQL`) to pass before merging without `--admin`.
