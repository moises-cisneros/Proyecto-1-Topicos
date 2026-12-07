#!/usr/bin/env python3
"""
SMS Sentinel - Bolivian & LATAM Synthetic SMS Generator (ml/scripts/generate_synthetic.py)

Generates a deterministic, duplicate-free corpus of Bolivian/LATAM smishing (spam)
and legitimate counterweight (ham) SMS messages conforming to data_schema.py.
"""

from __future__ import annotations

import argparse
import random
from pathlib import Path

import pandas as pd

from ml.scripts.data_schema import COLUMNS

DEFAULT_OUTPUT_PATH = Path("ml/data/raw/synthetic_bo/synthetic_bo.csv")
DEFAULT_RANDOM_STATE = 42
DEFAULT_PER_CLASS = 100

SPAM_TEMPLATES: dict[str, list[str]] = {
    "smishing_bank": [
        "{bank}: Detectamos un intento de transferencia por {amount} Bs. Si no fuiste tu, cancela de inmediato en {url}",
        "ALERTA {bank}: Tu cuenta fue bloqueada preventivamente por actividad inusual. Valida tu identidad en {url}",
        "{bank} Informa: Tu token digital vence hoy. Actualizalo antes de las {hour} en {url} para evitar suspension.",
        "AVISO {bank}: Se registro un consumo de {amount} Bs en comercio extranjero. Desconoce el cargo aqui: {url}",
        "{bank}: Tienes una clave pendiente de reactivacion. Ingresa tus datos de acceso en {url}",
    ],
    "smishing_wallet": [
        "{wallet}: Recibiste un giro de {amount} Bs pendiente de acreditacion. Confirma tu PIN en {url}",
        "ALERTA {wallet}: Tu billetera movil sera suspendida en 24h por falta de verificacion. Ingresa a {url}",
        "{wallet}: Tienes un reembolso retenido por {amount} Bs. Reclama el saldo ahora en {url}",
        "SEGURIDAD {wallet}: Alguien intento vincular tu numero en otro equipo. Bloquea el acceso en {url}",
    ],
    "smishing_delivery": [
        "{courier}: Tu paquete {code} esta retenido en aduana por arancel de {fee} Bs. Paga en linea: {url}",
        "{courier}: No pudimos entregar tu encomienda por direccion incompleta. Actualiza tu ubicacion en {url}",
        "AVISO {courier}: Ultimo intento de entrega para la guia {code}. Reprograma aqui: {url}",
        "{courier}: Tienes un envio internacional pendiente de liberacion. Completa el formulario en {url}",
    ],
    "scam_prize": [
        "FELICIDADES! Tu linea {telco} salio ganadora de un bono de {amount} Bs. Reclama tu premio en {url}",
        "{telco} Premios: Fuiste seleccionado para recibir un smartphone nuevo. Confirma tus datos en {url}",
        "BONO SOLIDARIO: Tienes un beneficio estatal disponible de {amount} Bs. Registrate hoy en {url}",
        "SORTEO {telco}: Ganaste {amount} Bs en efectivo por tu recarga. Cobra ahora llamando al {phone} o en {url}",
    ],
    "smishing_support": [
        "SOPORTE {telco}: Detectamos un fallo critico en tu chip. Actualiza tu perfil de seguridad en {url}",
        "AVISO OFICIAL: Tu numero sera dado de baja por falta de registro biometrico. Valida en {url}",
        "SEGURIDAD DIGITAL: Se detecto malware en tu cuenta de correo asociada. Descarga el parche en {url}",
        "ATENCION CLIENTE: Tu factura presenta un cobro duplicado de {amount} Bs. Solicita devolucion en {url}",
    ],
}

