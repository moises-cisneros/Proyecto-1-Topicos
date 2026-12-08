"""
SMS Sentinel - Agent defense deck generator (final project).

Builds a four-slide deck for the two-minute agent defense, in light and dark
variants, reusing the palette and helpers of ``generate_presentation.py``.
Every figure on the slides comes from ``docs/informe_agente.md`` and
``docs/evidence/``. Every slide carries speaker notes sized for the time limit.
"""

import os

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from scripts.generate_presentation import (
    FONT_BODY,
    FONT_HEADING,
    Theme,
    add_card,
    create_deck,
    set_speaker_notes,
)

TOTAL_SLIDES = 4
FOOTER_TEXT = "SMS SENTINEL  |  AGENTE DE IA  |  PROYECTO FINAL"


# ---------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------


def add_text(
    slide,
    left,
    top,
    width,
    height,
    paragraphs,
    align=PP_ALIGN.LEFT,
    anchor=MSO_ANCHOR.TOP,
):
    """Add a text box. ``paragraphs`` is a list of (text, size, bold, color)."""
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    for i, (text, size, bold, color) in enumerate(paragraphs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = text
        p.alignment = align
        p.font.name = FONT_HEADING if bold else FONT_BODY
        p.font.size = Pt(size)
        p.font.bold = bold
        p.font.color.rgb = color
    return box


def add_labeled_card(
    slide, t, left, top, width, height, title, body, accent, fill=None, border=None
):
    """Rounded card with a bold title and an optional one-line body."""
    card = add_card(
        slide, left, top, width, height, fill or t.card, border or t.border, 1.2
    )
    tf = card.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.15)
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = title
    p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT_HEADING
    p.font.size = Pt(16)
    p.font.bold = True
    p.font.color.rgb = accent
    if body:
        pb = tf.add_paragraph()
        pb.text = body
        pb.alignment = PP_ALIGN.CENTER
        pb.font.name = FONT_BODY
        pb.font.size = Pt(13)
        pb.font.color.rgb = t.text_secondary
    return card


def add_arrow(slide, t, left, top, width=Inches(0.42), height=Inches(0.32)):
    arrow = slide.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, left, top, width, height)
    arrow.fill.solid()
    arrow.fill.fore_color.rgb = t.text_muted
    arrow.line.fill.background()
    return arrow


def add_pattern_badge(slide, t, left, top, width, text, color):
    badge = add_card(slide, left, top, width, Inches(0.34), t.bg, color, 1.2)
    tf = badge.text_frame
    tf.margin_left = tf.margin_right = Inches(0.08)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.text = text.upper()
    p.alignment = PP_ALIGN.CENTER
    p.font.name = FONT_HEADING
    p.font.size = Pt(10.5)
    p.font.bold = True
    p.font.color.rgb = color
    return badge


def add_background(prs, slide, t):
    bg = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height
    )
    bg.fill.solid()
    bg.fill.fore_color.rgb = t.bg
    bg.line.fill.background()


