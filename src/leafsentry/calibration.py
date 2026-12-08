"""Temperature-scaling calibration and ADR-0001 go/no-go gate evaluation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from leafsentry.prediction import SelectionPolicy

_MIN_TEMPERATURE = 0.1
_MAX_TEMPERATURE = 10.0
_EPS = 1e-12


@dataclass(frozen=True, slots=True)
class CalibrationMetrics:
    """Calibration and selective-classification summary for a scored split."""

    sample_count: int
    top1_accuracy: float
    nll: float
    brier: float
    ece: float
    coverage: float
    accepted_accuracy: float | None
    accepted_risk: float | None
    abstained_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_count": self.sample_count,
            "top1_accuracy": round(self.top1_accuracy, 6),
            "nll": round(self.nll, 6),
            "brier": round(self.brier, 6),
            "ece": round(self.ece, 6),
            "coverage": round(self.coverage, 6),
            "accepted_accuracy": (
                None if self.accepted_accuracy is None else round(self.accepted_accuracy, 6)
            ),
            "accepted_risk": None if self.accepted_risk is None else round(self.accepted_risk, 6),
            "abstained_count": self.abstained_count,
        }


@dataclass(frozen=True, slots=True)
class GateThresholds:
    """Mandatory quantitative acceptance thresholds from ADR-0001."""

    min_selective_accuracy: float = 0.95
    min_ood_rejection_rate: float = 0.95
    max_parity_abs_diff: float = 1e-4
    max_p95_latency_ms: float = 400.0


@dataclass(frozen=True, slots=True)
class PaddyGateReport:
    """Machine-verifiable ADR-0001 acceptance report for a candidate ONNX model."""

    passed: bool
    failed_gates: tuple[str, ...]
    temperature: float
    val_nll_before: float
    val_nll_after: float
    test_metrics_uncalibrated: CalibrationMetrics
    test_metrics_calibrated: CalibrationMetrics
    ood_sample_count: int
    ood_rejection_rate: float | None
    parity_max_abs_diff: float
    p95_latency_ms: float
    thresholds: GateThresholds

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "failed_gates": list(self.failed_gates),
            "temperature": round(self.temperature, 6),
            "val_nll_before": round(self.val_nll_before, 6),
            "val_nll_after": round(self.val_nll_after, 6),
            "test_metrics_uncalibrated": self.test_metrics_uncalibrated.to_dict(),
            "test_metrics_calibrated": self.test_metrics_calibrated.to_dict(),
            "ood_sample_count": self.ood_sample_count,
            "ood_rejection_rate": (
                None if self.ood_rejection_rate is None else round(self.ood_rejection_rate, 6)
            ),
            "parity_max_abs_diff": self.parity_max_abs_diff,
            "p95_latency_ms": round(self.p95_latency_ms, 3),
            "thresholds": {
                "min_selective_accuracy": self.thresholds.min_selective_accuracy,
                "min_ood_rejection_rate": self.thresholds.min_ood_rejection_rate,
                "max_parity_abs_diff": self.thresholds.max_parity_abs_diff,
                "max_p95_latency_ms": self.thresholds.max_p95_latency_ms,
            },
        }


def _softmax_rows(logits: np.ndarray[Any, Any], temperature: float = 1.0) -> np.ndarray[Any, Any]:
    if not math.isfinite(temperature) or temperature <= 0.0:
        raise ValueError("temperature must be a positive finite float")
    scaled = np.asarray(logits, dtype=np.float64) / temperature
    if scaled.ndim != 2 or scaled.shape[0] == 0 or scaled.shape[1] < 2:
        raise ValueError("logits must be a non-empty 2D array with at least 2 classes")
    if not np.all(np.isfinite(scaled)):
        raise ValueError("logits must contain only finite values")
    shifted = scaled - np.max(scaled, axis=1, keepdims=True)
    exp = np.exp(shifted)
    probs: np.ndarray[Any, Any] = exp / np.sum(exp, axis=1, keepdims=True)
    return probs


def _validate_targets(
    targets: np.ndarray[Any, Any], n_samples: int, n_classes: int
) -> np.ndarray[Any, Any]:
    y = np.asarray(targets, dtype=np.int64)
    if y.ndim != 1 or y.shape[0] != n_samples:
        raise ValueError("targets must be a 1D array matching logits row count")
    if np.any((y < 0) | (y >= n_classes)):
        raise ValueError("targets contain out-of-range class indices")
    return y


def compute_nll(
    logits: np.ndarray[Any, Any],
    targets: np.ndarray[Any, Any],
    *,
    temperature: float = 1.0,
) -> float:
    """Compute mean cross-entropy negative log-likelihood."""
    probs = _softmax_rows(logits, temperature=temperature)
    y = _validate_targets(targets, probs.shape[0], probs.shape[1])
    chosen = np.clip(probs[np.arange(probs.shape[0]), y], _EPS, 1.0)
    return float(-np.mean(np.log(chosen)))


def fit_temperature(
    val_logits: np.ndarray[Any, Any],
    val_targets: np.ndarray[Any, Any],
    *,
    min_temp: float = _MIN_TEMPERATURE,
    max_temp: float = _MAX_TEMPERATURE,
) -> float:
    """Fit scalar temperature T minimizing validation NLL via golden-section search."""
    if min_temp <= 0.0 or max_temp <= min_temp:
        raise ValueError("Require 0 < min_temp < max_temp")
    _ = compute_nll(val_logits, val_targets, temperature=1.0)

    # Coarse log-spaced grid bracket prevents local plateaus on poorly scaled logits.
    grid = np.geomspace(min_temp, max_temp, num=81)
    losses = [compute_nll(val_logits, val_targets, temperature=float(t)) for t in grid]
    best_idx = int(np.argmin(losses))
    low = float(grid[max(0, best_idx - 1)])
    high = float(grid[min(len(grid) - 1, best_idx + 1)])

    inv_phi = (math.sqrt(5.0) - 1.0) / 2.0
    for _ in range(60):
        mid1 = high - inv_phi * (high - low)
        mid2 = low + inv_phi * (high - low)
        loss1 = compute_nll(val_logits, val_targets, temperature=mid1)
        loss2 = compute_nll(val_logits, val_targets, temperature=mid2)
        if loss1 <= loss2:
            high = mid2
        else:
            low = mid1
    return float(0.5 * (low + high))


def evaluate_calibration(
    logits: np.ndarray[Any, Any],
    targets: np.ndarray[Any, Any],
    *,
    temperature: float = 1.0,
    policy: SelectionPolicy | None = None,
    ece_bins: int = 10,
) -> CalibrationMetrics:
    """Compute accuracy, NLL, Brier score, ECE, and selective coverage/risk."""
    active_policy = policy or SelectionPolicy()
    probs = _softmax_rows(logits, temperature=temperature)
    n_samples, n_classes = probs.shape
    y = _validate_targets(targets, n_samples, n_classes)

    order = np.argsort(probs, axis=1)
    top1_idx = order[:, -1]
    top1_conf = probs[np.arange(n_samples), top1_idx]
    top2_conf = probs[np.arange(n_samples), order[:, -2]]
    margins = top1_conf - top2_conf
    correct = top1_idx == y

    chosen = np.clip(probs[np.arange(n_samples), y], _EPS, 1.0)
    nll = float(-np.mean(np.log(chosen)))

    one_hot = np.zeros_like(probs)
    one_hot[np.arange(n_samples), y] = 1.0
    brier = float(np.mean(np.sum((probs - one_hot) ** 2, axis=1)))

    edges = np.linspace(0.0, 1.0, ece_bins + 1)
    ece = 0.0
    for idx in range(ece_bins):
        lo, hi = float(edges[idx]), float(edges[idx + 1])
        mask = (top1_conf >= lo) & (top1_conf <= hi if idx == ece_bins - 1 else top1_conf < hi)
        count = int(np.sum(mask))
        if count > 0:
            bin_acc = float(np.mean(correct[mask]))
            bin_conf = float(np.mean(top1_conf[mask]))
            ece += (count / n_samples) * abs(bin_acc - bin_conf)

    accepted = (top1_conf >= active_policy.min_confidence) & (margins >= active_policy.min_margin)
    accepted_count = int(np.sum(accepted))
    coverage = accepted_count / n_samples
    if accepted_count > 0:
        acc_val = float(np.mean(correct[accepted]))
        accepted_accuracy: float | None = acc_val
        accepted_risk: float | None = 1.0 - acc_val
    else:
        accepted_accuracy = None
        accepted_risk = None

    return CalibrationMetrics(
        sample_count=n_samples,
        top1_accuracy=float(np.mean(correct)),
        nll=nll,
        brier=brier,
        ece=ece,
        coverage=coverage,
        accepted_accuracy=accepted_accuracy,
        accepted_risk=accepted_risk,
        abstained_count=n_samples - accepted_count,
    )


def compute_ood_rejection_rate(
    ood_logits: np.ndarray[Any, Any],
    *,
    temperature: float = 1.0,
    policy: SelectionPolicy | None = None,
) -> float:
    """Return fraction of OOD samples cleanly abstained under the active decision policy."""
    active_policy = policy or SelectionPolicy()
    probs = _softmax_rows(ood_logits, temperature=temperature)
    n_samples = probs.shape[0]
    order = np.argsort(probs, axis=1)
    top1_conf = probs[np.arange(n_samples), order[:, -1]]
    top2_conf = probs[np.arange(n_samples), order[:, -2]]
    margins = top1_conf - top2_conf
    rejected = (top1_conf < active_policy.min_confidence) | (margins < active_policy.min_margin)
    return float(np.mean(rejected))


def evaluate_paddy_gates(
    *,
    val_logits: np.ndarray[Any, Any],
    val_targets: np.ndarray[Any, Any],
    test_logits: np.ndarray[Any, Any],
    test_targets: np.ndarray[Any, Any],
    ood_logits: np.ndarray[Any, Any] | None,
    parity_max_abs_diff: float,
    p95_latency_ms: float,
    policy: SelectionPolicy | None = None,
    thresholds: GateThresholds | None = None,
) -> PaddyGateReport:
    """Fit validation temperature and verify all quantitative ADR-0001 go/no-go gates."""
    active_policy = policy or SelectionPolicy()
    active_thresholds = thresholds or GateThresholds()

    val_nll_before = compute_nll(val_logits, val_targets, temperature=1.0)
    temperature = fit_temperature(val_logits, val_targets)
    val_nll_after = compute_nll(val_logits, val_targets, temperature=temperature)

    uncal = evaluate_calibration(test_logits, test_targets, temperature=1.0, policy=active_policy)
    cal = evaluate_calibration(
        test_logits, test_targets, temperature=temperature, policy=active_policy
    )

    failed: list[str] = []
    if (
        cal.accepted_accuracy is None
        or cal.accepted_accuracy < active_thresholds.min_selective_accuracy
    ):
        failed.append("selective_accuracy_below_threshold")

    if ood_logits is not None and ood_logits.shape[0] > 0:
        ood_count = int(ood_logits.shape[0])
        ood_rate_val = compute_ood_rejection_rate(
            ood_logits, temperature=temperature, policy=active_policy
        )
        ood_rate: float | None = ood_rate_val
        if ood_rate_val < active_thresholds.min_ood_rejection_rate:
            failed.append("ood_rejection_below_threshold")
    else:
        ood_count = 0
        ood_rate = None
        failed.append("ood_evaluation_missing")

    if (
        not math.isfinite(parity_max_abs_diff)
        or parity_max_abs_diff > active_thresholds.max_parity_abs_diff
    ):
        failed.append("onnx_parity_exceeded")

    if not math.isfinite(p95_latency_ms) or p95_latency_ms > active_thresholds.max_p95_latency_ms:
        failed.append("cpu_latency_exceeded")

    return PaddyGateReport(
        passed=len(failed) == 0,
        failed_gates=tuple(failed),
        temperature=temperature,
        val_nll_before=val_nll_before,
        val_nll_after=val_nll_after,
        test_metrics_uncalibrated=uncal,
        test_metrics_calibrated=cal,
        ood_sample_count=ood_count,
        ood_rejection_rate=ood_rate,
        parity_max_abs_diff=parity_max_abs_diff,
        p95_latency_ms=p95_latency_ms,
        thresholds=active_thresholds,
    )
