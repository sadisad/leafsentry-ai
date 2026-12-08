from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from leafsentry.calibration import (
    GateThresholds,
    compute_nll,
    compute_ood_rejection_rate,
    evaluate_calibration,
    evaluate_paddy_gates,
    fit_temperature,
)
from leafsentry.prediction import SelectionPolicy


def _make_overconfident_logits() -> tuple[np.ndarray, np.ndarray]:
    # 80% accurate predictions but pushed to extreme magnitude (T > 1 should lower NLL).
    logits = np.array(
        [
            [8.0, 0.0, 0.0],
            [0.0, 8.0, 0.0],
            [0.0, 0.0, 8.0],
            [8.0, 0.0, 0.0],
            [0.0, 8.0, 0.0],
            [0.0, 0.0, 8.0],
            [8.0, 0.0, 0.0],
            [0.0, 8.0, 0.0],
            [6.0, 0.0, 0.0],  # wrong
            [0.0, 6.0, 0.0],  # wrong
        ],
        dtype=np.float64,
    )
    targets = np.array([0, 1, 2, 0, 1, 2, 0, 1, 1, 2], dtype=np.int64)
    return logits, targets


def test_fit_temperature_reduces_overconfident_validation_nll() -> None:
    logits, targets = _make_overconfident_logits()
    nll_before = compute_nll(logits, targets, temperature=1.0)
    temp = fit_temperature(logits, targets)
    nll_after = compute_nll(logits, targets, temperature=temp)

    assert temp > 1.5
    assert nll_after < nll_before


def test_evaluate_calibration_reports_selective_coverage_and_risk() -> None:
    logits = np.array(
        [
            [5.0, 0.0, 0.0],  # high conf, correct
            [0.0, 5.0, 0.0],  # high conf, correct
            [0.2, 0.1, 0.0],  # low conf -> abstained
        ],
        dtype=np.float64,
    )
    targets = np.array([0, 1, 2], dtype=np.int64)
    metrics = evaluate_calibration(
        logits, targets, policy=SelectionPolicy(min_confidence=0.75, min_margin=0.20)
    )

    assert metrics.sample_count == 3
    assert metrics.abstained_count == 1
    assert metrics.coverage == pytest.approx(2 / 3)
    assert metrics.accepted_accuracy == pytest.approx(1.0)
    assert metrics.accepted_risk == pytest.approx(0.0)
    assert 0.0 <= metrics.ece <= 1.0
    assert metrics.to_dict()["abstained_count"] == 1


def test_evaluate_calibration_handles_zero_accepted_predictions() -> None:
    logits = np.array([[0.1, 0.0, 0.0], [0.0, 0.1, 0.0]], dtype=np.float64)
    targets = np.array([0, 1], dtype=np.int64)
    metrics = evaluate_calibration(logits, targets)
    assert metrics.coverage == 0.0
    assert metrics.accepted_accuracy is None
    assert metrics.accepted_risk is None
    assert metrics.to_dict()["accepted_accuracy"] is None


def test_evaluate_paddy_gates_passes_when_all_adr_0001_criteria_hold() -> None:
    val_logits = np.array([[4.0, 0.0, 0.0], [0.0, 4.0, 0.0], [0.0, 0.0, 4.0]] * 4, dtype=np.float64)
    val_targets = np.array([0, 1, 2] * 4, dtype=np.int64)
    test_logits = val_logits.copy()
    test_targets = val_targets.copy()
    ood_logits = np.array([[0.2, 0.15, 0.1]] * 10, dtype=np.float64)

    report = evaluate_paddy_gates(
        val_logits=val_logits,
        val_targets=val_targets,
        test_logits=test_logits,
        test_targets=test_targets,
        ood_logits=ood_logits,
        parity_max_abs_diff=2.5e-5,
        p95_latency_ms=85.0,
    )

    assert report.passed is True
    assert report.failed_gates == ()
    assert report.ood_rejection_rate == pytest.approx(1.0)
    serialized = report.to_dict()
    assert serialized["passed"] is True
    assert serialized["ood_sample_count"] == 10


def test_evaluate_paddy_gates_fails_closed_on_each_violation() -> None:
    val_logits = np.array([[4.0, 0.0, 0.0], [0.0, 4.0, 0.0], [0.0, 0.0, 4.0]] * 2, dtype=np.float64)
    val_targets = np.array([0, 1, 2] * 2, dtype=np.int64)
    # Test split is wrong with high confidence -> fails selective_accuracy
    bad_test_logits = np.array([[4.0, 0.0, 0.0], [4.0, 0.0, 0.0]], dtype=np.float64)
    bad_test_targets = np.array([1, 2], dtype=np.int64)
    # OOD split gets overconfidently accepted -> fails ood_rejection
    bad_ood_logits = np.array([[5.0, 0.0, 0.0], [0.0, 5.0, 0.0]], dtype=np.float64)

    report = evaluate_paddy_gates(
        val_logits=val_logits,
        val_targets=val_targets,
        test_logits=bad_test_logits,
        test_targets=bad_test_targets,
        ood_logits=bad_ood_logits,
        parity_max_abs_diff=5e-3,
        p95_latency_ms=650.0,
        thresholds=GateThresholds(),
    )

    assert report.passed is False
    assert set(report.failed_gates) == {
        "selective_accuracy_below_threshold",
        "ood_rejection_below_threshold",
        "onnx_parity_exceeded",
        "cpu_latency_exceeded",
    }


def test_evaluate_paddy_gates_requires_ood_evaluation() -> None:
    val_logits = np.array([[4.0, 0.0], [0.0, 4.0]], dtype=np.float64)
    val_targets = np.array([0, 1], dtype=np.int64)
    report = evaluate_paddy_gates(
        val_logits=val_logits,
        val_targets=val_targets,
        test_logits=val_logits,
        test_targets=val_targets,
        ood_logits=None,
        parity_max_abs_diff=1e-6,
        p95_latency_ms=50.0,
    )
    assert report.passed is False
    assert "ood_evaluation_missing" in report.failed_gates
    assert report.ood_rejection_rate is None


def test_validation_guards_and_notebook_json_validity() -> None:
    with pytest.raises(ValueError, match="positive finite"):
        compute_nll(np.array([[1.0, 0.0]]), np.array([0]), temperature=0.0)
    with pytest.raises(ValueError, match="2D array"):
        compute_nll(np.array([1.0, 0.0]), np.array([0]))
    with pytest.raises(ValueError, match="finite"):
        compute_nll(np.array([[np.nan, 0.0]]), np.array([0]))
    with pytest.raises(ValueError, match="matching logits"):
        compute_nll(np.array([[1.0, 0.0]]), np.array([0, 1]))
    with pytest.raises(ValueError, match="out-of-range"):
        compute_nll(np.array([[1.0, 0.0]]), np.array([3]))
    with pytest.raises(ValueError, match="min_temp"):
        fit_temperature(np.array([[1.0, 0.0]]), np.array([0]), min_temp=2.0, max_temp=1.0)
    assert compute_ood_rejection_rate(np.array([[0.1, 0.0], [5.0, 0.0]])) == pytest.approx(0.5)

    nb_path = Path(__file__).resolve().parents[1] / "notebooks" / "paddy_onnx_kaggle_colab.ipynb"
    notebook = json.loads(nb_path.read_text(encoding="utf-8"))
    assert notebook["nbformat"] == 4
    assert len(notebook["cells"]) >= 4
