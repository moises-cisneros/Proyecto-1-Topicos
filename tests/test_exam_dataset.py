"""Offline integrity and leakage tests for the SMS Sentinel exam datasets."""

from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXAM_DIR = ROOT / "ml" / "data" / "exam"
EXAM_MODEL_CSV = EXAM_DIR / "exam_model.csv"
EXAM_AGENT_JSON = EXAM_DIR / "exam_agent.json"
THRESHOLDS_JSON = EXAM_DIR / "thresholds.json"

LEAKAGE_DIRS = (
    ROOT / "ml" / "data" / "processed",
    ROOT / "ml" / "data" / "raw",
    ROOT / "ml" / "data" / "challenge",
)


def _normalize_text(text: str) -> str:
    return " ".join(text.lower().split())


def test_exam_model_csv_schema_and_counts() -> None:
    """Verify schema, allowed values, balance, and minimum counts in exam_model.csv."""
    assert EXAM_MODEL_CSV.exists(), "exam_model.csv must exist"

    with EXAM_MODEL_CSV.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == [
            "id",
            "text",
            "label",
            "category",
            "difficulty",
            "reserved",
        ]
        rows = list(reader)

    assert len(rows) >= 60, f"Expected at least 60 model rows, found {len(rows)}"

    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids)), "Duplicate IDs found in exam_model.csv"

    spam_count = 0
    ham_count = 0
    demo_count = 0
    normalized_texts: list[str] = []

    for row in rows:
        assert row["text"].strip(), f"Empty text for row {row['id']}"
        assert row["label"] in {"spam", "ham"}, f"Invalid label in {row['id']}"
        assert row["difficulty"] in {"easy", "medium", "hard"}, (
            f"Invalid difficulty in {row['id']}"
        )
        assert row["reserved"] in {"exam", "demo"}, f"Invalid reserved in {row['id']}"
        assert row["category"].strip(), f"Empty category in {row['id']}"

        if row["label"] == "spam":
            spam_count += 1
        else:
            ham_count += 1

        if row["reserved"] == "demo":
            demo_count += 1

        normalized_texts.append(_normalize_text(row["text"]))

    assert len(normalized_texts) == len(set(normalized_texts)), (
        "Duplicate normalized texts found inside exam_model.csv"
    )
    assert spam_count == ham_count, (
        f"Expected balanced spam/ham, got spam={spam_count}, ham={ham_count}"
    )
    assert demo_count >= 8, f"Expected at least 8 demo model items, got {demo_count}"


def test_exam_model_no_leakage_against_existing_datasets() -> None:
    """Ensure zero normalized text overlap with processed, raw, or challenge CSVs."""
    with EXAM_MODEL_CSV.open("r", encoding="utf-8", newline="") as fh:
        exam_texts = {_normalize_text(row["text"]) for row in csv.DictReader(fh)}

    existing_texts: set[str] = set()
    for base_dir in LEAKAGE_DIRS:
        for csv_path in base_dir.rglob("*.csv"):
            with csv_path.open("r", encoding="utf-8", newline="") as fh:
                reader = csv.DictReader(fh)
                if reader.fieldnames and "text" in reader.fieldnames:
                    for row in reader:
                        if row.get("text"):
                            existing_texts.add(_normalize_text(row["text"]))

    overlap = exam_texts & existing_texts
    assert not overlap, f"Leakage detected with existing datasets: {overlap}"


def test_exam_agent_json_schema_and_counts() -> None:
    """Verify schema, route coverage, multi-turn history, and demo count in exam_agent.json."""
    assert EXAM_AGENT_JSON.exists(), "exam_agent.json must exist"

    payload = json.loads(EXAM_AGENT_JSON.read_text(encoding="utf-8"))
    assert payload.get("version") == 1
    cases = payload.get("cases")
    assert isinstance(cases, list)
    assert len(cases) >= 24, f"Expected at least 24 agent cases, found {len(cases)}"

    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "Duplicate case IDs in exam_agent.json"

    route_counts: dict[str, int] = {
        "analyze": 0,
        "question": 0,
        "missing_info": 0,
        "out_of_scope": 0,
    }
    analyze_labels: set[str] = set()
    multi_turn_count = 0
    demo_count = 0

    for case in cases:
        assert set(case.keys()) == {
            "id",
            "prompt",
            "history",
            "expected_route",
            "expected_label",
            "reserved",
            "notes",
        }, f"Unexpected keys in {case.get('id')}"

        assert isinstance(case["prompt"], str) and case["prompt"].strip()
        assert case["expected_route"] in route_counts
        assert case["reserved"] in {"exam", "demo"}
        assert isinstance(case["notes"], str)

        history = case["history"]
        assert isinstance(history, list)
        if history:
            multi_turn_count += 1
            for turn in history:
                assert turn.get("role") in {"user", "agent"}
                assert isinstance(turn.get("content"), str) and turn["content"].strip()

        route = case["expected_route"]
        route_counts[route] += 1

        if route == "analyze":
            assert case["expected_label"] in {"spam", "ham"}
            analyze_labels.add(case["expected_label"])
        else:
            assert case["expected_label"] is None

        if case["reserved"] == "demo":
            demo_count += 1

    assert route_counts["analyze"] >= 10
    assert analyze_labels == {"spam", "ham"}
    assert route_counts["question"] >= 5
    assert route_counts["missing_info"] >= 4
    assert route_counts["out_of_scope"] >= 4
    assert multi_turn_count >= 2
    assert demo_count >= 6


def test_thresholds_json_exists_and_valid() -> None:
    """Verify thresholds.json has valid numeric bounds."""
    assert THRESHOLDS_JSON.exists(), "thresholds.json must exist"
    data = json.loads(THRESHOLDS_JSON.read_text(encoding="utf-8"))
    for key in ("model_f1_spam_min", "agent_route_accuracy_min"):
        assert key in data
        assert isinstance(data[key], (int, float))
        assert 0.0 < data[key] <= 1.0
