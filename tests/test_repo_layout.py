"""Valida la estructura de monorepo: apps/, packages/ y ml/."""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_expected_directories_exist():
    for rel in [
        "apps/web",
        "apps/api",
        "packages/pipeline",
        "ml/data",
        "ml/models",
        "ml/notebooks",
        "ml/scripts",
    ]:
        assert (ROOT / rel).is_dir(), f"{rel} debe existir"


def test_legacy_directories_do_not_exist():
    for rel in ["packages/web", "packages/api"]:
        assert not (ROOT / rel).exists(), f"{rel} no debe existir"


def test_pnpm_workspace_points_to_apps():
    content = (ROOT / "pnpm-workspace.yaml").read_text(encoding="utf-8")
    assert "'apps/*'" in content
    assert "'packages/*'" not in content
