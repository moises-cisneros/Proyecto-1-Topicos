#!/usr/bin/env python3
"""Unit tests for sources.json and ml/data/MANIFEST.md consistency (HU-14)."""

from __future__ import annotations

import importlib
import json
from pathlib import Path

from ml.scripts.data_schema import ORIGINS

ROOT = Path(__file__).resolve().parent.parent
SOURCES_JSON = ROOT / "ml/data/sources.json"
MANIFEST_MD = ROOT / "ml/data/MANIFEST.md"


def test_sources_manifest_entries_exist_and_declare_license():
    assert SOURCES_JSON.is_file(), f"Missing {SOURCES_JSON}"
    assert MANIFEST_MD.is_file(), f"Missing {MANIFEST_MD}"

    payload = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    sources = [e for e in payload.get("sources", {}).values() if e.get("raw_path")]
    assert len(sources) >= 3, (
        "Expected at least imc25, tanaos, and synthetic_bo in sources.json"
    )

    manifest_text = MANIFEST_MD.read_text(encoding="utf-8")

    for entry in sources:
        name = entry["name"]
        assert entry.get("license"), f"Source '{name}' must declare a license"
        assert entry.get("origin") in ORIGINS, (
            f"Source '{name}' has invalid origin: {entry.get('origin')}"
        )
        assert int(entry.get("max_rows", 0)) > 0, (
            f"Source '{name}' must declare positive max_rows cap"
        )

        adapter = importlib.import_module(f"ml.scripts.sources.{name}")
        assert getattr(adapter, "NAME", None) == name
        assert callable(getattr(adapter, "load", None))

        raw_path = ROOT / entry["raw_path"]
        assert raw_path.is_file(), f"Raw file for '{name}' missing at {raw_path}"

        assert name in manifest_text, f"Source '{name}' missing from MANIFEST.md"
        assert entry["license"] in manifest_text, (
            f"License '{entry['license']}' for '{name}' missing from MANIFEST.md"
        )
