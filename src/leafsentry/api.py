"""FastAPI boundary for LeafSentry AI."""

from __future__ import annotations

import logging
import re
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from anyio import CapacityLimiter
from fastapi import FastAPI, File, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from prometheus_client import CONTENT_TYPE_LATEST, CollectorRegistry, generate_latest
from starlette.concurrency import run_in_threadpool

from leafsentry.backends.onnx_classifier import (
    OnnxArtifactManifest,
    OnnxImageClassifier,
    SessionFactory,
)
from leafsentry.config import Settings
from leafsentry.env_lookup import EnvironmentLookup, OpenMeteoClient
from leafsentry.errors import LeafSentryError, ModelUnavailableError
from leafsentry.metrics import Metrics
from leafsentry.prediction import Predictor
from leafsentry.schemas import (
    BatchPredictionResponse,
    CropCatalogResponse,
    ErrorDetail,
    ErrorResponse,
    HealthResponse,
    ModelIdentity,
    PredictionResponse,
    StatsResponse,
    SuitabilityRequest,
    SuitabilityResponse,
    TriageCropCatalogResponse,
    TriageCropId,
)
from leafsentry.service import MAX_BATCH_IMAGES, CropModelBinding, LeafSentryService
from leafsentry.suitability import evaluate_suitability, list_crop_profiles

_LOGGER = logging.getLogger("leafsentry.api")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
_READ_CHUNK_BYTES = 64 * 1024
_STATIC_DIRECTORY = Path(__file__).with_name("static")
_MAX_WAITING_INFERENCE = 2


def _request_id(request: Request) -> str:
    existing = getattr(request.state, "request_id", None)
    if isinstance(existing, str):
        return existing
    supplied = request.headers.get("x-request-id", "")
    if _REQUEST_ID.fullmatch(supplied):
        return supplied
    return uuid.uuid4().hex


async def _read_bounded(upload: UploadFile, limit: int) -> bytes:
    payload = bytearray()
    while len(payload) <= limit:
        chunk = await upload.read(min(_READ_CHUNK_BYTES, limit + 1 - len(payload)))
        if not chunk:
            break
        payload.extend(chunk)
    if len(payload) > limit:
        from leafsentry.errors import ImageInputError

        raise ImageInputError(
            "upload_too_large",
            f"The image exceeds the {limit}-byte upload limit.",
            status_code=413,
        )
    return bytes(payload)


def _default_predictor(settings: Settings) -> Predictor:
    from leafsentry.backends.huggingface import HuggingFacePredictor

    return HuggingFacePredictor(model_id=settings.model_id, revision=settings.model_revision)


def _load_configured_extra_crops(
    settings: Settings,
    *,
    onnx_session_factory: SessionFactory | None = None,
) -> dict[TriageCropId, CropModelBinding]:
    bindings: dict[TriageCropId, CropModelBinding] = {}
    if settings.paddy_manifest_path:
        manifest_path = Path(settings.paddy_manifest_path)
        manifest = OnnxArtifactManifest.from_file(manifest_path)
        classifier = OnnxImageClassifier(
            manifest=manifest,
            artifact_dir=manifest_path.parent,
            session_factory=onnx_session_factory,
        )
        bindings["paddy"] = CropModelBinding(
            predictor=classifier,
            model_identity=ModelIdentity(id=manifest.model_id, revision=manifest.revision),
            labels=manifest.labels,
            scope_note=manifest.scope_note,
        )
    return bindings


