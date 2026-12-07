"""Pruebas de tokens de diseno y reglas de movimiento (HU-28, apps/web/DESIGN.md).

Calcula el contraste WCAG 2.1 de los pares de la seccion 3.6 a partir de
`apps/web/src/styles/tokens.css` (4.5 para texto y 3 para interfaz) y verifica que el
codigo de `apps/web/src` no use degradados, que ninguna transicion o animacion supere
los limites de la seccion 4.1 y que no existan `@keyframes` decorativos.
"""

import re
from pathlib import Path

import pytest

WEB_SRC = Path(__file__).resolve().parent.parent / "apps" / "web" / "src"
TOKENS_CSS = WEB_SRC / "styles" / "tokens.css"

TEXT_MIN = 4.5
UI_MIN = 3.0
MAX_TRANSITION_MS = 150
MAX_ANY_MOTION_MS = 200


def _parse_block(css: str, selector_pattern: str) -> dict:
    match = re.search(selector_pattern + r"\s*\{(.*?)\}", css, re.S)
    assert match, f"No se encontro el bloque {selector_pattern} en tokens.css"
    return dict(re.findall(r"--([a-z0-9-]+):\s*([^;]+);", match.group(1)))


def _load_modes() -> dict:
    css = TOKENS_CSS.read_text(encoding="utf-8")
    dark = _parse_block(css, r":root")
    light_overrides = _parse_block(css, r"html\.light,\s*body\.theme-light")
    return {"dark": dark, "light": {**dark, **light_overrides}}


def _resolve(mode_tokens: dict, name: str) -> str:
    value = mode_tokens[name].strip()
    ref = re.fullmatch(r"var\(--([a-z0-9-]+)\)", value)
    return _resolve(mode_tokens, ref.group(1)) if ref else value