def add_content_slide(prs, t, category, title, subtitle, slide_num):
    """Content frame: category badge, title, subtitle and footer, as in the Project 1 deck."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(prs, slide, t)

    badge = add_card(
        slide,
        Inches(0.8),
        Inches(0.38),
        Inches(3.4),
        Inches(0.32),
        t.card_alt,
        t.accent_blue,
        1,
    )
    tf = badge.text_frame
    tf.word_wrap = False
    tf.margin_left = Inches(0.14)
    tf.margin_top = Inches(0.04)
    p = tf.paragraphs[0]
    p.text = category.upper()
    p.font.name = FONT_HEADING
    p.font.size = Pt(10)
    p.font.bold = True
    p.font.color.rgb = t.accent_blue

    add_text(
        slide,
        Inches(0.8),
        Inches(0.82),
        Inches(11.733),
        Inches(0.95),
        [(title, 28, True, t.text_primary), (subtitle, 14, False, t.text_secondary)],
    )

    line = slide.shapes.add_shape(
        MSO_SHAPE.RECTANGLE, Inches(0.8), Inches(7.08), Inches(11.733), Inches(0.012)
    )
    line.fill.solid()
    line.fill.fore_color.rgb = t.border
    line.line.fill.background()

    add_text(
        slide,
        Inches(0.8),
        Inches(7.13),
        Inches(8),
        Inches(0.28),
        [(FOOTER_TEXT, 9, False, t.text_muted)],
    )
    add_text(
        slide,
        Inches(10.5),
        Inches(7.13),
        Inches(2.033),
        Inches(0.28),
        [(f"{slide_num:02d} / {TOTAL_SLIDES:02d}", 9.5, True, t.accent_blue)],
        align=PP_ALIGN.RIGHT,
    )
    return slide


# ---------------------------------------------------------
# Slides
# ---------------------------------------------------------


def build_cover(prs, t):
    """Slide 1: cover with the use case in one line and three headline figures."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_background(prs, slide, t)

    add_card(
        slide,
        Inches(1.0),
        Inches(0.9),
        Inches(11.333),
        Inches(5.7),
        t.card,
        t.border,
        1.2,
    )
    add_pattern_badge(
        slide,
        t,
        Inches(1.6),
        Inches(1.45),
        Inches(4.2),
        "Proyecto final · Agente de IA",
        t.accent_blue,
    )

    add_text(
        slide,
        Inches(1.6),
        Inches(1.95),
        Inches(10.1),
        Inches(2.0),
        [
            ("SMS SENTINEL AGENT", 60, True, t.text_primary),
            (
                "Pegas un SMS sospechoso y recibes un veredicto verificable",
                22,
                True,
                t.accent_blue,
            ),
            (
                "El veredicto viene del clasificador del Parcial 1; el modelo de lenguaje "
                "solo lo explica.",
                14,
                False,
                t.text_secondary,
            ),
        ],
    )

    # Agent-level figures only: the classifier's own metrics belong to Project 1.
    figures = [
        ("4", "rutas que decide el LLM", t.accent_blue),
        ("3", "patrones agénticos", t.accent_cyan),
        ("2", "llamadas al LLM por análisis", t.accent_green),
    ]
    for i, (value, label, color) in enumerate(figures):
        card = add_card(
            slide,
            Inches(1.6) + i * Inches(3.5),
            Inches(4.0),
            Inches(3.1),
            Inches(2.0),
            t.bg,
            color,
            2,
        )
        tf = card.text_frame
        tf.word_wrap = True
        tf.margin_left = Inches(0.3)
        tf.margin_top = Inches(0.25)
        tf.vertical_anchor = MSO_ANCHOR.TOP
        pv = tf.paragraphs[0]
        pv.text = value
        pv.alignment = PP_ALIGN.LEFT
        pv.font.name = FONT_HEADING
        pv.font.size = Pt(48)
        pv.font.bold = True
        pv.font.color.rgb = color
        pl = tf.add_paragraph()
        pl.text = label
        pl.alignment = PP_ALIGN.LEFT
        pl.font.name = FONT_HEADING
        pl.font.size = Pt(16)
        pl.font.bold = True
        pl.font.color.rgb = t.text_primary

    add_text(
        slide,
        Inches(1.6),
        Inches(6.15),
        Inches(10.1),
        Inches(0.35),
        [("Moises Cisneros  •  Diciembre 2026", 12, False, t.text_muted)],
    )

    set_speaker_notes(
        slide,
        "[Unos 15 segundos]\n\n"
        "Buenos días. Les presento SMS Sentinel Agent, el agente que construí "
        "sobre el proyecto del primer parcial.\n\n"
        "El usuario pega un mensaje que le parece sospechoso, y el agente le "
        "dice si es spam y qué tan riesgoso es.\n\n"
        "Lo importante es esto: ese veredicto no lo inventa el modelo de "
        "lenguaje. Lo calcula el clasificador del primer parcial.",
    )


