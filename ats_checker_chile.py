#!/usr/bin/env python3
"""
ats_checker_chile.py
=====================
Harness ATS (Applicant Tracking System) para revisar un CV en PDF antes de
postular en plataformas chilenas: Laborum, Trabajando.com, Computrabajo,
Bumeran, LinkedIn Talent Hub, y ATS corporativos como Buk, Workday, SAP
SuccessFactors, Teamtailor, Greenhouse o Lever.

Qué hace (basado en r/resumes, r/jobsearchhacks y guías de Laborum/
Computrabajo/Adecco/AITalnt sobre el mercado chileno 2026):

  1. Extraibilidad de texto  -> equivalente al "Notepad Test" / "Highlight Test"
  2. Detección de columnas/tablas -> los ATS chilenos (Buk, Workday, SAP)
     suelen leer mal los diseños en columnas paralelas o con tablas.
  3. Contenido en encabezado/pie de página -> muchos ATS no lo leen; el
     nombre y los datos de contacto deben ir en el cuerpo del documento.
  4. Datos de contacto (email, teléfono +56, LinkedIn, RUT opcional).
  5. Títulos de sección estándar en español ("Experiencia Laboral",
     "Formación Académica", "Habilidades", etc.) — los ATS los usan para
     clasificar la información.
  6. Cuantificación de logros ($, %, números).
  7. Verbos de acción fuertes (ES/EN).
  8. Coincidencia de palabras clave contra una descripción de cargo (opcional).
  9. Nombre y extensión del archivo (PDF preferido, nombre descriptivo).
  10. Extensión del CV (1-2 páginas recomendado en Chile).

Uso:
    python3 ats_checker_chile.py --resume mi_cv.pdf
    python3 ats_checker_chile.py --resume mi_cv.pdf --job oferta.txt --json reporte.json

Requiere: pdfplumber (pip install pdfplumber --break-system-packages)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

try:
    import pdfplumber
except ImportError:
    print("Falta la dependencia 'pdfplumber'. Instálala con:\n"
          "    pip install pdfplumber --break-system-packages", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------------------
# Configuración / listas de referencia
# ---------------------------------------------------------------------------

STATUS_PASS, STATUS_WARN, STATUS_FAIL = "PASS", "WARN", "FAIL"

SECTION_HEADERS_ES = [
    "experiencia laboral", "experiencia profesional", "formación académica",
    "educación", "habilidades", "competencias", "perfil profesional",
    "resumen profesional", "idiomas", "certificaciones", "proyectos",
]

ACTION_VERBS = [
    # español
    "lideré", "lidere", "gestioné", "gestione", "desarrollé", "desarrolle",
    "diseñé", "disene", "implementé", "implemente", "optimicé", "optimice",
    "coordiné", "coordine", "analicé", "analice", "reduje", "aumenté",
    "aumente", "creé", "cree", "supervisé", "supervise", "automaticé",
    "automatice", "ejecuté", "ejecute",
    # inglés (por si el CV está en inglés)
    "led", "managed", "developed", "designed", "implemented", "optimized",
    "coordinated", "analyzed", "reduced", "increased", "created",
    "supervised", "automated", "executed",
]

WEAK_PHRASES = [
    "responsable de", "encargado de", "responsible for", "tareas varias",
    "duties included",
]

# Palabras clave "solo Chile" que un reclutador puede buscar (RUT, SENCE, etc.)
CHILE_HINTS = ["rut", "sence", "ds 594", "afp", "isapre"]

STOPWORDS_ES = set("""
de la que el en y a los del se las por un para con no una su al lo como
más pero sus le ya o este sí porque esta entre cuando muy sin sobre
también me hasta hay donde quien desde todo nos durante todos uno les
ni contra otros ese eso ante ellos e esto mí antes algunos qué unos yo
buscamos requisitos ofrecemos empresa cargo puesto persona candidato
""".split())


@dataclass
class CheckResult:
    name: str
    status: str
    detail: str


@dataclass
class Report:
    checks: list = field(default_factory=list)

    def add(self, name: str, status: str, detail: str):
        self.checks.append(CheckResult(name, status, detail))

    def score(self) -> tuple[int, int]:
        weight = {STATUS_PASS: 1, STATUS_WARN: 0.5, STATUS_FAIL: 0}
        total = len(self.checks)
        earned = sum(weight[c.status] for c in self.checks)
        return earned, total

    def to_dict(self) -> dict:
        return {
            "checks": [c.__dict__ for c in self.checks],
            "score": self.score(),
        }


# ---------------------------------------------------------------------------
# Extracción del PDF
# ---------------------------------------------------------------------------

def load_pdf(path: Path):
    """Devuelve (lista_de_paginas_texto, lista_de_paginas_words) usando pdfplumber."""
    pages_text, pages_words = [], []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            pages_text.append(page.extract_text() or "")
            pages_words.append(page.extract_words() or [])
    return pages_text, pages_words


# ---------------------------------------------------------------------------
# Checks individuales
# ---------------------------------------------------------------------------

def check_extractability(pages_text: list[str], report: Report):
    """Equivalente al Notepad Test + Highlight Test: ¿hay texto real, no imagen?"""
    total_chars = sum(len(t.strip()) for t in pages_text)
    if total_chars == 0:
        report.add(
            "Extraibilidad de texto (Notepad/Highlight Test)", STATUS_FAIL,
            "No se pudo extraer NINGÚN texto. El PDF probablemente es una "
            "imagen escaneada o una plantilla de Canva exportada como imagen. "
            "Los ATS (Buk, Workday, LinkedIn Talent Hub) verán un CV vacío.",
        )
    elif total_chars < 300:
        report.add(
            "Extraibilidad de texto (Notepad/Highlight Test)", STATUS_WARN,
            f"Solo se extrajeron {total_chars} caracteres en total. Puede que "
            "gran parte del contenido esté dentro de imágenes, iconos o cajas "
            "de texto no estándar.",
        )
    else:
        report.add(
            "Extraibilidad de texto (Notepad/Highlight Test)", STATUS_PASS,
            f"Se extrajeron {total_chars} caracteres de texto seleccionable.",
        )


def check_columns_and_tables(pages_words: list[list[dict]], report: Report):
    """
    Heurística de detección de columnas paralelas / tablas:
    agrupa las palabras por su coordenada x0 redondeada y busca 2+ clusters
    separados por un espacio en blanco vertical amplio y consistente en
    varias líneas -> típico de layouts en columnas que Buk/Workday/SAP
    SuccessFactors no procesan bien.
    """
    suspicious_pages = []
    for page_num, words in enumerate(pages_words, start=1):
        if not words:
            continue
        # Agrupa por línea (misma 'top' aprox.)
        lines: dict[int, list[dict]] = {}
        for w in words:
            key = round(w["top"] / 3)  # tolerancia de 3pt
            lines.setdefault(key, []).append(w)

        multi_column_lines = 0
        for line_words in lines.values():
            xs = sorted(w["x0"] for w in line_words)
            if len(xs) < 2:
                continue
            gaps = [b - a for a, b in zip(xs, xs[1:])]
            # Un salto > 100pt dentro de la misma línea sugiere columnas paralelas
            if any(g > 100 for g in gaps):
                multi_column_lines += 1

        if multi_column_lines >= 3:
            suspicious_pages.append(page_num)

    if suspicious_pages:
        report.add(
            "Diseño en columnas / tablas", STATUS_WARN,
            f"Se detectaron posibles columnas paralelas o tablas en la(s) "
            f"página(s) {suspicious_pages}. Este tipo de diseño suele "
            "desordenar el texto en Buk, Workday y SAP SuccessFactors "
            "(ej: habilidades apareciendo en medio de la experiencia laboral). "
            "Recomendado: layout de una sola columna.",
        )
    else:
        report.add(
            "Diseño en columnas / tablas", STATUS_PASS,
            "No se detectaron patrones evidentes de columnas paralelas o tablas.",
        )


def check_contact_info(full_text: str, report: Report):
    email_re = r"[\w\.\-]+@[\w\.\-]+\.\w+"
    phone_re = r"(\+?56)?\s?9\s?\d{4}\s?\d{4}"  # celular chileno +56 9 XXXX XXXX
    linkedin_re = r"linkedin\.com/in/[\w\-]+"
    rut_re = r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b"

    email = re.search(email_re, full_text)
    phone = re.search(phone_re, full_text)
    linkedin = re.search(linkedin_re, full_text, re.IGNORECASE)
    rut = re.search(rut_re, full_text)

    missing = []
    if not email:
        missing.append("email")
    if not phone:
        missing.append("teléfono (+56 9 ...)")
    if not linkedin:
        missing.append("LinkedIn")
    if not rut:
        missing.append("RUT (opcional pero valorado por reclutadores chilenos)")

    if not email or not phone:
        status = STATUS_FAIL
    elif missing:
        status = STATUS_WARN
    else:
        status = STATUS_PASS

    detail = (
        "Todos los datos de contacto clave están presentes y en texto plano."
        if not missing else
        f"Falta(n) en el cuerpo del documento: {', '.join(missing)}. "
        "Recuerda: muchos ATS NO leen encabezados ni pies de página, así "
        "que estos datos deben ir en el cuerpo del CV, no solo en un header."
    )
    report.add("Datos de contacto", status, detail)


def check_section_headers(full_text: str, report: Report):
    text_lower = full_text.lower()
    found = [h for h in SECTION_HEADERS_ES if h in text_lower]
    missing_core = [
        h for h in ["experiencia laboral", "experiencia profesional"]
        if h in text_lower
    ]
    has_education = any(h in text_lower for h in ["formación académica", "educación"])
    has_skills = any(h in text_lower for h in ["habilidades", "competencias"])

    if not missing_core and not has_education:
        status = STATUS_FAIL
        detail = (
            "No se detectaron títulos de sección estándar como 'Experiencia "
            "Laboral' o 'Formación Académica'. Los ATS usan estos títulos para "
            "clasificar la información; títulos creativos como 'Mi Trayectoria' "
            "pueden no ser reconocidos."
        )
    elif not has_skills:
        status = STATUS_WARN
        detail = (
            f"Se encontraron secciones: {found}. Falta una sección clara de "
            "'Habilidades' o 'Competencias', clave para el matching de "
            "palabras clave en Buk/Workday."
        )
    else:
        status = STATUS_PASS
        detail = f"Secciones estándar detectadas: {found}."
    report.add("Títulos de sección estándar", status, detail)


def check_quantification(full_text: str, report: Report):
    lines = [l for l in full_text.split("\n") if l.strip()]
    numeric_re = r"(\$\s?\d|\d+\s?%|\d{2,}(?!\d)|\bUF\b|\bUSD\b|\bCLP\b)"
    quantified_lines = [l for l in lines if re.search(numeric_re, l)]
    ratio = len(quantified_lines) / max(len(lines), 1)

    if not quantified_lines:
        report.add(
            "Cuantificación de logros", STATUS_FAIL,
            "No se encontraron números, porcentajes ni montos en el CV. "
            "'Gestioné un equipo' es débil frente a 'Gestioné un equipo de "
            "8 personas y reduje errores en un 20%'.",
        )
    elif ratio < 0.08:
        report.add(
            "Cuantificación de logros", STATUS_WARN,
            f"Solo {len(quantified_lines)} línea(s) con datos cuantificables "
            f"({ratio:.0%} del contenido). Se recomienda agregar más métricas.",
        )
    else:
        report.add(
            "Cuantificación de logros", STATUS_PASS,
            f"{len(quantified_lines)} líneas contienen métricas concretas "
            f"({ratio:.0%} del contenido).",
        )


def check_action_verbs_and_weak_phrases(full_text: str, report: Report):
    text_lower = full_text.lower()
    verbs_found = sorted({v for v in ACTION_VERBS if v in text_lower})
    weak_found = sorted({p for p in WEAK_PHRASES if p in text_lower})

    if weak_found:
        report.add(
            "Verbos de acción", STATUS_WARN,
            f"Se encontraron frases débiles: {weak_found}. Reemplázalas por "
            f"verbos de acción fuertes. Verbos ya detectados en tu CV: "
            f"{verbs_found or 'ninguno'}.",
        )
    elif not verbs_found:
        report.add(
            "Verbos de acción", STATUS_WARN,
            "No se detectaron verbos de acción fuertes típicos (lideré, "
            "gestioné, desarrollé, optimicé, etc.). Revisa la redacción de "
            "tus logros.",
        )
    else:
        report.add(
            "Verbos de acción", STATUS_PASS,
            f"Verbos de acción detectados: {verbs_found}.",
        )


def check_file(path: Path, report: Report):
    issues = []
    if path.suffix.lower() != ".pdf":
        issues.append(
            f"Extensión '{path.suffix}' — la mayoría de portales chilenos "
            "(Laborum exige PDF; Computrabajo acepta PDF o Word) prefieren "
            "PDF de texto plano."
        )
    bad_name_patterns = ["final", "nuevo", "copia", "sin título", "untitled",
                         "cv (", "curriculum vitae -"]
    name_lower = path.stem.lower()
    if any(p in name_lower for p in bad_name_patterns) or re.search(r"\(\d+\)", name_lower):
        issues.append(
            f"Nombre de archivo '{path.name}' parece genérico/versión de "
            "borrador. Usa un formato como 'Nombre_Apellido_CV.pdf'."
        )
    if issues:
        report.add("Nombre y formato de archivo", STATUS_WARN, " | ".join(issues))
    else:
        report.add(
            "Nombre y formato de archivo", STATUS_PASS,
            f"'{path.name}' usa un formato de archivo y nombre adecuados.",
        )


def check_length(pages_text: list[str], report: Report):
    n = len(pages_text)
    if n <= 2:
        report.add("Extensión del CV", STATUS_PASS,
                    f"{n} página(s) — dentro del rango recomendado en Chile (1-2 páginas).")
    elif n <= 3:
        report.add("Extensión del CV", STATUS_WARN,
                    f"{n} páginas. Aceptable solo si tienes 10+ años de experiencia; "
                    "si no, considera acortarlo.")
    else:
        report.add("Extensión del CV", STATUS_FAIL,
                    f"{n} páginas es excesivo para el mercado chileno; recorta a 1-2.")


def tokenize_keywords(text: str) -> Counter:
    raw = re.findall(r"[a-záéíóúñü0-9\+\#\.]{3,}", text.lower())
    words = []
    for w in raw:
        w = w.strip(".")  # evita capturar el punto final de una oración
        if len(w) >= 3 and w not in STOPWORDS_ES:
            words.append(w)
    return Counter(words)


def check_keyword_match(resume_text: str, job_text: str, report: Report):
    if not job_text.strip():
        return
    resume_kw = tokenize_keywords(resume_text)
    job_kw = tokenize_keywords(job_text)
    # nos enfocamos en las palabras más repetidas/relevantes de la oferta
    top_job_terms = [w for w, _ in job_kw.most_common(30)]
    missing = [w for w in top_job_terms if w not in resume_kw]
    matched = [w for w in top_job_terms if w in resume_kw]
    match_ratio = len(matched) / max(len(top_job_terms), 1)

    if match_ratio < 0.3:
        status = STATUS_FAIL
    elif match_ratio < 0.55:
        status = STATUS_WARN
    else:
        status = STATUS_PASS

    report.add(
        "Coincidencia de palabras clave vs. oferta", status,
        f"Coincidencia: {match_ratio:.0%} de los términos más frecuentes de "
        f"la oferta aparecen en tu CV. Coinciden: {matched[:15]}. "
        f"Faltan (agrega si aplican, con vocabulario exacto): {missing[:15]}.",
    )


def check_header_footer_risk(pages_words: list[list[dict]], report: Report):
    """
    Heurística: si el contacto (email/teléfono) solo aparece en la franja
    superior/inferior (~8% de la página) de la PRIMERA página y en NINGUNA
    otra parte del texto de cuerpo, hay riesgo de que esté en un header/footer
    real que algunos ATS no leen.
    """
    if not pages_words or not pages_words[0]:
        return
    words = pages_words[0]
    page_height = max(w["bottom"] for w in words)
    top_band = page_height * 0.08
    bottom_band = page_height * 0.92

    top_text = " ".join(w["text"] for w in words if w["top"] < top_band)
    body_text = " ".join(w["text"] for w in words if top_band <= w["top"] <= bottom_band)
    bottom_text = " ".join(w["text"] for w in words if w["top"] > bottom_band)

    email_re = r"[\w\.\-]+@[\w\.\-]+\.\w+"
    contact_in_top_or_bottom_only = (
        re.search(email_re, top_text + " " + bottom_text)
        and not re.search(email_re, body_text)
    )
    if contact_in_top_or_bottom_only:
        report.add(
            "Riesgo de encabezado/pie de página", STATUS_WARN,
            "El email solo aparece en la franja superior/inferior de la "
            "página 1. Si esa franja es un header/footer real de Word/PDF, "
            "algunos ATS (según guías de Adecco y Computrabajo Chile) no lo "
            "leerán. Verifica que tus datos de contacto estén en el cuerpo.",
        )
    else:
        report.add(
            "Riesgo de encabezado/pie de página", STATUS_PASS,
            "El contacto no depende exclusivamente de un header/footer.",
        )


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------

def run_checks(resume_path: Path, job_text: str = "") -> Report:
    report = Report()
    pages_text, pages_words = load_pdf(resume_path)
    full_text = "\n".join(pages_text)

    check_extractability(pages_text, report)
    check_columns_and_tables(pages_words, report)
    check_header_footer_risk(pages_words, report)
    check_contact_info(full_text, report)
    check_section_headers(full_text, report)
    check_quantification(full_text, report)
    check_action_verbs_and_weak_phrases(full_text, report)
    check_file(resume_path, report)
    check_length(pages_text, report)
    check_keyword_match(full_text, job_text, report)

    return report


def print_report(report: Report, resume_path: Path):
    icon = {STATUS_PASS: "✅", STATUS_WARN: "⚠️ ", STATUS_FAIL: "❌"}
    print(f"\n{'='*70}\nREPORTE ATS — {resume_path.name}\n{'='*70}")
    for c in report.checks:
        print(f"\n{icon[c.status]} [{c.status}] {c.name}")
        print(f"   {c.detail}")

    earned, total = report.score()
    pct = earned / total * 100 if total else 0
    print(f"\n{'-'*70}")
    print(f"PUNTAJE GENERAL: {earned:.1f}/{total}  ({pct:.0f}%)")
    if pct >= 85:
        veredicto = "Buen nivel de compatibilidad ATS."
    elif pct >= 60:
        veredicto = "Compatibilidad parcial — revisa los WARN antes de postular."
    else:
        veredicto = "Alto riesgo de ser descartado automáticamente — corrige los FAIL primero."
    print(f"Veredicto: {veredicto}")
    print(
        "\nNota: este puntaje es orientativo (igual que Jobscan/Resume Worded). "
        "No representa el score real de Buk, Workday, SAP SuccessFactors ni de "
        "ningún ATS propietario — cada uno tiene su propio algoritmo interno."
    )
    print(f"{'='*70}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Harness ATS para CVs en PDF orientado al mercado laboral chileno."
    )
    parser.add_argument("--resume", required=True, type=Path, help="Ruta al CV en PDF")
    parser.add_argument("--job", type=Path, default=None,
                         help="Ruta a un .txt con la descripción del cargo (opcional)")
    parser.add_argument("--json", type=Path, default=None,
                         help="Ruta donde guardar el reporte en formato JSON (opcional)")
    args = parser.parse_args()

    if not args.resume.exists():
        print(f"No se encontró el archivo: {args.resume}", file=sys.stderr)
        sys.exit(1)

    job_text = ""
    if args.job:
        if not args.job.exists():
            print(f"No se encontró el archivo de oferta: {args.job}", file=sys.stderr)
            sys.exit(1)
        job_text = args.job.read_text(encoding="utf-8", errors="ignore")

    report = run_checks(args.resume, job_text)
    print_report(report, args.resume)

    if args.json:
        args.json.write_text(
            json.dumps(report.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"Reporte JSON guardado en: {args.json}")


if __name__ == "__main__":
    main()
