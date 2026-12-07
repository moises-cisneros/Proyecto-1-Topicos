#!/usr/bin/env python3
"""Verify documentation consistency: ports, backticked repo paths, and config env vars."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

EXPECTED_PORTS = ("3090", "8090", "8091", "5439")
PORT_FILES = (
    "AGENTS.md",
    "README.md",
    "ARCHITECTURE.md",
    "docker-compose.yml",
    ".env.example",
)
PATH_CHECK_DOCS = (
    "README.md",
    "ARCHITECTURE.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "docs/informe_tecnico.md",
    "docs/informe_agente.md",
    "QUICKSTART.md",
)
REPO_PATH_PREFIXES = (
    "apps/",
    "packages/",
    "ml/",
    "scripts/",
    "tests/",
    "docs/",
    "resources/",
    ".github/",
)

BACKTICK_RE = re.compile(r"`([^`\n]+)`")
ENV_VAR_CALL_RE = re.compile(
    r"""os\.(?:getenv|environ\.get)\(\s*["']([A-Z0-9_]+)["']|os\.environ\[\s*["']([A-Z0-9_]+)["']\s*\]"""
)
ENV_EXAMPLE_KEY_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=")


def _check_ports(repo_root: Path) -> list[str]:
    errors: list[str] = []
    contents: dict[str, str] = {}
    for rel in PORT_FILES:
        path = repo_root / rel
        if not path.exists():
            errors.append(f"Missing required file for port check: {rel}")
        else:
            contents[rel] = path.read_text(encoding="utf-8")

    for port in EXPECTED_PORTS:
        port_re = re.compile(rf"(?<!\d){re.escape(port)}(?!\d)")
        present_in = [rel for rel, text in contents.items() if port_re.search(text)]
        missing_in = [rel for rel, text in contents.items() if not port_re.search(text)]
        if missing_in:
            present_str = ", ".join(present_in) if present_in else "none"
            missing_str = ", ".join(missing_in)
            errors.append(
                f"Port {port} mismatch: present in [{present_str}], missing in [{missing_str}]"
            )
    return errors


def _looks_like_repo_path(token: str) -> bool:
    if not token or any(ch in token for ch in (" ", "\t", "<", ">", "*", "=")):
        return False
    if token.startswith(("http://", "https://", "/")):
        return False
    return token.startswith(REPO_PATH_PREFIXES)


def _check_doc_paths(repo_root: Path) -> list[str]:
    errors: list[str] = []
    for rel in PATH_CHECK_DOCS:
        doc_path = repo_root / rel
        if not doc_path.exists():
            errors.append(f"Missing documentation file: {rel}")
            continue
        in_fence = False
        for line_no, line in enumerate(
            doc_path.read_text(encoding="utf-8").splitlines(), start=1
        ):
            if line.strip().startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence:
                continue
            for match in BACKTICK_RE.finditer(line):
                token = match.group(1).strip()
                if not _looks_like_repo_path(token):
                    continue
                target = repo_root / token.rstrip("/")
                if not target.exists():
                    errors.append(
                        f"{rel}:{line_no}: referenced repository path '{token}' does not exist"
                    )
    return errors


def _find_config_files(repo_root: Path) -> list[Path]:
    candidates: list[Path] = []
    if (repo_root / "config.py").is_file():
        candidates.append(repo_root / "config.py")
    for base in ("apps", "packages"):
        base_dir = repo_root / base
        if base_dir.is_dir():
            candidates.extend(sorted(base_dir.glob("*/config.py")))
    return candidates


def _check_config_env_vars(repo_root: Path) -> list[str]:
    env_example = repo_root / ".env.example"
    if not env_example.exists():
        return ["Missing .env.example for config variable check."]

    declared_vars: set[str] = set()
    for line in env_example.read_text(encoding="utf-8").splitlines():
        match = ENV_EXAMPLE_KEY_RE.match(line)
        if match:
            declared_vars.add(match.group(1))

    errors: list[str] = []
    for cfg_path in _find_config_files(repo_root):
        rel_cfg = cfg_path.relative_to(repo_root).as_posix()
        text = cfg_path.read_text(encoding="utf-8")
        for match in ENV_VAR_CALL_RE.finditer(text):
            var_name = match.group(1) or match.group(2)
            if var_name and var_name not in declared_vars:
                errors.append(
                    f"{rel_cfg}: environment variable '{var_name}' is missing from .env.example"
                )
    return errors


def check_docs(repo_root: Path) -> list[str]:
    """Run all documentation consistency checks and return error messages."""
    return [
        *_check_ports(repo_root),
        *_check_doc_paths(repo_root),
        *_check_config_env_vars(repo_root),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check documentation consistency.")
    parser.add_argument(
        "--root", type=Path, default=DEFAULT_ROOT, help="Repository root."
    )
    args = parser.parse_args(argv)

    errors = check_docs(args.root.resolve())
    if errors:
        print("[ERROR] Documentation consistency check failed:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print("[OK] Documentation consistency check passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
