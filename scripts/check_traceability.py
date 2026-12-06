#!/usr/bin/env python3
"""Verify acceptance-criteria traceability in docs/trazabilidad.md against pytest."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable

DEFAULT_ROOT = Path(__file__).resolve().parent.parent
TRACEABILITY_REL_PATH = Path("docs/trazabilidad.md")
CLOSED_HUS_COMMENT_RE = re.compile(r"<!--\s*closed-hus:\s*([^>]+?)\s*-->", re.IGNORECASE)


def _parse_traceability_rows(content: str) -> list[tuple[int, str, str, str, str]]:
    """Return list of (line_no, hu, ca, criterion, test_ref) from markdown table."""
    rows: list[tuple[int, str, str, str, str]] = []
    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped.startswith("|"):
            continue
        cols = [col.strip() for col in stripped.split("|")[1:-1]]
        if len(cols) < 4:
            continue
        if all(set(col.replace(":", "").replace("-", "").strip()) == set() for col in cols):
            continue
        hu = cols[0].strip("`").strip()
        ca = cols[1].strip("`").strip()
        if hu.upper() in {"HU", "HU-NN"} and ca.upper() in {"CA", "CA-N"}:
            continue
        criterion = cols[2].strip()
        test_ref = cols[3].strip("`").strip()
        rows.append((line_no, hu, ca, criterion, test_ref))
    return rows


def _parse_closed_hus_comment(content: str) -> set[str]:
    match = CLOSED_HUS_COMMENT_RE.search(content)
    if not match:
        return set()
    return {item.strip() for item in match.group(1).split(",") if item.strip()}


def _collect_pytest_nodeids(repo_root: Path) -> tuple[set[str], str | None]:
    """Run pytest --collect-only -q in repo_root and return collected nodeids."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    if proc.returncode not in (0, 5):
        detail = (proc.stderr or proc.stdout).strip()
        return set(), f"pytest --collect-only failed (exit {proc.returncode}): {detail}"
    nodeids = {
        line.strip().replace("\\", "/")
        for line in proc.stdout.splitlines()
        if "::" in line
    }
    return nodeids, None


def _nodeid_exists(test_ref: str, collected: set[str]) -> bool:
    normalized = test_ref.replace("\\", "/")
    if normalized in collected:
        return True
    prefix = f"{normalized}["
    return any(node.startswith(prefix) for node in collected)


def check_traceability(
    repo_root: Path,
    closed_hus: Iterable[str] | None = None,
) -> list[str]:
    """Validate docs/trazabilidad.md and return a list of error messages."""
    trace_file = repo_root / TRACEABILITY_REL_PATH
    if not trace_file.exists():
        return [f"Missing traceability file: {TRACEABILITY_REL_PATH.as_posix()}"]

    content = trace_file.read_text(encoding="utf-8")
    rows = _parse_traceability_rows(content)
    if not rows:
        return [f"No traceability rows found in {TRACEABILITY_REL_PATH.as_posix()}"]

    errors: list[str] = []
    seen_keys: dict[tuple[str, str], int] = {}
    present_hus: set[str] = set()

    for line_no, hu, ca, _criterion, test_ref in rows:
        present_hus.add(hu)
        key = (hu, ca)
        if key in seen_keys:
            errors.append(
                f"{TRACEABILITY_REL_PATH.as_posix()}:{line_no}: duplicate row for "
                f"{hu} | {ca} (first seen on line {seen_keys[key]})"
            )
        else:
            seen_keys[key] = line_no

        if not test_ref or "::" not in test_ref:
            errors.append(
                f"{TRACEABILITY_REL_PATH.as_posix()}:{line_no}: row {hu} | {ca} "
                f"has invalid test reference '{test_ref}'"
            )

    required_closed = _parse_closed_hus_comment(content)
    if closed_hus:
        required_closed.update(item.strip() for item in closed_hus if item.strip())

    for hu in sorted(required_closed):
        if hu not in present_hus:
            errors.append(
                f"Closed user story {hu} has no traceability row in "
                f"{TRACEABILITY_REL_PATH.as_posix()}"
            )

    collected, collect_err = _collect_pytest_nodeids(repo_root)
    if collect_err:
        errors.append(collect_err)
        return errors

    for line_no, hu, ca, _criterion, test_ref in rows:
        if test_ref and "::" in test_ref and not _nodeid_exists(test_ref, collected):
            errors.append(
                f"{TRACEABILITY_REL_PATH.as_posix()}:{line_no}: row {hu} | {ca} "
                f"references missing test '{test_ref}'"
            )

    return errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check acceptance-criteria traceability.")
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT, help="Repository root.")
    parser.add_argument(
        "--closed-hu",
        action="append",
        default=[],
        help="Closed HU ID (e.g. HU-09) that must have at least one row.",
    )
    args = parser.parse_args(argv)

    errors = check_traceability(args.root.resolve(), closed_hus=args.closed_hu)
    if errors:
        print("[ERROR] Traceability verification failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("[OK] Traceability verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