def build_flow(prs, t):
    """Slide 2: agent flow drawn with native shapes and the three patterns."""
    slide = add_content_slide(
        prs,
        t,
        "Flujo y patrones",
        "Cómo decide el agente",
        "Un router elige la ruta; solo la ruta de análisis usa el clasificador",
        2,
    )

    top = Inches(2.75)
    box_w = Inches(2.5)
    box_h = Inches(1.25)
    xs = [Inches(0.8), Inches(3.9), Inches(7.0), Inches(10.033)]

    # Pattern groups drawn behind the boxes they cover.
    add_card(
        slide,
        xs[1] - Inches(0.15),
        Inches(2.0),
        box_w + Inches(0.3),
        Inches(4.9),
        t.card_alt,
        None,
    )
    add_card(
        slide,
        xs[2] - Inches(0.15),
        Inches(2.0),
        xs[3] + box_w - xs[2] + Inches(0.3),
        Inches(4.9),
        t.card_alt,
        None,
    )
    add_pattern_badge(
        slide, t, xs[1], Inches(2.17), box_w, "Router y especialistas", t.accent_blue
    )
    add_pattern_badge(slide, t, xs[2], Inches(2.17), box_w, "Tool use", t.accent_green)
    add_pattern_badge(
        slide, t, xs[3], Inches(2.17), box_w, "Prompt chaining", t.accent_cyan
    )

    steps = [
        ("Solicitud", "SMS o pregunta", t.text_primary),
        ("1.ª llamada al LLM", "Router: elige 1 de 4 rutas", t.accent_blue),
        ("classify_message", "Modelo del Parcial 1", t.accent_green),
        ("2.ª llamada al LLM", "Redacta la recomendación", t.accent_cyan),
    ]
    for x, (title, body, color) in zip(xs, steps):
        add_labeled_card(
            slide,
            t,
            x,
            top,
            box_w,
            box_h,
            title,
            body,
            color,
            fill=t.card,
            border=color,
        )
    for i in range(3):
        gap_left = xs[i] + box_w
        gap = xs[i + 1] - gap_left
        add_arrow(
            slide,
            t,
            gap_left + (gap - Inches(0.42)) / 2,
            top + (box_h - Inches(0.32)) / 2,
        )

    # The four routes the router can choose; only analyze reaches the tool.
    chip_w = box_w
    chip_h = Inches(0.6)
    routes = [
        ("analyze", "Va a la herramienta", t.accent_green),
        ("question", "Responde directo", t.text_primary),
        ("missing_info", "Pide el SMS", t.text_primary),
        ("out_of_scope", "Rechaza la solicitud", t.text_primary),
    ]
    for i, (route, action, color) in enumerate(routes):
        add_labeled_card(
            slide,
            t,
            xs[1],
            Inches(4.15) + i * Inches(0.66),
            chip_w,
            chip_h,
            route,
            action,
            color,
            fill=t.bg,
            border=color if route == "analyze" else None,
        )

    add_labeled_card(
        slide,
        t,
        xs[2],
        Inches(4.25),
        chip_w,
        Inches(1.0),
        "Fallo del servicio",
        "tool_error, sin veredicto",
        t.accent_red,
        fill=t.bg,
        border=t.accent_red,
    )
    add_labeled_card(
        slide,
        t,
        xs[3],
        Inches(4.25),
        chip_w,
        Inches(1.0),
        "Veredicto fijo",
        "El LLM no lo modifica",
        t.accent_green,
        fill=t.bg,
    )

    set_speaker_notes(
        slide,
        "[Unos 25 segundos]\n\n"
        "Así decide el agente.\n\n"
        "Primero, el modelo de lenguaje lee la solicitud y elige una de cuatro "
        "rutas. Ese es el patrón Router.\n\n"
        "Si el usuario pide analizar un mensaje, el agente llama al "
        "clasificador del primer parcial como herramienta. Ese es el patrón "
        "Tool use.\n\n"
        "Después, una segunda llamada al modelo toma ese resultado y redacta la "
        "recomendación. Eso es Prompt chaining.\n\n"
        "Las otras tres rutas responden sin usar el clasificador.",
    )


