"""Regenerate the OpenAPI snapshots in docs/contracts/ for the applications that exist.

Usage: python scripts/export_contracts.py
"""

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for entry in (ROOT, ROOT / "packages", ROOT / "apps", ROOT / "scripts"):
    if str(entry) not in sys.path:
        sys.path.insert(0, str(entry))

from contract_map import APPS  # noqa: E402


def load_app(main_module: str):
    """Return the FastAPI app of a module, or None when the module does not exist yet."""
    try:
        return importlib.import_module(main_module).app
    except ModuleNotFoundError as exc:
        if exc.name == main_module or main_module.startswith(f"{exc.name}."):
            return None
        raise


def render(app) -> str:
    return (
        json.dumps(app.openapi(), indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    )


def main() -> int:
    for spec in APPS.values():
        app = load_app(spec.main_module)
        if app is None:
            print(f"[skip] {spec.name}: module {spec.main_module} does not exist yet")
            continue
        spec.snapshot.parent.mkdir(parents=True, exist_ok=True)
        spec.snapshot.write_text(render(app), encoding="utf-8", newline="\n")
        print(f"[ok] {spec.name}: {spec.snapshot.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
