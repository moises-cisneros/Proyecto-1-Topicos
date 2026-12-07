"""Automatic source adapter discovery for SMS Sentinel data engineering."""

from __future__ import annotations

import importlib
import importlib.util
from pathlib import Path
from types import ModuleType


def discover_sources(
    sources_dir: Path | None = None,
    package_name: str = "ml.scripts.sources",
) -> list[ModuleType]:
    """Discover and import all source modules exposing ``NAME`` and ``load()``.

    Modules starting with ``_`` (including ``__init__.py``) are ignored.
    Results are sorted deterministically by ``module.NAME``.
    """
    base_dir = (
        Path(sources_dir)
        if sources_dir is not None
        else Path(__file__).resolve().parent
    )
    default_dir = Path(__file__).resolve().parent
    use_package_import = base_dir.resolve() == default_dir.resolve()

    discovered: list[ModuleType] = []
    for path in sorted(base_dir.glob("*.py")):
        if path.name.startswith("_"):
            continue

        if use_package_import:
            module = importlib.import_module(f"{package_name}.{path.stem}")
        else:
            spec = importlib.util.spec_from_file_location(
                f"_dynamic_source_{path.stem}", path
            )
            if spec is None or spec.loader is None:
                continue
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

        name = getattr(module, "NAME", None)
        loader = getattr(module, "load", None)
        if isinstance(name, str) and name.strip() and callable(loader):
            discovered.append(module)

    discovered.sort(key=lambda mod: mod.NAME)
    return discovered
