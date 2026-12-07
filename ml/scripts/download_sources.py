#!/usr/bin/env python3
"""
SMS Sentinel - Reproducible Source Downloader (ml/scripts/download_sources.py)

Downloads remote Spanish SMS datasets declared in ml/data/sources.json,
verifies row counts and SHA-256 checksums, and writes deterministic outputs
under ml/data/raw/<source>/.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.request import Request, urlopen

import pandas as pd

DEFAULT_CONFIG_PATH = Path("ml/data/sources.json")
DEFAULT_TIMEOUT_SECONDS = 30


def compute_sha256(file_path: Path) -> str:
    """Compute hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_sources_config(config_path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load and validate the sources manifest JSON."""
    if not config_path.is_file():
        raise FileNotFoundError(f"Sources manifest not found: {config_path}")
    with config_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if "sources" not in data or not isinstance(data["sources"], (list, dict)):
        raise ValueError(f"Invalid sources manifest format in {config_path}")
    if isinstance(data["sources"], dict):
        data = {**data, "sources": list(data["sources"].values())}
    return data


def _resolve_download_url(
    source_entry: dict[str, Any], base_url: str | None
) -> str | None:
    url = source_entry.get("url")
    if not url:
        return None
    if base_url:
        filename = Path(source_entry["raw_path"]).name
        normalized_base = base_url if base_url.endswith("/") else f"{base_url}/"
        return urljoin(normalized_base, filename)
    return str(url)


def download_file(
    url: str, dest_path: Path, timeout: int = DEFAULT_TIMEOUT_SECONDS
) -> Path:
    """Download a single file atomically to dest_path."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    req = Request(url, headers={"User-Agent": "sms-sentinel-downloader/1.0"})
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")
    with urlopen(req, timeout=timeout) as resp:  # noqa: S310
        if getattr(resp, "status", 200) >= 400:
            raise RuntimeError(f"HTTP error {resp.status} downloading {url}")
        payload = resp.read()
    tmp_path.write_bytes(payload)
    tmp_path.replace(dest_path)
    return dest_path


def verify_downloaded_csv(
    file_path: Path,
    min_rows: int = 1,
    expected_sha256: str | None = None,
) -> dict[str, Any]:
    """Verify checksum and row count of a downloaded CSV source."""
    if not file_path.is_file():
        raise FileNotFoundError(f"Downloaded file missing: {file_path}")

    actual_sha256 = compute_sha256(file_path)
    if expected_sha256 and actual_sha256 != expected_sha256:
        raise ValueError(
            f"SHA-256 mismatch for {file_path}: expected {expected_sha256}, got {actual_sha256}"
        )

    df = pd.read_csv(file_path)
    row_count = len(df)
    if row_count < min_rows:
        raise ValueError(
            f"Row count check failed for {file_path}: expected >= {min_rows}, got {row_count}"
        )

    return {
        "path": str(file_path),
        "rows": row_count,
        "sha256": actual_sha256,
    }


def download_all_sources(
    config_path: Path = DEFAULT_CONFIG_PATH,
    output_root: Path | None = None,
    base_url: str | None = None,
    selected_sources: list[str] | None = None,
    timeout: int = DEFAULT_TIMEOUT_SECONDS,
) -> dict[str, dict[str, Any]]:
    """Download and verify all remote sources listed in sources.json."""
    config = load_sources_config(config_path)
    results: dict[str, dict[str, Any]] = {}

    for entry in config["sources"]:
        name = entry["name"]
        if not entry.get("raw_path"):
            continue
        if selected_sources and name not in selected_sources:
            continue

        download_url = _resolve_download_url(entry, base_url=base_url)
        if not download_url:
            continue

        raw_rel = Path(entry["raw_path"])
        dest_path = (output_root / raw_rel) if output_root else raw_rel

        download_file(download_url, dest_path, timeout=timeout)
        summary = verify_downloaded_csv(
            dest_path,
            min_rows=int(entry.get("min_rows", 1)),
            expected_sha256=entry.get("sha256"),
        )
        results[name] = summary

    return results


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Download and verify Spanish SMS sources."
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG_PATH)
    parser.add_argument("--output-root", type=Path, default=None)
    parser.add_argument("--base-url", type=str, default=None)
    parser.add_argument("--source", action="append", dest="sources", default=None)
    parser.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_SECONDS)
    args = parser.parse_args(argv)

    results = download_all_sources(
        config_path=args.config,
        output_root=args.output_root,
        base_url=args.base_url,
        selected_sources=args.sources,
        timeout=args.timeout,
    )
    print(json.dumps(results, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
