from __future__ import annotations

from leafsentry.schemas import Decision
from leafsentry.service import MAX_BATCH_IMAGES
from tests.fakes import FakePredictor, solid_png_bytes, textured_png_bytes
from tests.test_api import api_settings, build_app, request


def test_batch_predictions_returns_per_image_and_plot_summary() -> None:
    app = build_app(predictor=FakePredictor(logits=(4.2, 0.4, 0.1)))
    good = textured_png_bytes()
    dark = solid_png_bytes((0, 0, 0))

    response = request(
        app,
        "POST",
        "/v1/predictions/batch?crop=bean",
        files=[
            ("files", ("leaf_a.png", good, "image/png")),
            ("files", ("leaf_b.png", dark, "image/png")),
            ("files", ("leaf_c.png", good, "image/png")),
        ],
    )

    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "1.0"
    assert body["crop"] == "bean"
    assert len(body["items"]) == 3
    assert body["items"][0]["filename"] == "leaf_a.png"
    assert body["items"][0]["result"]["decision"] == Decision.ACCEPTED.value
    assert body["items"][1]["result"]["decision"] == Decision.ABSTAINED.value
    assert body["items"][1]["result"]["abstention_reasons"] == ["poor_image_quality"]

    summary = body["summary"]
    assert summary["total_images"] == 3
    assert summary["accepted_count"] == 2
    assert summary["abstained_count"] == 1
    assert summary["healthy_count"] == 0
    assert summary["symptomatic_count"] == 2
    assert summary["dominant_label"] == "angular_leaf_spot"
    assert summary["label_counts"] == {"angular_leaf_spot": 2}
    assert summary["plot_signal"] == "symptomatic_detected"
    assert summary["abstention_rate"] == round(1 / 3, 4)

    stats = request(app, "GET", "/v1/stats").json()
    assert stats["predictions_total"] == 3
    assert stats["predictions_by_outcome"]["accepted"] == 2
    assert stats["predictions_by_outcome"]["abstained"] == 1


def test_batch_predictions_healthy_consensus() -> None:
    app = build_app(predictor=FakePredictor(logits=(0.1, 0.2, 4.5)))
    good = textured_png_bytes()

    response = request(
        app,
        "POST",
        "/v1/predictions/batch",
        files=[
            ("files", ("h1.png", good, "image/png")),
            ("files", ("h2.png", good, "image/png")),
        ],
    )

    assert response.status_code == 200
    summary = response.json()["summary"]
    assert summary["healthy_count"] == 2
    assert summary["symptomatic_count"] == 0
    assert summary["dominant_label"] == "healthy"
    assert summary["plot_signal"] == "healthy_consensus"


def test_batch_predictions_insufficient_evidence_when_all_abstain() -> None:
    app = build_app()
    dark = solid_png_bytes((0, 0, 0))

    response = request(
        app,
        "POST",
        "/v1/predictions/batch",
        files=[("files", ("dark.png", dark, "image/png"))],
    )

    assert response.status_code == 200
    summary = response.json()["summary"]
    assert summary["accepted_count"] == 0
    assert summary["abstained_count"] == 1
    assert summary["dominant_label"] is None
    assert summary["plot_signal"] == "insufficient_evidence"


def test_batch_predictions_rejects_oversized_batch_and_unconfigured_crop() -> None:
    app = build_app(settings=api_settings())
    good = textured_png_bytes()

    too_many = [
        ("files", (f"leaf_{i}.png", good, "image/png")) for i in range(MAX_BATCH_IMAGES + 1)
    ]
    res_many = request(app, "POST", "/v1/predictions/batch", files=too_many)
    assert res_many.status_code == 422
    assert res_many.json()["error"]["code"] == "invalid_batch_size"

    res_paddy = request(
        app,
        "POST",
        "/v1/predictions/batch?crop=paddy",
        files=[("files", ("paddy.png", good, "image/png"))],
    )
    assert res_paddy.status_code == 503
    assert res_paddy.json()["error"]["code"] == "crop_model_unavailable"

    res_unknown = request(
        app,
        "POST",
        "/v1/predictions/batch?crop=tomato",
        files=[("files", ("t.png", good, "image/png"))],
    )
    assert res_unknown.status_code == 422
    assert res_unknown.json()["error"]["code"] == "unsupported_crop"


def test_openapi_and_docs_expose_batch_predictions() -> None:
    app = build_app()
    schema = request(app, "GET", "/openapi.json").json()
    assert "/v1/predictions/batch" in schema["paths"]
    docs = request(app, "GET", "/docs").text
    assert "/v1/predictions/batch" in docs