HAM_TEMPLATES: dict[str, list[str]] = {
    "banking_info": [
        "{bank}: Se abono correctamente una transferencia de {amount} Bs a tu cuenta terminada en {last4}.",
        "{wallet}: Pagaste {amount} Bs mediante QR Simple a {merchant}. Comprobante #{code}.",
        "{bank}: Tu pago de servicio por {amount} Bs fue procesado sin novedades. Saldo disponible actualizado.",
        "{wallet}: Recibiste {amount} Bs de {person}. Puedes revisar el movimiento en tu aplicacion oficial.",
    ],
    "security_2fa": [
        "Tu codigo de verificacion para {bank} es {otp}. Valido por 5 minutos. Nunca lo compartas con terceros.",
        "{wallet}: Usa el codigo {otp} para autorizar el inicio de sesion en tu dispositivo.",
        "Codigo de seguridad {otp} para confirmar tu operacion en {merchant}. Si no la solicitaste, ignora este mensaje.",
    ],
    "logistics": [
        "{courier}: Tu pedido #{code} ya salio a ruta y llegara hoy entre las {hour} y las 18:00 hrs.",
        "{courier}: El repartidor {person} esta cerca de tu domicilio con la orden #{code}.",
        "Tu encomienda con guia {code} ya se encuentra disponible para recojo en agencia central.",
    ],
    "notification": [
        "Recordatorio: Tienes consulta medica programada el {day} a las {hour} en {clinic}. Responde SI para confirmar.",
        "{utility}: Le recordamos que su factura del mes por {amount} Bs vence el dia {due_day}.",
        "Universidad: La entrega del proyecto final de {subject} queda fijada para el {day} a las {hour}.",
    ],
    "personal": [
        "Hola {person}, ya estoy saliendo de la oficina. Nos vemos en {place} a las {hour} para almorzar.",
        "Buen dia {person}, te paso el QR para dividir la cuenta de la cena de ayer, fueron {amount} Bs por persona.",
        "Oye {person}, me avisas cuando llegues a {place} asi bajo con los documentos de la reunion.",
        "Gracias {person}, ya recibi los apuntes de {subject}. Nos conectamos mas tarde para repasar.",
    ],
}

BANKS = ["BNB", "Banco Union", "BMSC", "Banco Bisa", "Banco Economico", "BancoSol"]
WALLETS = ["Tigo Money", "Yape Bolivia", "Altoke", "Simple QR"]
COURIERS = ["Correos de Bolivia", "DHL Bolivia", "PedidosYa", "Flota Express"]
TELCOS = ["Entel", "Tigo", "Viva"]
SPAM_URLS = [
    "https://bit.ly/seguridad-bo",
    "https://tinyurl.com/validar-cta",
    "https://acceso-seguro-bo.net/login",
    "https://verificacion-rapida.org/bo",
    "https://envios-aduana-bo.info/pago",
    "https://premios-bolivia-hoy.com/canje",
]
PHONES = ["800-104422", "700-99112", "800-172233", "600-883344"]
PEOPLE = [
    "Carlos",
    "Mariana",
    "Diego",
    "Valeria",
    "Lucia",
    "Mateo",
    "Camila",
    "Rodrigo",
    "Sofia",
    "Andres",
]
MERCHANTS = [
    "Farmacorp",
    "Hipermaxi",
    "Ketal",
    "Cine Center",
    "Libreria Central",
    "Cafe Typica",
]
CLINICS = [
    "Clinica Foianini",
    "Hospital Obrero",
    "Centro Medico Sur",
    "Clinica Alemana",
]
UTILITIES = ["CRE", "SAGUAPAC", "ELFEC", "EPSAS", "DELAPAZ"]
SUBJECTS = [
    "Topicos",
    "Base de Datos",
    "Redes",
    "Ingenieria de Software",
    "Estadistica",
]
PLACES = ["el Prado", "Equipetrol", "Sopocachi", "la Plaza Principal", "la U"]
DAYS = ["lunes", "martes", "miercoles", "jueves", "viernes"]
HOURS = ["09:00", "10:30", "14:00", "15:30", "17:00", "19:30"]