def _luminance(hex_color: str) -> float:
    hex_color = hex_color.lstrip("#")
    channels = [int(hex_color[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels
    ]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def _contrast(fg: str, bg: str) -> float:
    l1, l2 = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (l1 + 0.05) / (l2 + 0.05)


def _color(modes: dict, mode: str, token: str) -> str:
    return token if token.startswith("#") else _resolve(modes[mode], token)


# (primer plano, fondo, minimo, modos), segun la tabla de la seccion 3.6 de DESIGN.md.
PAIRS = [
    ("text-primary", "canvas", TEXT_MIN, ("dark", "light")),
    ("text-primary", "card", TEXT_MIN, ("dark", "light")),
    ("text-secondary", "card", TEXT_MIN, ("dark", "light")),
    ("text-muted", "canvas", TEXT_MIN, ("dark", "light")),
    ("text-muted", "card", TEXT_MIN, ("light",)),
    ("link", "canvas", TEXT_MIN, ("dark",)),
    ("link", "card", TEXT_MIN, ("light",)),
    ("#ffffff", "primary", TEXT_MIN, ("dark", "light")),
    ("#ffffff", "danger", TEXT_MIN, ("dark", "light")),
    ("threat-text", "threat-fill", TEXT_MIN, ("dark", "light")),
    ("safe-text", "safe-fill", TEXT_MIN, ("dark", "light")),
    ("border-control", "card", UI_MIN, ("dark", "light")),
    ("threat-border", "card", UI_MIN, ("dark",)),
    ("focus", "card", UI_MIN, ("dark",)),
    ("focus", "canvas", UI_MIN, ("light",)),
]

CASES = [(fg, bg, minimum, mode) for fg, bg, minimum, modes in PAIRS for mode in modes]


@pytest.mark.parametrize("fg,bg,minimum,mode", CASES)
def test_contrast_pairs_meet_threshold(fg, bg, minimum, mode):
    """Cada par de la seccion 3.6 cumple su umbral en el modo indicado."""
    modes = _load_modes()
    ratio = _contrast(_color(modes, mode, fg), _color(modes, mode, bg))
    assert ratio >= minimum, (
        f"{fg} sobre {bg} ({mode}) da {ratio:.2f}, minimo {minimum}"
    )


def test_contrast_matches_documented_values():
    """El calculo coincide con la relacion documentada en DESIGN.md (control de la formula)."""
    modes = _load_modes()
    ratio = _contrast(
        _color(modes, "dark", "text-primary"), _color(modes, "dark", "canvas")
    )
    assert round(ratio, 2) == 14.26


def test_threat_red_never_used_as_text_or_button_color():
    """#ef233c queda solo como borde de amenaza: ni texto ni relleno de accion."""
    modes = _load_modes()
    for mode in ("dark", "light"):
        tokens = modes[mode]
        assert _resolve(tokens, "threat-border") == "#ef233c"
        for name in ("threat-text", "danger", "danger-hover", "primary", "link"):
            assert _resolve(tokens, name) != "#ef233c", (
                f"{name} no puede ser #ef233c ({mode})"
            )


def _src_files(*suffixes):
    return [
        p
        for p in WEB_SRC.rglob("*")
        if p.is_file() and p.suffix in suffixes and "__tests__" not in p.parts
    ]


def test_no_gradients_in_web_src():
    """El codigo de apps/web/src no contiene degradados."""
    offenders = [
        str(p.relative_to(WEB_SRC))
        for p in _src_files(".css", ".ts", ".tsx")
        if re.search(r"gradient", p.read_text(encoding="utf-8"), re.I)
    ]
    assert not offenders, f"Degradados prohibidos (DESIGN.md 4.1) en: {offenders}"


def test_no_decorative_keyframes_in_web_src():
    """No existen @keyframes propios (ni brillo, ni pulso, ni deslizamientos)."""
    offenders = [
        str(p.relative_to(WEB_SRC))
        for p in _src_files(".css")
        if "@keyframes" in p.read_text(encoding="utf-8")
    ]
    assert not offenders, f"@keyframes decorativos en: {offenders}"


def test_no_decorative_animation_classes_in_components():
    """Los componentes no usan zoom de entrada, deslizamientos, rebotes ni pulsos."""
    forbidden = re.compile(
        r"zoom-in|zoom-out|slide-in|slide-out|animate-bounce|animate-pulse|animate-ping"
    )
    offenders = [
        str(p.relative_to(WEB_SRC))
        for p in _src_files(".tsx", ".ts", ".css")
        if forbidden.search(p.read_text(encoding="utf-8"))
    ]
    assert not offenders, f"Animaciones decorativas en: {offenders}"


def test_motion_durations_within_design_limits():
    """Transiciones hasta 150 ms y ninguna animacion o transicion mayor a 200 ms."""
    offenders = []
    for path in _src_files(".css", ".ts", ".tsx"):
        text = path.read_text(encoding="utf-8")
        for value in re.findall(r"(?<![\w-])duration-(\d+)", text):
            if int(value) > MAX_TRANSITION_MS:
                offenders.append(f"{path.name}: duration-{value}")
        for value, unit in re.findall(
            r"(?:transition|animation)[^;{}\n]*?(\d*\.?\d+)(ms|s)\b", text
        ):
            ms = float(value) * (1000 if unit == "s" else 1)
            if ms > MAX_ANY_MOTION_MS:
                offenders.append(f"{path.name}: {value}{unit}")
    assert not offenders, f"Movimiento fuera de DESIGN.md 4.1: {offenders}"


def test_global_css_has_no_unconditional_motion_kill():
    """index.css y tokens.css no anulan toda transicion fuera de prefers-reduced-motion."""
    for name in ("index.css", "styles/tokens.css"):
        text = (WEB_SRC / name).read_text(encoding="utf-8")
        outside = text.split("@media (prefers-reduced-motion: reduce)", 1)[0]
        assert "transition: none !important" not in outside, name
