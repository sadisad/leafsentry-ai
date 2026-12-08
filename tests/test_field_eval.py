from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

import pytest

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "evaluate_field_set.py"


def _load_module() -> Any:
    spec = importlib.util.spec_from_file_location("evaluate_field_set", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_discover_labeled_and_ood_images(tmp_path: Path) -> None:
    mod = _load_module()
    in_dir = tmp_path / "in_dist"
    (in_dir / "blast").mkdir(parents=True)
    (in_dir / "normal").mkdir(parents=True)
    (in_dir / "blast" / "a.jpg").write_bytes(b"fake")
    (in_dir / "blast" / "ignore.txt").write_text("nope", encoding="utf-8")
    (in_dir / "normal" / "b.png").write_bytes(b"fake")

    ood_dir = tmp_path / "ood"
    ood_dir.mkdir()
    (ood_dir / "cabai.webp").write_bytes(b"fake")

    records = mod.discover_labeled_images(in_dir)
    assert [(lbl, p.name) for lbl, p in records] == [("blast", "a.jpg"), ("normal", "b.png")]
    assert [p.name for p in mod.discover_ood_images(ood_dir)] == ["cabai.webp"]


def test_evaluate_field_records_passes_protocol_gates(tmp_path: Path) -> None:
    mod = _load_module()
    records = [
        ("blast", tmp_path / "blast_1.jpg"),
        ("blast", tmp_path / "blast_2.jpg"),
        ("normal", tmp_path / "normal_1.jpg"),
        ("normal", tmp_path / "normal_2.jpg"),
        ("tungro", tmp_path / "tungro_1.jpg"),
    ]
    ood_paths = [tmp_path / "cabai_1.jpg", tmp_path / "jagung_1.jpg"]

    def fake_predict(path: Path) -> dict[str, Any]:
        if path.name.startswith(("cabai", "jagung")):
            return {
                "decision": "abstained",
                "prediction": None,
                "confidence": 0.17,
                "margin": 0.01,
                "latency_ms": 22.0,
                "quality": {"passed": True, "findings": []},
                "abstention_reasons": ["low_confidence"],
            }
        label = path.name.split("_", 1)[0]
        return {
            "decision": "accepted",
            "prediction": label,
            "confidence": 0.96,
            "margin": 0.92,
            "latency_ms": 25.0,
            "quality": {"passed": True, "findings": []},
            "abstention_reasons": [],
        }

    report = mod.evaluate_field_records(
        crop="paddy",
        in_dist_records=records,
        ood_paths=ood_paths,
        predict_fn=fake_predict,
    )
    assert report["all_gates_passed"] is True
    assert report["in_distribution"]["quality_pass_rate"] == 1.0
    assert report["in_distribution"]["selective_accuracy"] == 1.0
    assert report["in_distribution"]["coverage_on_quality_passed"] == 1.0
    assert report["ood"]["rejection_rate"] == 1.0


def test_evaluate_field_records_fails_on_quality_and_ood_regressions(tmp_path: Path) -> None:
    mod = _load_module()
    records = [
        ("blast", tmp_path / "dark_1.jpg"),
        ("blast", tmp_path / "blast_2.jpg"),
    ]
    ood_paths = [tmp_path / "cabai_1.jpg"]

    def fake_predict(path: Path) -> dict[str, Any]:
        if path.name == "dark_1.jpg":
            return {
                "decision": "abstained",
                "prediction": None,
                "confidence": None,
                "margin": None,
                "latency_ms": 5.0,
                "quality": {"passed": False, "findings": ["underexposed"]},
                "abstention_reasons": ["quality_gate_failed"],
            }
        if path.name == "cabai_1.jpg":
            return {
                "decision": "accepted",
                "prediction": "blast",
                "confidence": 0.88,
                "margin": 0.70,
                "latency_ms": 20.0,
                "quality": {"passed": True, "findings": []},
                "abstention_reasons": [],
            }
        return {
            "decision": "accepted",
            "prediction": "normal",
            "confidence": 0.91,
            "margin": 0.80,
            "latency_ms": 18.0,
            "quality": {"passed": True, "findings": []},
            "abstention_reasons": [],
        }

    report = mod.evaluate_field_records(
        crop="paddy",
        in_dist_records=records,
        ood_paths=ood_paths,
        predict_fn=fake_predict,
    )
    assert report["all_gates_passed"] is False
    assert report["gates"]["quality_pass_rate"] is False
    assert report["gates"]["selective_accuracy"] is False
    assert report["gates"]["ood_rejection_rate"] is False
    assert report["in_distribution"]["quality_findings"] == {"underexposed": 1}


def test_discover_raises_on_empty_dir(tmp_path: Path) -> None:
    mod = _load_module()
    with pytest.raises(ValueError, match="No labeled images"):
        mod.discover_labeled_images(tmp_path)