def build_evidence(prs, t):
    """Slide 3: the five reproducible cases and what they show about the agent."""
    slide = add_content_slide(
        prs,
        t,
        "Pruebas y evidencia",
        "Cinco casos reproducibles, cinco aciertos",
        "Ejecutados con el clasificador real y el LLM mistral-small-3.1-24b-instruct",
        3,
    )

    cases = [
        ("SMS bancario con enlace", "analyze", "Riesgo crítico", t.accent_green),
        ("¿Qué es el smishing?", "question", "Sin herramientas", t.accent_blue),
        ("«Revisa este mensaje»", "missing_info", "Pide el SMS", t.accent_amber),
        ("Capital de Francia", "out_of_scope", "Rechazada", t.text_secondary),
        ("Servicio de predicción caído", "tool_error", "Mensaje claro", t.accent_red),
    ]
    row_x = Inches(0.8)
    row_w = Inches(7.9)
    row_h = Inches(0.78)
    for i, (scenario, route, outcome, color) in enumerate(cases):
        y = Inches(2.05) + i * Inches(0.95)
        add_card(slide, row_x, y, row_w, row_h, t.card, t.border, 1)

        num = slide.shapes.add_shape(
            MSO_SHAPE.OVAL,
            row_x + Inches(0.2),
            y + Inches(0.17),
            Inches(0.44),
            Inches(0.44),
        )
        num.fill.solid()
        num.fill.fore_color.rgb = color
        num.line.fill.background()
        ntf = num.text_frame
        ntf.margin_left = ntf.margin_right = ntf.margin_top = ntf.margin_bottom = 0
        np_ = ntf.paragraphs[0]
        np_.text = str(i + 1)
        np_.alignment = PP_ALIGN.CENTER
        np_.font.name = FONT_HEADING
        np_.font.size = Pt(14)
        np_.font.bold = True
        np_.font.color.rgb = t.bg

        add_text(
            slide,
            row_x + Inches(0.85),
            y,
            Inches(3.4),
            row_h,
            [(scenario, 14, False, t.text_primary)],
            anchor=MSO_ANCHOR.MIDDLE,
        )
        add_pattern_badge(
            slide, t, row_x + Inches(4.35), y + Inches(0.22), Inches(1.7), route, color
        )
        add_text(
            slide,
            row_x + Inches(6.2),
            y,
            Inches(1.55),
            row_h,
            [(outcome, 13, False, t.text_secondary)],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    # Independent exam (scripts/run_exam.py --subset all) and the down-service case
    # (docs/evidence/agent_matrix.json).
    figures = [
        (
            "28 de 28",
            "rutas correctas en el examen independiente del agente",
            t.accent_blue,
        ),
        ("0", "veredictos inventados con el servicio caído", t.accent_red),
    ]
    for i, (value, label, color) in enumerate(figures):
        y = Inches(2.05) + i * Inches(2.4)
        add_card(
            slide, Inches(9.1), y, Inches(3.433), Inches(2.1), t.card, t.border, 1.2
        )
        add_text(
            slide,
            Inches(9.4),
            y,
            Inches(2.9),
            Inches(2.1),
            [(value, 44, True, color), (label, 14, False, t.text_primary)],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    set_speaker_notes(
        slide,
        "[Unos 20 segundos]\n\n"
        "Para probarlo, ejecuté cinco casos, uno por cada escenario que pide el "
        "enunciado. Los cinco dieron el resultado esperado.\n\n"
        "Además, en un examen independiente de 28 casos, el router eligió la "
        "ruta correcta en todos, y una suite E2E con Playwright los recorre en "
        "la interfaz real.\n\n"
        "Y cuando apagué el servicio de predicción, el agente avisó del "
        "problema con un mensaje claro, sin inventar un veredicto. Si el que "
        "falla es el LLM, tampoco se cae: si ya tenía el veredicto del "
        "clasificador lo entrega con un resumen fijo, y si no, responde por la "
        "ruta de respaldo.",
    )


def build_measurement_and_logging(prs, t):
    """Slide 4: measured router benchmark and per-run logging."""
    slide = add_content_slide(
        prs,
        t,
        "Medición y registro",
        "Medido y trazable",
        "Benchmark del router (modelo elegido: Mistral Small 3.1) y registro de cada ejecución",
        4,
    )

    add_text(
        slide,
        Inches(0.8),
        Inches(2.0),
        Inches(6),
        Inches(0.4),
        [("Benchmark del router", 16, True, t.text_primary)],
    )
    measures = [
        ("20", "solicitudes fijas por modelo", t.accent_blue),
        ("3", "modelos comparados", t.accent_cyan),
        ("100 %", "rutas correctas", t.accent_green),
        ("1,2 s", "mediana de respuesta", t.accent_amber),
    ]
    for i, (value, label, color) in enumerate(measures):
        col, row = i % 2, i // 2
        x = Inches(0.8) + col * Inches(3.05)
        y = Inches(2.5) + row * Inches(2.25)
        add_card(slide, x, y, Inches(2.85), Inches(1.95), t.card, t.border, 1.2)
        add_text(
            slide,
            x + Inches(0.25),
            y,
            Inches(2.4),
            Inches(1.95),
            [(value, 32, True, color), (label, 14, False, t.text_primary)],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    add_text(
        slide,
        Inches(7.2),
        Inches(2.0),
        Inches(5.3),
        Inches(0.4),
        [("Registro por ejecución", 16, True, t.text_primary)],
    )
    add_card(
        slide,
        Inches(7.2),
        Inches(2.5),
        Inches(5.333),
        Inches(4.2),
        t.card,
        t.border,
        1.2,
    )
    # Flow: each run gets an id and one row in the database.
    flow = [
        ("Ejecución", t.text_primary),
        ("run_id", t.accent_blue),
        ("PostgreSQL", t.accent_green),
    ]
    box_w = Inches(1.3)
    for i, (label, color) in enumerate(flow):
        x = Inches(7.5) + i * Inches(1.62)
        add_pattern_badge(slide, t, x, Inches(2.85), box_w, label, color)
        if i < len(flow) - 1:
            add_arrow(
                slide,
                t,
                x + box_w + Inches(0.06),
                Inches(2.9),
                Inches(0.23),
                Inches(0.24),
            )
    add_text(
        slide,
        Inches(7.5),
        Inches(3.5),
        Inches(4.8),
        Inches(0.4),
        [("Cada ejecución guarda una fila con:", 14, True, t.text_secondary)],
    )
    fields = [
        "Ruta seleccionada",
        "Herramientas y argumentos",
        "Veredicto del modelo",
        "Error, si lo hubo",
    ]
    for i, field in enumerate(fields):
        y = Inches(4.05) + i * Inches(0.6)
        dot = slide.shapes.add_shape(
            MSO_SHAPE.OVAL, Inches(7.55), y + Inches(0.1), Inches(0.14), Inches(0.14)
        )
        dot.fill.solid()
        dot.fill.fore_color.rgb = t.accent_blue
        dot.line.fill.background()
        add_text(
            slide,
            Inches(7.85),
            y,
            Inches(4.4),
            Inches(0.36),
            [(field, 14, False, t.text_primary)],
            anchor=MSO_ANCHOR.MIDDLE,
        )

    set_speaker_notes(
        slide,
        "[Unos 20 segundos, y luego la demostración]\n\n"
        "Para elegir el modelo de lenguaje, comparé tres modelos con las mismas "
        "veinte solicitudes. Elegí Mistral Small porque acertó la ruta en todos "
        "los casos y respondió en poco más de un segundo.\n\n"
        "Además, cada ejecución queda registrada en la base de datos, con la "
        "ruta, las herramientas, el veredicto y los errores. Así cualquier "
        "resultado se puede revisar después.\n\n"
        "Ahora se lo muestro funcionando.\n\n"
        "[Demostración] Primero, pegar el SMS del banco con el enlace. Después, "
        "escribir «Revisa este mensaje» sin pegar ningún SMS.",
    )


# ---------------------------------------------------------
# Entry point
# ---------------------------------------------------------


def generate(is_dark: bool, output_filename: str) -> str:
    t = Theme(is_dark=is_dark)
    prs = create_deck()
    build_cover(prs, t)
    build_flow(prs, t)
    build_evidence(prs, t)
    build_measurement_and_logging(prs, t)

    out_path = os.path.join("docs", output_filename)
    prs.save(out_path)
    size_kb = os.path.getsize(out_path) / 1024
    print(f"[+] Generado: {out_path} ({size_kb:.1f} KB, {TOTAL_SLIDES} slides)")
    return out_path


def main():
    generate(is_dark=False, output_filename="presentacion_agente_light.pptx")
    generate(is_dark=True, output_filename="presentacion_agente_dark.pptx")


if __name__ == "__main__":
    main()