def _fill_template(template: str, rng: random.Random) -> str:
    return template.format(
        bank=rng.choice(BANKS),
        wallet=rng.choice(WALLETS),
        courier=rng.choice(COURIERS),
        telco=rng.choice(TELCOS),
        url=rng.choice(SPAM_URLS),
        phone=rng.choice(PHONES),
        person=rng.choice(PEOPLE),
        merchant=rng.choice(MERCHANTS),
        clinic=rng.choice(CLINICS),
        utility=rng.choice(UTILITIES),
        subject=rng.choice(SUBJECTS),
        place=rng.choice(PLACES),
        day=rng.choice(DAYS),
        hour=rng.choice(HOURS),
        amount=rng.choice([45, 120, 250, 480, 750, 1250, 2400, 3500, 4900, 8500]),
        fee=rng.choice([15, 22, 35, 48]),
        due_day=rng.randint(10, 28),
        last4=rng.randint(1000, 9999),
        otp=rng.randint(100000, 999999),
        code=f"BO{rng.randint(10000, 99999)}",
    )


def _generate_class_rows(
    templates_by_category: dict[str, list[str]],
    label: str,
    target_count: int,
    rng: random.Random,
    seen_texts: set[str],
) -> list[dict[str, str]]:
    categories = list(templates_by_category.keys())
    rows: list[dict[str, str]] = []
    attempts = 0
    max_attempts = max(target_count * 40, 500)

    while len(rows) < target_count and attempts < max_attempts:
        attempts += 1
        category = categories[len(rows) % len(categories)]
        template = rng.choice(templates_by_category[category])
        text = _fill_template(template, rng).strip()
        norm = text.lower()
        if norm in seen_texts:
            continue
        seen_texts.add(norm)
        idx = len(rows) + 1
        rows.append(
            {
                "id": f"syn_bo_{label}_{idx:04d}",
                "text": text,
                "label": label,
                "category": category,
                "source": "synthetic_bo",
                "origin": "synthetic",
                "country": "BO",
                "group_key": f"syn_bo_{category}_{idx:04d}",
                "split": "train",
            }
        )

    if len(rows) < target_count:
        raise RuntimeError(
            f"Could not generate {target_count} unique {label} messages (got {len(rows)})."
        )
    return rows


def generate_synthetic_dataset(
    per_class: int = DEFAULT_PER_CLASS,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> pd.DataFrame:
    """Generate a deterministic, duplicate-free Bolivian/LATAM SMS DataFrame."""
    if per_class <= 0:
        raise ValueError("per_class must be positive")

    rng = random.Random(random_state)
    seen_texts: set[str] = set()

    spam_rows = _generate_class_rows(
        SPAM_TEMPLATES,
        label="spam",
        target_count=per_class,
        rng=rng,
        seen_texts=seen_texts,
    )
    ham_rows = _generate_class_rows(
        HAM_TEMPLATES,
        label="ham",
        target_count=per_class,
        rng=rng,
        seen_texts=seen_texts,
    )

    combined = spam_rows + ham_rows
    rng.shuffle(combined)
    df = pd.DataFrame(combined, columns=COLUMNS)
    return df


def write_synthetic_dataset(
    output_path: Path = DEFAULT_OUTPUT_PATH,
    per_class: int = DEFAULT_PER_CLASS,
    random_state: int = DEFAULT_RANDOM_STATE,
) -> pd.DataFrame:
    """Generate and persist the synthetic Bolivian SMS dataset to CSV."""
    df = generate_synthetic_dataset(per_class=per_class, random_state=random_state)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8")
    return df


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Generate synthetic Bolivian/LATAM SMS corpus."
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH)
    parser.add_argument("--per-class", type=int, default=DEFAULT_PER_CLASS)
    parser.add_argument("--random-state", type=int, default=DEFAULT_RANDOM_STATE)
    args = parser.parse_args(argv)

    df = write_synthetic_dataset(
        output_path=args.output,
        per_class=args.per_class,
        random_state=args.random_state,
    )
    print(
        f"[OK] Generated {len(df)} synthetic messages at {args.output} (seed={args.random_state})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
