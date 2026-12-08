from __future__ import annotations

import asyncio

import httpx
from fastapi import FastAPI
from prometheus_client import CollectorRegistry

from leafsentry.api import create_app
from leafsentry.config import Settings
from tests.fakes import FakePredictor, textured_png_bytes


def api_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "min_brightness": 5.0,
        "max_brightness": 250.0,
        "min_contrast": 5.0,
        "min_sharpness": 1.0,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def build_app(
    *, predictor: FakePredictor | None = None, settings: Settings | None = None
) -> FastAPI:
    return create_app(
        settings=settings or api_settings(),
        predictor=predictor or FakePredictor(),
        registry=CollectorRegistry(),
    )


def request(app: FastAPI, method: str, path: str, **kwargs: object) -> httpx.Response:
    async def send() -> httpx.Response:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_liveness_does_not_depend_on_model_readiness() -> None:
    response = request(build_app(predictor=FakePredictor(ready=False)), "GET", "/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_readiness_reports_unavailable_model() -> None:
    response = request(build_app(predictor=FakePredictor(ready=False)), "GET", "/health/ready")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"


def test_stats_endpoint_reports_aggregate_counters_without_readiness() -> None:
    response = request(build_app(predictor=FakePredictor(ready=False)), "GET", "/v1/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert body["predictions_total"] == 0
    assert body["predictions_by_outcome"] == {}
    assert body["uptime_seconds"] >= 0
    assert set(body["model"]) == {"id", "revision"}


def test_stats_endpoint_counts_reflect_observed_outcomes() -> None:
    app = build_app()
    for _ in range(2):
        request(
            app,
            "POST",
            "/v1/predictions",
            files={"file": ("leaf.png", textured_png_bytes(), "image/png")},
        )

    response = request(app, "GET", "/v1/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["predictions_total"] == 2
    assert sum(body["predictions_by_outcome"].values()) == 2
    assert set(body["predictions_by_outcome"]) <= {"accepted", "abstained", "error"}


def test_prediction_endpoint_returns_versioned_contract_without_filename() -> None:
    response = request(
        build_app(),
        "POST",
        "/v1/predictions",
        files={"file": ("private-farm-name.png", textured_png_bytes(), "image/png")},
        headers={"X-Request-ID": "portfolio-test"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert body["request_id"] == "portfolio-test"
    assert body["decision"] == "accepted"
    assert body["prediction"] == "healthy"
    assert "private-farm-name" not in response.text


def test_prediction_endpoint_returns_safe_invalid_image_error() -> None:
    response = request(
        build_app(),
        "POST",
        "/v1/predictions",
        files={"file": ("bad.png", b"not an image", "image/png")},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_image"
    assert "Traceback" not in response.text


def test_prediction_endpoint_rejects_oversized_stream() -> None:
    response = request(
        build_app(settings=api_settings(max_upload_bytes=64)),
        "POST",
        "/v1/predictions",
        files={"file": ("large.png", b"x" * 65, "image/png")},
    )

    assert response.status_code == 413
    assert response.json()["error"]["code"] == "upload_too_large"


def test_prediction_endpoint_returns_503_when_model_is_not_ready() -> None:
    response = request(
        build_app(predictor=FakePredictor(ready=False)),
        "POST",
        "/v1/predictions",
        files={"file": ("leaf.png", textured_png_bytes(), "image/png")},
    )

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_unavailable"


def test_metrics_endpoint_exposes_bounded_outcome_labels() -> None:
    app = build_app()
    prediction = request(
        app,
        "POST",
        "/v1/predictions",
        files={"file": ("leaf.png", textured_png_bytes(), "image/png")},
    )
    assert prediction.status_code == 200

    response = request(app, "GET", "/metrics")

    assert response.status_code == 200
    assert "leafsentry_predictions_total" in response.text
    assert 'outcome="accepted"' in response.text
    assert "request_id" not in response.text
    assert "filename" not in response.text


def test_advisory_requirements_maps_cpu_with_environment_marker() -> None:
    from leafsentry.dependency_audit import advisory_requirements

    mapped = advisory_requirements('torch==2.6.0+cpu; platform_machine == "x86_64"')
    assert mapped.strip() == 'torch==2.6.0; platform_machine == "x86_64"'


def test_inference_queue_backpressure_returns_503() -> None:
    import threading

    from PIL import Image

    from leafsentry.prediction import RawPrediction

    entered = threading.Event()
    release = threading.Event()

    class BlockingPredictor(FakePredictor):
        def predict(self, image: Image.Image) -> RawPrediction:
            entered.set()
            release.wait(timeout=3.0)
            return super().predict(image)

    app = build_app(predictor=BlockingPredictor())

    async def run_burst() -> list[int]:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:

            async def send_one() -> int:
                resp = await client.post(
                    "/v1/predictions",
                    files={"file": ("leaf.png", textured_png_bytes(), "image/png")},
                )
                return resp.status_code

            first = asyncio.create_task(send_one())
            while not entered.is_set():
                await asyncio.sleep(0.01)
            queued = [asyncio.create_task(send_one()) for _ in range(4)]
            await asyncio.sleep(0.05)
            release.set()
            return list(await asyncio.gather(first, *queued))

    statuses = asyncio.run(run_burst())
    assert 200 in statuses
    assert 503 in statuses


def test_lifespan_preloads_model_when_enabled() -> None:
    class LazyWarmupPredictor(FakePredictor):
        def __init__(self) -> None:
            super().__init__(ready=False)
            self.warmups = 0

        def warmup(self) -> None:
            self.warmups += 1
            self._ready = True

    predictor = LazyWarmupPredictor()
    app = build_app(predictor=predictor, settings=api_settings(preload_model=True))

    async def run() -> httpx.Response:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as client:
                return await client.get("/health/ready")

    response = asyncio.run(run())
    assert predictor.warmups == 1
    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_lifespan_preload_failure_keeps_liveness_up_and_readiness_503() -> None:
    from leafsentry.errors import ModelUnavailableError

    class BrokenWarmupPredictor(FakePredictor):
        def __init__(self) -> None:
            super().__init__(ready=False)

        def warmup(self) -> None:
            raise ModelUnavailableError("offline cache missing")

    app = build_app(predictor=BrokenWarmupPredictor(), settings=api_settings(preload_model=True))

    async def run() -> tuple[httpx.Response, httpx.Response]:
        async with app.router.lifespan_context(app):
            transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://testserver"
            ) as client:
                live = await client.get("/health/live")
                ready = await client.get("/health/ready")
                return live, ready

    live, ready = asyncio.run(run())
    assert live.status_code == 200
    assert ready.status_code == 503
    assert ready.json()["status"] == "not_ready"
