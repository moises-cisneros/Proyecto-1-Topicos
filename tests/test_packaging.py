"""Pruebas de empaquetado instalable para el paquete `pipeline` (HU-10)."""

import os
import subprocess
import sys
import tomllib
from pathlib import Path

import joblib
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parent.parent


def test_pyproject_configures_pipeline_package():
    """Valida que pyproject.toml declare el paquete `pipeline` desde `packages`."""
    pyproject_path = ROOT / "pyproject.toml"
    assert pyproject_path.is_file(), "Debe existir pyproject.toml en la raíz"

    data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    project = data["project"]
    assert project["name"] == "pipeline"
    assert "3.12" in project["requires-python"]

    deps = " ".join(project["dependencies"])
    for pkg in ("scikit-learn", "pandas", "numpy", "joblib", "nltk"):
        assert pkg in deps, f"Falta dependencia {pkg} en pyproject.toml"

    find_cfg = data["tool"]["setuptools"]["packages"]["find"]
    assert find_cfg["where"] == ["packages"]
    assert "pipeline*" in find_cfg["include"]


def test_requirements_references_editable_package():
    """Valida que requirements.txt referencie `-e .`."""
    lines = [
        line.strip()
        for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert "-e ." in lines


def test_import_pipeline_from_temp_directory(tmp_path):
    """Importa `pipeline` desde un directorio temporal en un subproceso limpio."""
    env = {k: v for k, v in os.environ.items() if k.upper() != "PYTHONPATH"}
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import pipeline, pipeline.nlp, pipeline.models; "
                "from pipeline.nlp.pipeline_builder import build_sms_pipeline; "
                "assert pipeline.__file__"
            ),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, (
        f"Fallo al importar `pipeline` desde {tmp_path}:\n"
        f"STDOUT: {proc.stdout}\nSTDERR: {proc.stderr}"
    )


def test_no_sys_path_in_owned_modules():
    """Verifica que no queden manipulaciones de `sys.path` en `packages/` ni `scripts/generate_presentation.py`."""
    targets = list((ROOT / "packages").rglob("*.py")) + [
        ROOT / "scripts" / "generate_presentation.py"
    ]
    offenders = [
        str(py_file.relative_to(ROOT))
        for py_file in targets
        if "sys.path" in py_file.read_text(encoding="utf-8")
    ]

    assert not offenders, f"Se encontraron usos residuales de sys.path: {offenders}"


def test_serialized_joblib_loads_as_single_pipeline():
    """Verifica que el artefacto .joblib existente cargue como un único sklearn Pipeline."""
    model_path = ROOT / "ml" / "models" / "spam_detector_pipeline.joblib"
    if not model_path.exists():
        return

    loaded = joblib.load(model_path)
    assert isinstance(loaded, Pipeline)