def create_app(
    *,
    settings: Settings | None = None,
    predictor: Predictor | None = None,
    registry: CollectorRegistry | None = None,
    env_lookup: EnvironmentLookup | None = None,
    extra_crops: Mapping[TriageCropId, CropModelBinding] | None = None,
    onnx_session_factory: SessionFactory | None = None,
) -> FastAPI:
    runtime_settings = settings or Settings.from_env()
    runtime_predictor = predictor or _default_predictor(runtime_settings)
    runtime_env_lookup: EnvironmentLookup = env_lookup or OpenMeteoClient()
    resolved_extra_crops = (
        dict(extra_crops)
        if extra_crops is not None
        else _load_configured_extra_crops(
            runtime_settings,
            onnx_session_factory=onnx_session_factory,
        )
    )
    service = LeafSentryService(
        settings=runtime_settings,
        predictor=runtime_predictor,
        extra_crops=resolved_extra_crops,
    )
    metrics = Metrics(registry or CollectorRegistry())
    inference_limiter = CapacityLimiter(1)
    started_monotonic = time.monotonic()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if runtime_settings.preload_model:
            preload_started = time.perf_counter()
            try:
                await run_in_threadpool(service.warmup)
            except ModelUnavailableError as exc:
                _LOGGER.warning("startup_preload_failed error=%s", exc.message)
            else:
                elapsed_ms = (time.perf_counter() - preload_started) * 1_000.0
                _LOGGER.info("startup_preload_complete elapsed_ms=%.1f", elapsed_ms)
        yield

    app = FastAPI(
        title=runtime_settings.app_name,
        version="0.1.0",
        description="Uncertainty-aware bean leaf image triage.",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.state.service = service
    app.state.metrics = metrics
    app.mount("/static", StaticFiles(directory=_STATIC_DIRECTORY), name="static")

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request.state.request_id = _request_id(request)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' blob:; style-src 'self'; "
            "script-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'self'; "
            "frame-ancestors 'none'"
        )
        return response

    @app.exception_handler(LeafSentryError)
    async def leafsentry_error_handler(request: Request, exc: LeafSentryError) -> JSONResponse:
        request_id = _request_id(request)
        payload = ErrorResponse(
            error=ErrorDetail(code=exc.code, message=exc.message, request_id=request_id)
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump(mode="json"))

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, _: RequestValidationError) -> JSONResponse:
        request_id = _request_id(request)
        message = (
            "A multipart image field named 'file' is required."
            if request.url.path == "/v1/predictions"
            else "Request payload failed schema validation."
        )
        payload = ErrorResponse(
            error=ErrorDetail(
                code="invalid_request",
                message=message,
                request_id=request_id,
            )
        )
        return JSONResponse(status_code=422, content=payload.model_dump(mode="json"))

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = _request_id(request)
        _LOGGER.exception("unexpected_error request_id=%s", request_id, exc_info=exc)
        payload = ErrorResponse(
            error=ErrorDetail(
                code="internal_error",
                message="The request could not be completed.",
                request_id=request_id,
            )
        )
        return JSONResponse(status_code=500, content=payload.model_dump(mode="json"))

    @app.get("/health/live", response_model=HealthResponse, tags=["operations"])
    async def live() -> HealthResponse:
        return HealthResponse(status="ok", model=service.model_identity)

    @app.get("/health/ready", response_model=HealthResponse, tags=["operations"])
    async def ready() -> Response:
        status = "ready" if service.is_ready else "not_ready"
        body = HealthResponse(status=status, model=service.model_identity)
        return JSONResponse(
            status_code=200 if service.is_ready else 503,
            content=body.model_dump(mode="json"),
        )

    @app.get("/v1/stats", response_model=StatsResponse, tags=["operations"])
    async def stats() -> StatsResponse:
        """Public, aggregate usage counters. Per-request data stays private."""
        by_outcome = metrics.snapshot()
        return StatsResponse(
            model=service.model_identity,
            predictions_total=sum(by_outcome.values()),
            predictions_by_outcome=by_outcome,
            uptime_seconds=int(time.monotonic() - started_monotonic),
        )

    @app.get("/metrics", include_in_schema=False)
    async def prometheus_metrics() -> Response:
        return Response(content=generate_latest(metrics.registry), media_type=CONTENT_TYPE_LATEST)

    @app.get("/", include_in_schema=False)
    async def operator_console() -> FileResponse:
        return FileResponse(_STATIC_DIRECTORY / "index.html", media_type="text/html")

    @app.get("/docs", include_in_schema=False)
    async def api_documentation() -> FileResponse:
        return FileResponse(_STATIC_DIRECTORY / "api-docs.html", media_type="text/html")

    @app.get(
        "/v1/predictions/crops",
        response_model=TriageCropCatalogResponse,
        tags=["inference"],
    )
    async def prediction_crops() -> TriageCropCatalogResponse:
        return TriageCropCatalogResponse(crops=service.list_triage_crops())

    @app.post(
        "/v1/predictions",
        response_model=PredictionResponse,
        tags=["inference"],
    )
    async def predict(
        request: Request,
        file: Annotated[UploadFile, File()],
        crop: Annotated[
            str, Query(description="Target visual triage crop (bean or paddy).")
        ] = "bean",
    ) -> PredictionResponse:
        started = time.perf_counter()
        request_id = _request_id(request)
        try:
            stats_now = inference_limiter.statistics()
            if stats_now.tasks_waiting >= _MAX_WAITING_INFERENCE:
                raise LeafSentryError(
                    "inference_busy",
                    "The inference queue is temporarily full. Please retry shortly.",
                    status_code=503,
                )
            payload = await _read_bounded(file, runtime_settings.max_upload_bytes)
            async with inference_limiter:
                response = await run_in_threadpool(
                    service.predict,
                    payload,
                    media_type=file.content_type or "application/octet-stream",
                    request_id=request_id,
                    crop=crop,
                )
        except Exception:
            metrics.observe(outcome="error", duration_seconds=time.perf_counter() - started)
            raise
        finally:
            await file.close()

        metrics.observe(
            outcome=response.decision.value,
            duration_seconds=time.perf_counter() - started,
        )
        _LOGGER.info(
            "prediction request_id=%s outcome=%s latency_ms=%.2f",
            request_id,
            response.decision.value,
            (time.perf_counter() - started) * 1_000.0,
        )
        return response

    @app.post(
        "/v1/predictions/batch",
        response_model=BatchPredictionResponse,
        tags=["inference"],
    )
    async def predict_batch(
        request: Request,
        files: Annotated[list[UploadFile], File()],
        crop: Annotated[
            str, Query(description="Target visual triage crop (bean or paddy).")
        ] = "bean",
    ) -> BatchPredictionResponse:
        started = time.perf_counter()
        request_id = _request_id(request)
        try:
            if not files or len(files) > MAX_BATCH_IMAGES:
                raise LeafSentryError(
                    "invalid_batch_size",
                    f"Batch requests must include between 1 and {MAX_BATCH_IMAGES} images.",
                    status_code=422,
                )
            stats_now = inference_limiter.statistics()
            if stats_now.tasks_waiting >= _MAX_WAITING_INFERENCE:
                raise LeafSentryError(
                    "inference_busy",
                    "The inference queue is temporarily full. Please retry shortly.",
                    status_code=503,
                )
            buffered: list[tuple[str, bytes, str]] = []
            for idx, upload in enumerate(files):
                payload = await _read_bounded(upload, runtime_settings.max_upload_bytes)
                buffered.append(
                    (
                        upload.filename or f"image-{idx + 1}",
                        payload,
                        upload.content_type or "application/octet-stream",
                    )
                )
            async with inference_limiter:
                response = await run_in_threadpool(
                    service.predict_batch,
                    buffered,
                    request_id=request_id,
                    crop=crop,
                )
        except Exception:
            metrics.observe(outcome="error", duration_seconds=time.perf_counter() - started)
            raise
        finally:
            for upload in files:
                await upload.close()

        for item in response.items:
            metrics.observe(
                outcome=item.result.decision.value,
                duration_seconds=item.result.latency_ms / 1_000.0,
            )
        _LOGGER.info(
            "batch_prediction request_id=%s crop=%s total=%d accepted=%d "
            "abstained=%d signal=%s latency_ms=%.2f",
            request_id,
            response.crop,
            response.summary.total_images,
            response.summary.accepted_count,
            response.summary.abstained_count,
            response.summary.plot_signal,
            (time.perf_counter() - started) * 1_000.0,
        )
        return response

    @app.get(
        "/v1/suitability/crops",
        response_model=CropCatalogResponse,
        tags=["suitability"],
    )
    async def suitability_crops() -> CropCatalogResponse:
        return CropCatalogResponse(
            crops=list_crop_profiles(active_triage_crops=service.configured_triage_crops)
        )

    @app.post(
        "/v1/suitability",
        response_model=SuitabilityResponse,
        tags=["suitability"],
    )
    async def suitability(request: Request, payload: SuitabilityRequest) -> SuitabilityResponse:
        request_id = _request_id(request)
        response = await run_in_threadpool(
            evaluate_suitability,
            payload,
            request_id=request_id,
            env_lookup=runtime_env_lookup,
            active_triage_crops=service.configured_triage_crops,
        )
        _LOGGER.info(
            "suitability request_id=%s decision=%s agro_zone=%s",
            request_id,
            response.decision.value,
            response.agro_zone or "none",
        )
        return response

    return app
