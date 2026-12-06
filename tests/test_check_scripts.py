"""Unit tests for scripts/check_traceability.py and scripts/check_docs.py."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACEABILITY_SCRIPT = ROOT / "scripts" / "check_traceability.py"
DOCS_SCRIPT = ROOT / "scripts" / "check_docs.py"


def _run_script(script: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def _create_valid_traceability_repo(repo: Path) -> None:
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "tests").mkdir(parents=True, exist_ok=True)
    (repo / "tests" / "test_sample.py").write_text(
        "def test_alpha():\n    assert True\n\n\ndef test_beta():\n    assert True\n",
        encoding="utf-8",
    )
    (repo / "docs" / "trazabilidad.md").write_text(
        "# Trazabilidad\n\n"
        "| HU | CA | Criterio | Prueba |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| HU-09 | CA-1 | Estructura monorepo | `tests/test_sample.py::test_alpha` |\n"
        "| HU-09 | CA-2 | Validacion basica | `tests/test_sample.py::test_beta` |\n",
        encoding="utf-8",
    )


def _create_valid_docs_repo(repo: Path) -> None:
    (repo / "docs").mkdir(parents=True, exist_ok=True)
    (repo / "apps" / "agent").mkdir(parents=True, exist_ok=True)
    (repo / "apps" / "api").mkdir(parents=True, exist_ok=True)
    (repo / "apps" / "web").mkdir(parents=True, exist_ok=True)
    (repo / "packages" / "pipeline").mkdir(parents=True, exist_ok=True)
    (repo / "scripts").mkdir(parents=True, exist_ok=True)

    (repo / "apps" / "agent" / "config.py").write_text(
        'import os\n'
        'LLM_BASE_URL = os.getenv("LLM_BASE_URL", "")\n'
        'LLM_API_KEY = os.getenv("LLM_API_KEY", "")\n'
        'LLM_MODEL = os.getenv("LLM_MODEL", "")\n'
        'PREDICT_BASE_URL = os.getenv("PREDICT_BASE_URL", "")\n',
        encoding="utf-8",
    )
    (repo / ".env.example").write_text(
        "DB_PORT=5439\n"
        "API_PORT=8090\n"
        "WEB_PORT=3090\n"
        "AGENT_PORT=8091\n"
        "LLM_BASE_URL=\n"
        "LLM_API_KEY=\n"
        "LLM_MODEL=\n"
        "PREDICT_BASE_URL=http://api:8000\n",
        encoding="utf-8",
    )
    (repo / "docker-compose.yml").write_text(
        "services:\n"
        "  db:\n    ports:\n      - '5439:5432'\n"
        "  api:\n    ports:\n      - '8090:8000'\n"
        "  agent:\n    ports:\n      - '8091:8000'\n"
        "  web:\n    ports:\n      - '3090:80'\n",
        encoding="utf-8",
    )
    ports_doc = (
        "Puertos: `3090`, `8090`, `8091`, `5439`.\n"
        "Rutas: `apps/agent/config.py`, `packages/pipeline/`.\n"
    )
    for name in ("AGENTS.md", "README.md", "ARCHITECTURE.md", "CONTRIBUTING.md"):
        (repo / name).write_text(ports_doc, encoding="utf-8")
    (repo / "docs" / "informe_tecnico.md").write_text(
        "Informe: `apps/api/`, `apps/web/`.\n",
        encoding="utf-8",
    )


def test_check_traceability_passes_on_valid_repo(tmp_path: Path) -> None:
    _create_valid_traceability_repo(tmp_path)
    result = _run_script(TRACEABILITY_SCRIPT, ["--root", str(tmp_path)])
    assert result.returncode == 0, result.stderr + result.stdout


def test_check_traceability_fails_when_test_is_missing(tmp_path: Path) -> None:
    _create_valid_traceability_repo(tmp_path)
    (tmp_path / "docs" / "trazabilidad.md").write_text(
        "| HU | CA | Criterio | Prueba |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| HU-09 | CA-1 | Estructura monorepo | `tests/test_sample.py::test_alpha` |\n"
        "| HU-09 | CA-2 | Prueba inexistente | `tests/test_sample.py::test_no_existe` |\n",
        encoding="utf-8",
    )
    result = _run_script(TRACEABILITY_SCRIPT, ["--root", str(tmp_path)])
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "HU-09" in combined
    assert "CA-2" in combined
    assert "test_no_existe" in combined


def test_check_traceability_fails_on_duplicate_rows(tmp_path: Path) -> None:
    _create_valid_traceability_repo(tmp_path)
    (tmp_path / "docs" / "trazabilidad.md").write_text(
        "| HU | CA | Criterio | Prueba |\n"
        "| :--- | :--- | :--- | :--- |\n"
        "| HU-09 | CA-1 | Estructura monorepo | `tests/test_sample.py::test_alpha` |\n"
        "| HU-09 | CA-1 | Duplicada | `tests/test_sample.py::test_beta` |\n",
        encoding="utf-8",
    )
    result = _run_script(TRACEABILITY_SCRIPT, ["--root", str(tmp_path)])
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "HU-09" in combined
    assert "CA-1" in combined


def test_check_traceability_fails_when_closed_hu_has_no_rows(tmp_path: Path) -> None:
    _create_valid_traceability_repo(tmp_path)
    result = _run_script(
        TRACEABILITY_SCRIPT,
        ["--root", str(tmp_path), "--closed-hu", "HU-10"],
    )
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "HU-10" in combined


def test_check_docs_passes_on_valid_repo(tmp_path: Path) -> None:
    _create_valid_docs_repo(tmp_path)
    result = _run_script(DOCS_SCRIPT, ["--root", str(tmp_path)])
    assert result.returncode == 0, result.stderr + result.stdout


def test_check_docs_fails_on_port_mismatch_between_compose_and_readme(tmp_path: Path) -> None:
    _create_valid_docs_repo(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8").replace("3090", "3000"),
        encoding="utf-8",
    )
    result = _run_script(DOCS_SCRIPT, ["--root", str(tmp_path)])
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "docker-compose.yml" in combined
    assert "README.md" in combined


def test_check_docs_fails_on_nonexistent_backticked_path_with_file_and_line(tmp_path: Path) -> None:
    _create_valid_docs_repo(tmp_path)
    readme = tmp_path / "README.md"
    readme.write_text(
        readme.read_text(encoding="utf-8") + "\nVer `apps/no_existe/archivo.py`.\n",
        encoding="utf-8",
    )
    result = _run_script(DOCS_SCRIPT, ["--root", str(tmp_path)])
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "README.md" in combined
    assert ":3" in combined or "linea 3" in combined.lower() or "line 3" in combined.lower()


def test_check_docs_fails_when_config_env_var_missing_in_env_example(tmp_path: Path) -> None:
    _create_valid_docs_repo(tmp_path)
    cfg = tmp_path / "apps" / "agent" / "config.py"
    cfg.write_text(
        cfg.read_text(encoding="utf-8") + '\nNEW_SECRET = os.getenv("UNDECLARED_VAR", "")\n',
        encoding="utf-8",
    )
    result = _run_script(DOCS_SCRIPT, ["--root", str(tmp_path)])
    combined = result.stdout + result.stderr
    assert result.returncode != 0
    assert "UNDECLARED_VAR" in combined
    assert ".env.example" in combined
