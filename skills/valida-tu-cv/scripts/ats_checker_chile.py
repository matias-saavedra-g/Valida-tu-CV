#!/usr/bin/env python3
"""
ats_checker_chile.py — Valida tu CV (linter de CV en PDF)
==========================================================

Analizador estático de CVs en PDF que funciona como un compilador o un linter
de código: cada regla tiene un código (``CV101``, ``CV201``...), una severidad
(``error``, ``warning``, ``note``), una ubicación (página y línea) y una
sugerencia de corrección (``ayuda``). Igual que ``rustc --explain E0382``,
cualquier regla se puede consultar con ``--explain CV201``.

Las reglas se agrupan en cinco categorías, siguiendo el embudo real de
selección (parseo automático -> ranking -> lectura humana de 6 a 10 s):

  CV1xx  Parseo del PDF      capa de texto, codificación, fuentes, ligaduras,
                             texto oculto, contenido activo, metadatos, archivo
  CV2xx  Diseño              columnas, tablas, encabezado/pie, márgenes,
                             tamaño de letra, gráficos, extensión
  CV3xx  Contenido           contacto, secciones estándar, fechas, cronología,
                             datos sensibles, texto de plantilla
  CV4xx  Redacción           logros cuantificados, verbos de acción, clichés
                             de IA, largo de viñetas, ortografía, repeticiones
  CV5xx  Palabras clave      coincidencia con la oferta, contexto de uso,
                             keyword stuffing, requisitos excluyentes

Fuentes principales (ver README para el detalle y la fecha de consulta):
  * xitanggg/open-resume (algoritmo de parser documentado)
  * srbhr/Resume-Matcher, sunnypatell/ats-screener (perfiles por ATS)
  * jsvine/pdfplumber, py-pdf/pypdf (motores de extracción)
  * Consenso de r/resumes, r/recruitinghell, r/humanresources y guías de
    reclutamiento (Adobe, Jobscan, Enhancv) sobre fallas de parseo.

Uso:
    python ats_checker_chile.py mi_cv.pdf
    python ats_checker_chile.py mi_cv.pdf --job oferta.txt
    python ats_checker_chile.py mi_cv.pdf --format json > reporte.json
    python ats_checker_chile.py mi_cv.pdf --format sarif > reporte.sarif
    python ats_checker_chile.py --explain CV201
    python ats_checker_chile.py --list-rules

Códigos de salida: 0 sin errores · 1 hay errores (o advertencias con
--strict) · 2 error de uso o archivo ilegible.

Desarrollado por Matías Ignacio Saavedra Guerra — Industrias MT
https://industriasmt.cl
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Callable, Dict, List, Optional, Tuple

try:
    import pdfplumber
except ImportError:  # pragma: no cover - se informa al usuario
    print("Falta la dependencia 'pdfplumber'. Instálala con:\n"
          "    pip install -r requirements.txt", file=sys.stderr)
    sys.exit(2)

try:  # pypdf: fuentes, cifrado, JavaScript, formularios, etiquetado
    import pypdf
except ImportError:  # pragma: no cover
    pypdf = None

try:  # pyspellchecker: ortografía (opcional)
    from spellchecker import SpellChecker
except ImportError:  # pragma: no cover
    SpellChecker = None


__version__ = "2.1.0"
TOOL_NAME = "Valida tu CV"
AUTHOR = "Matías Ignacio Saavedra Guerra"
AUTHOR_URL = "https://industriasmt.cl"

ERROR, WARNING, NOTE, PASS, SKIP = "error", "warning", "note", "pass", "skip"
SEVERITY_ORDER = {ERROR: 0, WARNING: 1, NOTE: 2, PASS: 3, SKIP: 4}
SEVERITY_FACTOR = {PASS: 1.0, NOTE: 0.9, WARNING: 0.5, ERROR: 0.0}
SEVERITY_ES = {ERROR: "error", WARNING: "advertencia", NOTE: "nota",
               PASS: "aprobado", SKIP: "omitido"}
# Compatibilidad con la API anterior (PASS/WARN/FAIL)
LEGACY_STATUS = {ERROR: "FAIL", WARNING: "WARN", NOTE: "PASS", PASS: "PASS"}

CATEGORIES = {
    "parseo": "Parseo del PDF",
    "diseno": "Diseño",
    "contenido": "Contenido",
    "redaccion": "Redacción",
    "keywords": "Palabras clave",
}

# Ponderación aproximada por plataforma. Basada en los perfiles públicos de
# sunnypatell/ats-screener y reportes de reclutadores; NO es el algoritmo real.
PLATFORM_PROFILES = [
    ("Workday", "Parser estricto; omite encabezados/pies y penaliza diseños creativos.",
     {"parseo": .30, "diseno": .30, "contenido": .20, "redaccion": .10, "keywords": .10}),
    ("Taleo (Oracle)", "Coincidencia literal de palabras clave; la más estricta.",
     {"parseo": .25, "diseno": .20, "contenido": .15, "redaccion": .05, "keywords": .35}),
    ("iCIMS", "Coincidencia semántica (ML); sensible a columnas y cajas de texto.",
     {"parseo": .25, "diseno": .30, "contenido": .20, "redaccion": .10, "keywords": .15}),
    ("SAP SuccessFactors", "Parser Textkernel y normalización de habilidades.",
     {"parseo": .30, "diseno": .20, "contenido": .20, "redaccion": .10, "keywords": .20}),
    ("Greenhouse", "Sin puntaje automático; revisión humana con búsquedas booleanas.",
     {"parseo": .20, "diseno": .15, "contenido": .25, "redaccion": .30, "keywords": .10}),
    ("Lever", "Búsqueda por raíces de palabras; no reconoce abreviaturas.",
     {"parseo": .20, "diseno": .15, "contenido": .25, "redaccion": .25, "keywords": .15}),
]

SOURCES = {
    "openresume": "OpenResume — algoritmo del parser (github.com/xitanggg/open-resume)",
    "atsscreener": "ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener)",
    "resumematcher": "Resume-Matcher (github.com/srbhr/Resume-Matcher)",
    "reddit": "Consenso de r/resumes, r/recruitinghell y r/humanresources",
    "adobe": "Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources)",
    "jobscan": "Jobscan — tablas y columnas en ATS (jobscan.co/blog/resume-tables-columns-ats)",
    "pdftex": "pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode",
    "pdfspec": "ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado",
    "simplify": "Simplify — señales de CVs escritos con IA (simplify.jobs/blog)",
    "chile": "Guías de Laborum, Computrabajo y Adecco Chile",
    "ley21719": "Ley 21.719 de protección de datos personales (Chile)",
}


# ---------------------------------------------------------------------------
# Utilidades de texto
# ---------------------------------------------------------------------------

def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c))


def norm(s: str) -> str:
    """Minúsculas, sin tildes y con ligaduras expandidas (NFKD)."""
    return strip_accents(s).lower()


def shorten(s: str, n: int = 110) -> str:
    s = re.sub(r"\s+", " ", s).strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def is_pua(text: str) -> bool:
    """True si algún carácter está en el área de uso privado de Unicode (íconos)."""
    return any(0xE000 <= ord(c) <= 0xF8FF or 0xF0000 <= ord(c) <= 0xFFFFD for c in text)


STOPWORDS = set("""
a al algo algunas algunos ante antes aquel aquella aquellas aquellos aqui asi
aun aunque cada como con contra cual cuales cuando de del desde donde dos e el
ella ellas ellos en entre era eran es esa esas ese eso esos esta estaba estado
estan estar estas este esto estos fue fueron ha han hasta hay la las le les lo
los mas me mi mis mucho muy nada ni no nos nuestra nuestro o os otra otro otros
para pero poco por porque que quien quienes se sea segun ser si sido sin sobre
solo son su sus tambien tanto te tener tiene tienen todo todos tu tus un una
uno unos usted y ya yo
the of and to in for on with at by from as an or is are be will you your we our
this that these those it its can has have who which their they them other into
about per via all any more most such than then there also not but if so do does
buscamos requisitos requisito ofrecemos empresa cargo puesto persona candidato
candidata postulante postular postulacion deseable excluyente funciones funcion
responsabilidades beneficios horario jornada lunes viernes sueldo renta liquida
años ano anos experiencia minimo minima nivel conocimiento conocimientos manejo
trabajo trabajar equipo area areas importante empresa compania oportunidad
contrato indefinido plazo fijo modalidad hibrida presencial remoto region
santiago chile valoraremos valorara sera seran debe deberas contar capacidad
avanzado avanzada intermedio intermedia basico basica solido solida buen buena
excelente deseables valorable valorables idealmente
etc ej ejemplo incluyendo including role position company job team work years
experience required preferred plus strong ability knowledge skills responsibilities
""".split())

ES_MARKERS = set("de la el en y los del las para con por una que como su al es".split())
EN_MARKERS = set("the and of to in for with on at as by is an from".split())

BULLET_CHARS = "•●▪■◦○▸►➢➤✓✔–—-*·❖◆♦→⁃∙◾◼"

# --- Títulos de sección -------------------------------------------------------
SECTION_VOCAB: Dict[str, List[str]] = {
    "experiencia": [
        "experiencia", "experiencia laboral", "experiencia profesional",
        "experiencia relevante", "historial laboral", "trayectoria laboral",
        "trayectoria profesional", "antecedentes laborales", "work experience",
        "experience", "professional experience", "employment history",
        "employment", "work history", "relevant experience", "practicas",
        "practicas profesionales", "internships", "experiencia en investigacion",
    ],
    "educacion": [
        "educacion", "formacion", "formacion academica", "antecedentes academicos",
        "estudios", "education", "academic background", "educacion y formacion",
        "formacion profesional", "titulos", "education and training",
    ],
    "habilidades": [
        "habilidades", "competencias", "conocimientos", "herramientas",
        "habilidades tecnicas", "conocimientos tecnicos", "competencias tecnicas",
        "skills", "technical skills", "core competencies", "tecnologias",
        "stack tecnologico", "aptitudes", "habilidades y herramientas",
        "software", "competencias clave", "hard skills", "soft skills",
        "habilidades blandas", "conocimientos informaticos", "informatica",
    ],
    "perfil": [
        "perfil", "perfil profesional", "resumen", "resumen profesional",
        "sobre mi", "acerca de mi", "extracto", "summary", "professional summary",
        "profile", "about me", "about", "presentacion", "perfil laboral",
    ],
    "proyectos": ["proyectos", "proyectos destacados", "projects",
                  "proyectos relevantes", "personal projects", "proyectos personales"],
    "certificaciones": [
        "certificaciones", "cursos", "cursos y certificaciones", "capacitaciones",
        "licencias", "certifications", "courses", "licenses",
        "licenses and certifications", "formacion complementaria",
        "cursos y capacitaciones", "diplomados",
    ],
    "idiomas": ["idiomas", "languages", "lenguajes"],
    "voluntariado": ["voluntariado", "volunteer", "volunteering",
                     "actividades extracurriculares", "extracurricular",
                     "extracurriculares", "liderazgo", "leadership"],
    "logros": ["logros", "premios", "reconocimientos", "awards", "honors",
               "achievements", "distinciones", "premios y reconocimientos"],
    "publicaciones": ["publicaciones", "publications", "investigacion", "research"],
    "referencias": ["referencias", "references", "referencias laborales"],
    "intereses": ["intereses", "hobbies", "pasatiempos", "interests"],
    "objetivo": ["objetivo", "objetivo profesional", "objective", "career objective",
                 "objetivo laboral"],
    "contacto": ["contacto", "datos personales", "informacion de contacto",
                 "contact", "personal information", "datos de contacto",
                 "informacion personal"],
}
HEADING_LOOKUP = {k: canon for canon, keys in SECTION_VOCAB.items() for k in keys}
CORE_HEADINGS = {"experiencia", "educacion", "habilidades", "competencias", "experience",
                 "education", "skills", "idiomas", "languages", "proyectos", "projects",
                 "certificaciones", "certifications", "formacion", "estudios", "perfil",
                 "resumen", "summary", "profile", "referencias", "references"}

CREATIVE_HEADINGS = {
    "mi trayectoria": "experiencia", "mi historia": "experiencia",
    "donde he estado": "experiencia", "donde he trabajado": "experiencia",
    "mi viaje": "experiencia", "my journey": "experiencia",
    "where i've been": "experiencia", "where ive been": "experiencia",
    "my story": "perfil", "quien soy": "perfil", "who i am": "perfil",
    "lo que se hacer": "habilidades", "lo que hago": "habilidades",
    "mis superpoderes": "habilidades", "superpoderes": "habilidades",
    "toolkit": "habilidades", "caja de herramientas": "habilidades",
    "mi caja de herramientas": "habilidades", "what i do": "habilidades",
    "my toolbox": "habilidades", "lo que aprendi": "educacion",
    "mi aprendizaje": "educacion", "things i've built": "proyectos",
    "cosas que he construido": "proyectos", "mi mundo": "intereses",
}

SECTION_LABELS = {
    "experiencia": "Experiencia", "educacion": "Educación",
    "habilidades": "Habilidades", "perfil": "Perfil", "proyectos": "Proyectos",
    "certificaciones": "Certificaciones", "idiomas": "Idiomas",
    "voluntariado": "Voluntariado", "logros": "Logros",
    "publicaciones": "Publicaciones", "referencias": "Referencias",
    "intereses": "Intereses", "objetivo": "Objetivo", "contacto": "Contacto",
    "encabezado": "Encabezado", "desconocida": "Sin clasificar",
}

# --- Verbos y frases -----------------------------------------------------------
ACTION_STEMS_ES = (
    "lider", "gestion", "desarroll", "disen", "implement", "optimiz", "coordin",
    "analiz", "reduj", "reduc", "aument", "cree", "creo", "crea", "supervis",
    "automatiz", "ejecut", "logr", "mejor", "lanz", "constru", "negoci",
    "capacit", "dirig", "administr", "planific", "program", "integr", "migr",
    "increment", "ahorr", "gener", "impuls", "establec", "evalu", "resolv",
    "mantuv", "manten", "document", "investig", "model", "simul", "calcul",
    "fabric", "instal", "repar", "diagnostic", "conduj", "conduc", "dise",
    "elabor", "estandariz", "facilit", "form", "fund", "identific", "imparti",
    "aplic", "consolid", "control", "defin", "despleg", "digitaliz", "dise",
    "entren", "escal", "estructur", "expand", "garantiz", "inici", "innov",
    "mentor", "minimiz", "maximiz", "moderniz", "obtuv", "obten", "organiz",
    "produj", "propus", "public", "recuper", "rediseñ", "redisen", "refactor",
    "reorganiz", "transform", "valid", "verific", "vend", "asesor", "audit",
    "cerr", "contrat", "dict", "ensen", "atend", "colabor", "particip", "apoy",
    "realic", "realiz", "elabor", "mantuve", "obtuve", "gane", "gano",
)
ACTION_STEMS_EN = (
    "led", "lead", "manag", "develop", "design", "implement", "optimiz", "coordinat",
    "analyz", "reduc", "increas", "creat", "supervis", "automat", "execut",
    "achiev", "improv", "launch", "built", "build", "negotiat", "train", "direct",
    "administer", "plan", "program", "integrat", "migrat", "sav", "generat",
    "drove", "drive", "establish", "evaluat", "resolv", "maintain", "document",
    "research", "model", "simulat", "calculat", "fabricat", "install", "repair",
    "diagnos", "conduct", "deliver", "engineer", "architect", "ship", "scal",
    "cut", "grew", "grow", "won", "mentor", "own", "authored", "wrote", "test",
    "deploy", "refactor", "transform", "validat", "sold", "closed", "taught",
    "found", "co-found", "organiz", "produc", "publish", "secur", "streamlin",
)
WEAK_PHRASES = [
    "responsable de", "responsable del", "encargado de", "encargada de",
    "a cargo de", "tareas de", "tareas varias", "funciones de", "apoyo en",
    "ayude a", "ayude en", "colabore en", "fui parte de", "me encargaba de",
    "responsible for", "duties included", "helped with", "worked on",
    "assisted with", "tasked with", "involved in", "in charge of",
]

AI_CLICHES = [
    # inglés
    "spearheaded", "spearheading", "leveraged", "leveraging", "synergy",
    "synergies", "passionate about", "results-driven", "results driven",
    "detail-oriented", "fast-paced environment", "proven track record",
    "go-getter", "think outside the box", "team player", "self-starter",
    "highly motivated", "orchestrated", "seamlessly", "cutting-edge",
    "delve", "testament to", "dynamic professional", "robust solutions",
    "best-in-class", "thought leader", "value-add", "game-changer",
    "transformative", "meticulous", "adept at",
    # español
    "apasionado por", "apasionada por", "orientado a resultados",
    "orientada a resultados", "proactivo", "proactiva", "sinergia", "sinergias",
    "entorno dinamico", "entornos dinamicos", "altamente motivado",
    "altamente motivada", "pensar fuera de la caja", "solida trayectoria",
    "trayectoria comprobada", "comprobada experiencia", "de vanguardia",
    "impulsar la innovacion", "aprovechando", "apalanque", "lidere la transformacion",
    "capacidad de trabajo bajo presion", "excelentes habilidades de comunicacion",
    "persona responsable", "gran capacidad de", "versatil", "resiliente",
    "meticuloso", "meticulosa", "soluciones robustas", "de manera eficiente y eficaz",
]
RESULT_TEMPLATES = re.compile(
    r"(resulting in|which resulted in|lo que (?:resulto|permitio|derivo) en|"
    r"logrando|lo que se tradujo en|generando un)", re.IGNORECASE)

STINT_MARKERS = re.compile(
    r"(practica|pasantia|intern|internship|contrato|proyecto|project|freelance|"
    r"temporal|part[- ]time|medio tiempo|reemplazo|voluntari|consultor|contract|"
    r"seasonal|temporada|ayudant|beca|summer)", re.IGNORECASE)

SENSITIVE_PATTERNS = [
    (r"\bfecha de nacimiento\b|\bf\. de nac\b|\bnacimiento\s*:|\bdate of birth\b|\bdob\b",
     "fecha de nacimiento"),
    (r"\bedad\s*:|\b\d{2}\s+anos de edad\b|\bage\s*:", "edad"),
    (r"\bestado civil\b|\b(soltero|soltera|casado|casada|divorciado|divorciada|viudo|viuda)\b|\bmarital status\b",
     "estado civil"),
    (r"\bnacionalidad\s*:|\bnationality\s*:", "nacionalidad"),
    (r"\breligion\b", "religión"),
    (r"\bhijos\s*:|\bn(?:°|º|o)?\.? de hijos\b|\bchildren\s*:", "hijos"),
    (r"\bprevision\s*:|\bisapre\b|\bfonasa\b|\bafp\s*:", "previsión de salud / AFP"),
    (r"\bsexo\s*:|\bgenero\s*:|\bgender\s*:", "sexo / género"),
    (r"\bpeso\s*:|\bestatura\s*:", "datos físicos"),
]

PLACEHOLDER_PATTERNS = [
    r"lorem ipsum", r"\btu nombre\b", r"\bnombre apellido\b", r"\byour name\b",
    r"\bcompany name\b", r"\bnombre de la empresa\b", r"\bnombre empresa\b",
    r"correo@ejemplo", r"email@example", r"@example\.com", r"\bxxx+\b",
    r"\[[a-z ]{3,30}\]", r"\binserte\b", r"\binsert (your|text)\b",
    r"\bjohn doe\b", r"\bjane doe\b", r"\bcargo aqui\b",
    r"\bfecha aqui\b", r"\btexto de ejemplo\b",
]

UNPRO_EMAIL = re.compile(
    r"(xd|lol|sexy|hot|crazy|loc[oa]|bebe|baby|666|420|gamer|killer|princes|"
    r"kawaii|diabl|angel|cute|love|amor|chik|chic[oa]|papi|mami|weed|boss|"
    r"ninja|dark|pikachu|naruto|otaku|69(?!\d))", re.IGNORECASE)

CHILE_LOCATIONS = [
    "santiago", "region metropolitana", "valparaiso", "vina del mar",
    "concepcion", "antofagasta", "temuco", "rancagua", "talca", "arica",
    "iquique", "la serena", "coquimbo", "puerto montt", "valdivia", "osorno",
    "punta arenas", "chillan", "calama", "copiapo", "los angeles", "curico",
    "maipu", "providencia", "las condes", "nunoa", "la florida", "puente alto",
    "vitacura", "lo barnechea", "san bernardo", "quilicura", "pudahuel",
    "estacion central", "san miguel", "macul", "penalolen", "la reina",
    "recoleta", "independencia", "cerrillos", "huechuraba", "chile", "remoto",
    "remote",
]

# --- Fechas ---------------------------------------------------------------------
MONTHS = {
    "ene": 1, "enero": 1, "jan": 1, "january": 1,
    "feb": 2, "febrero": 2, "february": 2,
    "mar": 3, "marzo": 3, "march": 3,
    "abr": 4, "abril": 4, "apr": 4, "april": 4,
    "may": 5, "mayo": 5,
    "jun": 6, "junio": 6, "june": 6,
    "jul": 7, "julio": 7, "july": 7,
    "ago": 8, "agosto": 8, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "set": 9, "septiembre": 9, "setiembre": 9, "september": 9,
    "oct": 10, "octubre": 10, "october": 10,
    "nov": 11, "noviembre": 11, "november": 11,
    "dic": 12, "diciembre": 12, "dec": 12, "december": 12,
}
MONTH_FULL = {"enero", "january", "febrero", "february", "marzo", "march", "abril",
              "april", "junio", "june", "julio", "july", "agosto", "august",
              "septiembre", "setiembre", "september", "octubre", "october",
              "noviembre", "november", "diciembre", "december"}
MONTH_ABBR = {"ene", "jan", "feb", "mar", "abr", "apr", "jun", "jul", "ago", "aug",
              "sep", "sept", "set", "oct", "nov", "dic", "dec"}
_MON_ALT = "|".join(sorted(MONTHS, key=len, reverse=True))
DATE_PATTERNS = [
    ("texto", re.compile(
        rf"\b(?P<mon>{_MON_ALT})\.?(?:\s+de|\s+del)?[\s,]*(?P<year>(?:19|20)\d{{2}})\b")),
    ("aaaa-mm", re.compile(r"\b(?P<year>(?:19|20)\d{2})\s*[/\-.]\s*(?P<num>0[1-9]|1[0-2])\b")),
    ("mm/aaaa", re.compile(r"\b(?P<num>0?[1-9]|1[0-2])\s*[/\-.]\s*(?P<year>(?:19|20)\d{2})\b")),
    ("mm/aa", re.compile(r"\b(?P<num>0[1-9]|1[0-2])/(?P<yy>\d{2})\b")),
    ("aaaa", re.compile(r"\b(?P<year>(?:19|20)\d{2})\b")),
]
PRESENT_RE = re.compile(
    r"\b(presente|actualidad|actual|a la fecha|hoy|en curso|present|current|now|today|ongoing)\b")
RANGE_SEP_RE = re.compile(r"^\s*(?:-|–|—|−|~|a|al|hasta|to|until|till)?\s*$")


@dataclass
class DateTok:
    start: int
    end: int
    year: int
    month: Optional[int]
    fmt: str
    raw: str
    present: bool = False


def find_dates(ntext: str) -> List[DateTok]:
    """Encuentra fechas en texto ya normalizado (minúsculas, sin tildes)."""
    toks: List[DateTok] = []
    taken: List[Tuple[int, int]] = []

    def free(a: int, b: int) -> bool:
        return all(b <= x or a >= y for x, y in taken)

    for fmt, rx in DATE_PATTERNS:
        for m in rx.finditer(ntext):
            if not free(m.start(), m.end()):
                continue
            gd = m.groupdict()
            if fmt == "texto":
                mon = gd["mon"]
                month = MONTHS[mon]
                year = int(gd["year"])
                if mon in MONTH_FULL and mon not in MONTH_ABBR:
                    sub = "mes completo"
                elif mon in MONTH_ABBR:
                    sub = "mes abreviado"
                else:
                    sub = "mes (ambiguo)"
                tok = DateTok(m.start(), m.end(), year, month, sub, m.group(0))
            elif fmt == "mm/aa":
                yy = int(gd["yy"])
                year = 2000 + yy if yy <= 69 else 1900 + yy
                tok = DateTok(m.start(), m.end(), year, int(gd["num"]), "mm/aa", m.group(0))
            elif fmt == "aaaa":
                tok = DateTok(m.start(), m.end(), int(gd["year"]), None, "aaaa", m.group(0))
            else:
                tok = DateTok(m.start(), m.end(), int(gd["year"]), int(gd["num"]), fmt, m.group(0))
            toks.append(tok)
            taken.append((m.start(), m.end()))
    for m in PRESENT_RE.finditer(ntext):
        if free(m.start(), m.end()):
            toks.append(DateTok(m.start(), m.end(), 0, None, "presente", m.group(0), True))
    toks.sort(key=lambda t: t.start)
    return toks


@dataclass
class DateRange:
    start: DateTok
    end: DateTok
    line: "Line"

    def months(self, today: date) -> Tuple[int, int]:
        s = self.start.year * 12 + (self.start.month or 1) - 1
        if self.end.present:
            e = today.year * 12 + today.month - 1
        else:
            e = self.end.year * 12 + (self.end.month or 12) - 1
        return s, e


def find_ranges(ntext: str, line: "Line") -> List[DateRange]:
    toks = find_dates(ntext)
    out = []
    for a, b in zip(toks, toks[1:]):
        if a.present:
            continue
        between = ntext[a.end:b.start]
        if RANGE_SEP_RE.match(between):
            out.append(DateRange(a, b, line))
    return out


# ---------------------------------------------------------------------------
# Modelo de documento
# ---------------------------------------------------------------------------

@dataclass
class Line:
    text: str
    page: int
    idx: int            # número de línea dentro de la página (1..n)
    x0: float
    x1: float
    top: float
    bottom: float
    size: float
    bold: bool
    section: str = "encabezado"
    heading: Optional[str] = None

    @property
    def ntext(self) -> str:
        return norm(self.text)


@dataclass
class Bullet:
    text: str
    first: Line
    glyph: str
    drawn: bool = False   # viñeta dibujada como figura (no es un carácter del texto)


@dataclass
class PageInfo:
    number: int
    width: float
    height: float
    rotation: int
    text: str
    words: list
    chars: list
    images: list
    rects: list
    curves: list
    table_count: int
    lines: List[Line] = field(default_factory=list)


@dataclass
class Doc:
    path: Path
    filename: str
    size_bytes: int
    job_text: str = ""
    pages: List[PageInfo] = field(default_factory=list)
    lines: List[Line] = field(default_factory=list)
    full_text: str = ""
    meta: dict = field(default_factory=dict)
    pdf: dict = field(default_factory=dict)
    body_size: float = 0.0
    bullets: List[Bullet] = field(default_factory=list)
    open_error: Optional[str] = None

    # ---- vistas derivadas -------------------------------------------------
    @property
    def ntext(self) -> str:
        return norm(self.full_text)

    def section_lines(self, *names: str) -> List[Line]:
        return [l for l in self.lines if l.section in names and not l.heading]

    @property
    def headings(self) -> List[Line]:
        return [l for l in self.lines if l.heading]

    @property
    def sections_found(self) -> List[str]:
        seen: List[str] = []
        for l in self.headings:
            if l.heading not in seen:
                seen.append(l.heading)
        return seen

    @property
    def word_count(self) -> int:
        return len(re.findall(r"\w+", self.full_text))

    @property
    def language(self) -> str:
        return detect_language(self.full_text)

    def experience_ranges(self) -> List[DateRange]:
        out: List[DateRange] = []
        for l in self.section_lines("experiencia"):
            out.extend(find_ranges(l.ntext, l))
        return out


def detect_language(text: str) -> str:
    toks = re.findall(r"[a-záéíóúñ]+", text.lower())
    es = sum(1 for t in toks if strip_accents(t) in ES_MARKERS)
    en = sum(1 for t in toks if t in EN_MARKERS)
    if es == en == 0:
        return "desconocido"
    return "es" if es >= en else "en"


def _font_family(fontname: str) -> str:
    name = fontname.split("+", 1)[-1]
    name = re.split(r"[-,]", name)[0]
    name = re.sub(r"(MT|PS|Std|Pro|LT)$", "", name)
    name = re.sub(r"(Bold|Italic|Regular|Light|Medium|Semibold|SemiBold|Black|Oblique|"
                  r"Heavy|Book|Roman|Condensed|Narrow|Thin|ExtraBold|Demi)+$", "", name)
    return name or fontname


# Fuentes negritas de TeX: Computer Modern (CMBX10, CMB10, CMSSBX10), EC (ECBX1095),
# cm-super (SFBX1095, SFSX1095) y TS1 (TCBX1095). No llevan "Bold" en el nombre.
TEX_BOLD_RE = re.compile(r"^(?:CM|EC|SF|TC)(?:SS)?(?:BX|SX|DC|B\d)", re.IGNORECASE)


def _is_bold(fontname: str) -> bool:
    if re.search(r"bold|black|heavy|semibold|demi", fontname, re.IGNORECASE):
        return True
    return bool(TEX_BOLD_RE.match(fontname.split("+", 1)[-1]))


def _classify_heading(line: Line, body_size: float, first_page_top: bool) -> Optional[str]:
    raw = line.text.strip()
    n = norm(raw).strip(" :.-–—|•·_*#\t")
    n = re.sub(r"\s+", " ", n)
    if not n or len(n) > 48 or len(n.split()) > 6:
        return None
    styled = (line.bold or raw.isupper() or raw.endswith(":") or line.size >= body_size + 1)
    if n in HEADING_LOOKUP:
        # Palabras sueltas ambiguas ("Software", "Liderazgo") pueden ser un
        # ítem de una lista: solo cuentan como título si tienen estilo de título.
        if " " in n or n in CORE_HEADINGS or styled:
            return HEADING_LOOKUP[n]
        return None
    if n in CREATIVE_HEADINGS and styled:
        return "creativa:" + CREATIVE_HEADINGS[n]
    for key, canon in HEADING_LOOKUP.items():
        if n.startswith(key + " ") and len(n.split()) <= 5 and (line.bold or raw.isupper()):
            return canon
    letters = [c for c in raw if c.isalpha()]
    if (not first_page_top and letters and len(letters) >= 4
            and all(c.isupper() for c in letters)
            and (line.bold or line.size >= body_size + 1)
            and len(n.split()) <= 4 and "@" not in raw and not re.search(r"\d", raw)):
        return "desconocida"
    return None


def load_document(path: Path, job_text: str = "", display_name: Optional[str] = None) -> Doc:
    doc = Doc(path=path, filename=display_name or path.name,
              size_bytes=path.stat().st_size if path.exists() else 0,
              job_text=job_text or "")

    # --- pypdf: información estructural ------------------------------------------
    doc.pdf = {"encrypted": False, "needs_password": False, "can_extract": True,
               "javascript": False, "form_fields": 0, "embedded_files": 0,
               "tagged": False, "fonts": [], "pypdf": pypdf is not None}
    if pypdf is not None:
        try:
            reader = pypdf.PdfReader(str(path), strict=False)
            if reader.is_encrypted:
                doc.pdf["encrypted"] = True
                try:
                    ok = reader.decrypt("")
                    if not ok:
                        doc.pdf["needs_password"] = True
                except Exception:
                    doc.pdf["needs_password"] = True
                if not doc.pdf["needs_password"]:
                    try:
                        perms = reader.user_access_permissions
                        if perms is not None and not (perms & pypdf.constants.UserAccessPermissions.EXTRACT):
                            doc.pdf["can_extract"] = False
                    except Exception:
                        pass
            if not doc.pdf["needs_password"]:
                _inspect_pypdf(reader, doc)
        except Exception as exc:  # PDF corrupto o no-PDF
            doc.pdf["pypdf_error"] = str(exc)

    if doc.pdf["needs_password"]:
        doc.open_error = "password"
        return doc

    # --- pdfplumber: texto, geometría y fuentes ----------------------------------
    try:
        pdf = pdfplumber.open(str(path))
    except Exception as exc:
        doc.open_error = f"{type(exc).__name__}: {exc}"
        return doc

    with pdf:
        doc.meta = {k: (v.decode("latin-1", "ignore") if isinstance(v, bytes) else str(v))
                    for k, v in (pdf.metadata or {}).items()}
        size_counter: Counter = Counter()
        for pno, page in enumerate(pdf.pages, start=1):
            try:
                text = page.extract_text() or ""
            except Exception:
                text = ""
            try:
                words = page.extract_words(extra_attrs=["fontname", "size"]) or []
            except Exception:
                words = []
            chars = [
                {"text": c.get("text", ""), "x0": c["x0"], "x1": c["x1"], "top": c["top"],
                 "bottom": c["bottom"], "size": round(float(c.get("size", 0)), 1),
                 "fontname": c.get("fontname", ""),
                 "color": c.get("non_stroking_color")}
                for c in page.chars
            ]
            for c in chars:
                if c["text"].strip():
                    size_counter[round(c["size"] * 2) / 2] += 1
            try:
                tables = page.find_tables()
                table_count = sum(1 for t in tables
                                  if len(t.rows) >= 2 and max((len(r.cells) for r in t.rows), default=0) >= 2)
            except Exception:
                table_count = 0
            info = PageInfo(
                number=pno, width=float(page.width), height=float(page.height),
                rotation=int(page.rotation or 0) if hasattr(page, "rotation") else 0,
                text=text, words=words, chars=chars,
                images=[{k: im.get(k) for k in ("x0", "x1", "top", "bottom", "width", "height")}
                        for im in page.images],
                rects=[{"x0": r["x0"], "x1": r["x1"], "top": r["top"], "bottom": r["bottom"],
                        "width": r["width"], "height": r["height"],
                        "fill": r.get("fill"), "color": r.get("non_stroking_color")}
                       for r in page.rects],
                curves=[{"x0": cv["x0"], "x1": cv["x1"], "top": cv["top"], "bottom": cv["bottom"],
                         "fill": cv.get("fill")} for cv in page.curves],
                table_count=table_count,
            )
            try:
                raw_lines = page.extract_text_lines(return_chars=True, strip=True)
            except Exception:
                raw_lines = []
            for i, rl in enumerate(raw_lines, start=1):
                lchars = [c for c in rl.get("chars", []) if c.get("text", "").strip()]
                sizes = Counter(round(float(c.get("size", 0)), 1) for c in lchars)
                bolds = sum(1 for c in lchars if _is_bold(c.get("fontname", "")))
                info.lines.append(Line(
                    text=rl["text"], page=pno, idx=i, x0=float(rl["x0"]), x1=float(rl["x1"]),
                    top=float(rl["top"]), bottom=float(rl["bottom"]),
                    size=sizes.most_common(1)[0][0] if sizes else 0.0,
                    bold=bool(lchars) and bolds / len(lchars) > 0.6,
                ))
            doc.pages.append(info)
        if size_counter:
            doc.body_size = size_counter.most_common(1)[0][0]

    doc.full_text = "\n".join(p.text for p in doc.pages)
    doc.lines = [l for p in doc.pages for l in p.lines]
    _assign_sections(doc)
    doc.bullets = _build_bullets(doc)
    return doc


def _inspect_pypdf(reader, doc: Doc) -> None:
    root = reader.trailer.get("/Root", {})
    try:
        root = root.get_object()
    except Exception:
        pass
    try:
        names = root.get("/Names")
        names = names.get_object() if names is not None else None
        if names is not None and "/JavaScript" in names:
            doc.pdf["javascript"] = True
        if names is not None and "/EmbeddedFiles" in names:
            ef = names["/EmbeddedFiles"].get_object()
            doc.pdf["embedded_files"] = max(1, len(ef.get("/Names", [])) // 2)
        oa = root.get("/OpenAction")
        if oa is not None:
            oa = oa.get_object()
            if isinstance(oa, dict) and oa.get("/S") == "/JavaScript":
                doc.pdf["javascript"] = True
        acro = root.get("/AcroForm")
        if acro is not None:
            fields = acro.get_object().get("/Fields", [])
            doc.pdf["form_fields"] = len(fields)
        mark = root.get("/MarkInfo")
        if (mark is not None and mark.get_object().get("/Marked")) or "/StructTreeRoot" in root:
            doc.pdf["tagged"] = True
    except Exception:
        pass

    seen = set()
    fonts = []
    for page in reader.pages:
        try:
            res = page.get("/Resources")
            res = res.get_object() if res is not None else None
            fdict = res.get("/Font") if res is not None else None
            fdict = fdict.get_object() if fdict is not None else {}
        except Exception:
            continue
        for _, ref in fdict.items():
            try:
                f = ref.get_object()
            except Exception:
                continue
            base = str(f.get("/BaseFont", "(sin nombre)")).lstrip("/")
            subtype = str(f.get("/Subtype", "")).lstrip("/")
            key = (base, subtype)
            if key in seen:
                continue
            seen.add(key)
            desc = None
            if subtype == "Type0":
                try:
                    desc_font = f["/DescendantFonts"][0].get_object()
                    desc = desc_font.get("/FontDescriptor")
                except Exception:
                    desc = None
            else:
                desc = f.get("/FontDescriptor")
            embedded = False
            if desc is not None:
                try:
                    d = desc.get_object()
                    embedded = any(k in d for k in ("/FontFile", "/FontFile2", "/FontFile3"))
                except Exception:
                    pass
            if subtype == "Type3":
                embedded = True  # los Type3 se definen dentro del PDF
            fonts.append({
                "name": base, "subtype": subtype, "embedded": embedded,
                "tounicode": "/ToUnicode" in f,
                "standard14": _is_standard14(base),
            })
    doc.pdf["fonts"] = fonts


STANDARD_14 = ("Times", "Helvetica", "Courier", "Symbol", "ZapfDingbats")


def _made_with_tex(doc: "Doc") -> bool:
    """True si el PDF salió de pdfTeX, XeTeX, LuaTeX u Overleaf."""
    producer = " ".join(str(doc.meta.get(k, "")) for k in ("Producer", "Creator", "PTEX.Fullbanner"))
    return bool(re.search(r"tex|overleaf", producer, re.IGNORECASE))


def _is_standard14(name: str) -> bool:
    n = name.split("+", 1)[-1]
    return any(n.startswith(s) for s in STANDARD_14)


def _assign_sections(doc: Doc) -> None:
    current = "encabezado"
    for i, line in enumerate(doc.lines):
        first_top = line.page == 1 and line.idx <= 2
        h = _classify_heading(line, doc.body_size or 10, first_top)
        if h:
            line.heading = h
            current = h.split(":", 1)[-1] if h.startswith("creativa:") else h
        line.section = current


CID_BULLET_RE = re.compile(r"^\(cid:\d+\)\s*")


def _bullet_glyph(text: str) -> Optional[str]:
    if not text:
        return None
    if CID_BULLET_RE.match(text):
        return "\ufffd"
    ch = text[0]
    if ch in BULLET_CHARS or is_pua(ch):
        if ch in "-*–—" and len(text) > 1 and text[1] not in " \t":
            return None
        return ch
    return None


def _drawn_bullet(line: Line, page: Optional[PageInfo]) -> Optional[str]:
    """Viñeta dibujada como figura a la izquierda de la línea (p. ej. el cuadrado
    negro que babel-spanish usa en LaTeX, o un círculo de TikZ). Devuelve '▪' o '•'."""
    if page is None or line.section == "encabezado":
        return None
    mid = (line.top + line.bottom) / 2
    for kind, shapes in (("▪", page.rects), ("•", page.curves)):
        for sh in shapes:
            w, h = sh["x1"] - sh["x0"], sh["bottom"] - sh["top"]
            if not (1.2 <= w <= 8 and 1.2 <= h <= 8 and 0.6 <= w / h <= 1.6):
                continue
            if sh.get("fill") is False:
                continue
            gap = line.x0 - sh["x1"]
            if 0.5 <= gap <= 20 and sh["top"] - 2 <= mid <= sh["bottom"] + 2 + line.size * 0.3:
                return kind
    return None


def _build_bullets(doc: Doc) -> List[Bullet]:
    bullets: List[Bullet] = []
    cur: Optional[Bullet] = None
    prev: Optional[Line] = None
    pages = {p.number: p for p in doc.pages}
    for line in doc.lines:
        if line.heading:
            cur, prev = None, line
            continue
        g = _bullet_glyph(line.text)
        drawn = None if g else _drawn_bullet(line, pages.get(line.page))
        if g:
            body = CID_BULLET_RE.sub("", line.text) if g == "\ufffd" else line.text[1:]
            cur = Bullet(text=body.strip(), first=line, glyph=g)
            bullets.append(cur)
        elif drawn:
            cur = Bullet(text=line.text.strip(), first=line, glyph=drawn, drawn=True)
            bullets.append(cur)
        elif (cur is not None and prev is not None and line.page == prev.page
              # con viñeta de texto, la continuación queda más a la derecha que el símbolo;
              # con viñeta dibujada, alineada con el texto de la primera línea
              and ((not cur.drawn and line.x0 > cur.first.x0 + 1.5)
                   or (cur.drawn and abs(line.x0 - cur.first.x0) <= 1.5))
              and 0 <= line.top - prev.bottom < max(prev.size, 8) * 1.1):
            nxt = line.text.strip()
            if re.search(r"[a-záéíóúñ]-$", cur.text) and nxt[:1].islower():
                cur.text = cur.text[:-1] + nxt   # palabra dividida con guion al final de la línea
            else:
                cur.text += " " + nxt
        else:
            cur = None
        prev = line
    return bullets


def statement_lines(doc: Doc) -> List[Tuple[str, Line]]:
    """Viñetas reconstruidas; si el CV no usa viñetas, líneas largas de experiencia."""
    if len(doc.bullets) >= 3:
        return [(b.text, b.first) for b in doc.bullets]
    lines = doc.section_lines("experiencia", "proyectos") or doc.lines
    return [(l.text, l) for l in lines if len(l.text.split()) >= 6]


# ---------------------------------------------------------------------------
# Diagnósticos y reglas
# ---------------------------------------------------------------------------

@dataclass
class Span:
    page: Optional[int] = None
    line: Optional[int] = None
    snippet: Optional[str] = None

    @classmethod
    def of(cls, line: Line, snippet: Optional[str] = None) -> "Span":
        return cls(line.page, line.idx, shorten(snippet if snippet is not None else line.text, 100))

    def to_dict(self) -> dict:
        return {"page": self.page, "line": self.line, "snippet": self.snippet}


@dataclass
class Diagnostic:
    code: str
    severity: str
    message: str
    spans: List[Span] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    help: Optional[str] = None

    @property
    def rule(self) -> "Rule":
        return RULES[self.code]

    def to_dict(self) -> dict:
        r = self.rule
        return {
            "code": self.code, "rule": r.slug, "title": r.title,
            "category": r.category, "category_label": CATEGORIES[r.category],
            "severity": self.severity, "severity_label": SEVERITY_ES[self.severity],
            "message": self.message, "spans": [s.to_dict() for s in self.spans],
            "notes": self.notes, "help": self.help or (r.help if self.severity in (ERROR, WARNING, NOTE) else None),
            "weight": r.weight,
        }


@dataclass
class Rule:
    code: str
    slug: str
    category: str
    title: str
    weight: float
    explain: str
    help: str
    sources: Tuple[str, ...] = ()
    needs_job: bool = False
    fn: Optional[Callable] = None


RULES: Dict[str, Rule] = {}


def rule(code: str, slug: str, category: str, title: str, weight: float,
         explain: str, help: str, sources: Tuple[str, ...] = (), needs_job: bool = False):
    def deco(fn):
        RULES[code] = Rule(code, slug, category, title, weight, explain.strip(),
                           help, sources, needs_job, fn)
        return fn
    return deco


class Emitter:
    def __init__(self, code: str):
        self.code = code
        self.diags: List[Diagnostic] = []

    def _add(self, sev, msg, spans=None, notes=None, help=None):
        uniq, seen = [], set()
        for sp in spans or []:
            key = (sp.page, sp.line, sp.snippet)
            if key not in seen:
                seen.add(key)
                uniq.append(sp)
        self.diags.append(Diagnostic(self.code, sev, msg, uniq, list(notes or []), help))

    def error(self, msg, **kw):
        self._add(ERROR, msg, **kw)

    def warn(self, msg, **kw):
        self._add(WARNING, msg, **kw)

    def note(self, msg, **kw):
        self._add(NOTE, msg, **kw)

    def skip(self, msg):
        self._add(SKIP, msg)


# ============================================================================
# CV1xx — Parseo del PDF
# ============================================================================

@rule("CV100", "pdf-valido", "parseo", "El archivo es un PDF válido", 5,
      """
El archivo debe ser un PDF legible (ISO 32000). Si la estructura interna está
dañada, el portal de empleo o el ATS rechazará la carga o guardará un archivo
vacío. Suele ocurrir con PDFs descargados a medias, renombrados desde .docx o
generados por conversores en línea de baja calidad.
""", "Vuelve a exportar el CV desde el editor original (Word, Google Docs, LaTeX) con 'Guardar como PDF'.",
      ("pdfspec",))
def check_pdf_valid(doc: Doc, r: Emitter):
    if doc.open_error and doc.open_error != "password":
        r.error(f"no se pudo abrir el archivo como PDF ({doc.open_error})")
        return None
    with open(doc.path, "rb") as fh:
        head = fh.read(1024)
    if b"%PDF-" not in head:
        r.error("el archivo no comienza con la firma '%PDF-'; puede ser otro formato renombrado a .pdf")
        return None
    if doc.pdf.get("pypdf_error"):
        r.warn("el PDF tiene errores estructurales menores; algunos lectores podrían fallar",
               notes=[doc.pdf["pypdf_error"][:160]])
        return None
    if not doc.pages:
        r.error("el PDF no contiene páginas")
        return None
    return f"PDF válido con {plural(len(doc.pages), 'página', 'páginas')}."


@rule("CV101", "cifrado", "parseo", "Sin contraseña ni restricciones de copia", 5,
      """
Un PDF protegido con contraseña no puede ser leído por ningún ATS. Un PDF con
permisos restringidos (copia o extracción de texto deshabilitada) puede abrirse,
pero varios parsers respetan esa restricción y no extraen el texto: el CV
queda como un documento vacío en la base de datos del reclutador.
""", "Quita la protección: en Acrobat, 'Proteger > Quitar seguridad'; o vuelve a exportar sin cifrado.",
      ("pdfspec", "adobe"))
def check_encryption(doc: Doc, r: Emitter):
    if doc.pdf.get("needs_password"):
        r.error("el PDF está protegido con contraseña; ningún ATS podrá leerlo")
    elif doc.pdf.get("encrypted") and not doc.pdf.get("can_extract"):
        r.error("el PDF está cifrado y prohíbe la extracción de texto",
                notes=["algunos parsers respetan este permiso y guardan el CV sin texto"])
    elif doc.pdf.get("encrypted"):
        r.note("el PDF está cifrado (sin contraseña de apertura); algunos portales antiguos lo rechazan")
    else:
        return "El PDF no está cifrado."


@rule("CV102", "capa-de-texto", "parseo", "Capa de texto seleccionable (prueba de texto plano)", 5,
      """
Equivale a la 'prueba de Notepad': seleccionar todo, copiar y pegar en un
editor de texto plano. Si no hay texto, el ATS recibe un CV vacío: sin nombre,
sin contacto, sin experiencia. Es la causa más común de 'invisibilidad' en los
filtros del reclutador, más que un rechazo automático.
""", "Exporta desde Word/Google Docs con 'Guardar como PDF' (no 'Imprimir como imagen'); evita escanear el CV.",
      ("adobe", "reddit", "openresume"))
def check_text_layer(doc: Doc, r: Emitter):
    total = len(doc.full_text.strip())
    if total == 0:
        r.error("no se pudo extraer ningún texto del PDF",
                notes=["el ATS verá un CV vacío: probablemente es una imagen, un escaneo o texto convertido a curvas"])
    elif total < 400:
        r.warn(f"solo se extrajeron {total} caracteres de texto",
               notes=["gran parte del contenido podría estar en imágenes, íconos o cajas de texto no estándar"])
    else:
        return f"Se extrajeron {total} caracteres de texto seleccionable."


@rule("CV103", "paginas-escaneadas", "parseo", "Páginas escaneadas o convertidas en imagen", 5,
      """
Una página compuesta por una imagen grande y poco o nada de texto es un escaneo
o una exportación 'como imagen' (común en Canva y apps móviles). Si además
tiene texto, ese texto proviene de OCR, cuya calidad varía y suele introducir
errores en nombres, correos y fechas.
""", "Genera el PDF directamente desde el editor de texto, no desde una foto o escaneo.",
      ("adobe", "reddit"))
def check_scanned(doc: Doc, r: Emitter):
    found = False
    for p in doc.pages:
        area = p.width * p.height or 1
        img_area = sum((im.get("width") or 0) * (im.get("height") or 0) for im in p.images)
        nchars = sum(1 for c in p.chars if c["text"].strip())
        if img_area / area > 0.5 and nchars < 80:
            r.error(f"la página {p.number} es una imagen sin texto (escaneo o exportación como imagen)",
                    spans=[Span(p.number)])
            found = True
        elif img_area / area > 0.6:
            r.note(f"la página {p.number} está cubierta por una imagen con texto encima (posible OCR)",
                   spans=[Span(p.number)],
                   notes=["si el texto viene de un OCR, revisa que correo, teléfono y fechas se extraigan bien"])
            found = True
    if not found:
        return "Ninguna página es un escaneo o una imagen completa."


@rule("CV104", "texto-en-curvas", "parseo", "Texto convertido a contornos vectoriales", 4,
      """
Algunas herramientas de diseño (Canva, Illustrator, Figma) exportan el texto
como trazos vectoriales ('outlines'). Visualmente se ve perfecto, pero para el
ATS no hay letras, solo dibujos. Se detecta por una gran cantidad de curvas
con muy pocos caracteres reales.
""", "Al exportar, desactiva 'convertir texto en contornos' o usa 'PDF estándar' en lugar de 'PDF para imprimir'.",
      ("reddit", "adobe"))
def check_outlines(doc: Doc, r: Emitter):
    found = False
    for p in doc.pages:
        nchars = sum(1 for c in p.chars if c["text"].strip())
        ncurves = len(p.curves)
        if ncurves > 300 and nchars < 300:
            r.error(f"la página {p.number} tiene {ncurves} curvas vectoriales y solo {nchars} caracteres",
                    spans=[Span(p.number)],
                    notes=["el texto probablemente fue convertido a contornos y el ATS no lo puede leer"])
            found = True
        elif ncurves > 800 and nchars < 1200:
            r.warn(f"la página {p.number} contiene {ncurves} curvas vectoriales",
                   spans=[Span(p.number)],
                   notes=["parte del texto podría estar dibujado como contornos (títulos, nombre o íconos)"])
            found = True
    if not found:
        return "No hay indicios de texto convertido a contornos."


@rule("CV105", "texto-ilegible", "parseo", "Codificación del texto (caracteres basura)", 5,
      """
Cuando una fuente no incluye su tabla ToUnicode, el texto se ve bien en
pantalla pero se extrae como '(cid:123)', '�' o símbolos sin sentido. El ATS
almacena esa basura: tu nombre, correo y habilidades dejan de existir para los
filtros de búsqueda. Pasa con fuentes decorativas y algunos exportadores.
""", "Cambia a una fuente estándar (Calibri, Arial, Georgia, Garamond) y vuelve a exportar; en LaTeX usa \\usepackage{cmap} o \\input{glyphtounicode}.",
      ("pdfspec", "pdftex", "reddit"))
def check_garbled(doc: Doc, r: Emitter):
    text = doc.full_text
    if not text.strip():
        return "Sin texto que evaluar."
    cid = len(re.findall(r"\(cid:\d+\)", text))
    repl = text.count("�")
    visible = [c for c in text if not c.isspace()]
    ctrl = sum(1 for c in visible if unicodedata.category(c) in ("Cc", "Co", "Cn") and not is_pua(c))
    alpha = sum(1 for c in visible if c.isalnum())
    ratio = alpha / max(len(visible), 1)
    issues = []
    if cid:
        issues.append(f"{cid} glifos '(cid:N)' sin mapeo a Unicode")
    if repl:
        issues.append(f"{repl} caracteres de reemplazo '�'")
    if ctrl > 5:
        issues.append(f"{ctrl} caracteres de control")
    if issues:
        sev = r.error if (cid + repl) > 20 or ratio < 0.6 else r.warn
        samples = [Span.of(l) for l in doc.lines if "(cid:" in l.text or "�" in l.text][:3]
        sev("el texto extraído contiene caracteres ilegibles: " + "; ".join(issues), spans=samples)
    elif ratio < 0.6:
        r.warn(f"solo el {ratio:.0%} de los caracteres son letras o números; el texto podría estar mal codificado")
    else:
        return "El texto se extrae con codificación Unicode correcta."


@rule("CV106", "fuentes-de-iconos", "parseo", "Íconos y caracteres de uso privado", 2,
      """
Los íconos de FontAwesome, Material Icons o los símbolos de Wingdings se
codifican en el 'área de uso privado' de Unicode. El ATS los extrae como
cuadrados vacíos o los elimina; si un ícono reemplaza a una palabra (un sobre
en lugar de 'Correo:'), esa etiqueta se pierde.
""", "Reemplaza los íconos por etiquetas de texto ('Correo:', 'Teléfono:', 'LinkedIn:') o déjalos solo como decoración.",
      ("reddit",))
def check_icon_fonts(doc: Doc, r: Emitter):
    pua_lines = []
    total = 0
    for l in doc.lines:
        n = sum(1 for i, c in enumerate(l.text) if is_pua(c) and not (i == 0 and _bullet_glyph(l.text)))
        if n:
            total += n
            pua_lines.append(l)
    if total >= 3:
        r.warn(f"{plural(total, 'ícono o símbolo', 'íconos o símbolos')} de uso privado en el texto",
               spans=[Span.of(l) for l in pua_lines[:3]],
               notes=["se extraen como '□' o desaparecen; no deben reemplazar etiquetas como 'Correo' o 'Teléfono'"])
    elif total:
        r.note(f"{plural(total, 'carácter', 'caracteres')} de uso privado (íconos) en el texto",
               spans=[Span.of(l) for l in pua_lines[:2]])
    else:
        return "No se usan íconos tipográficos en el texto."


@rule("CV107", "ligaduras", "parseo", "Ligaduras tipográficas (ﬁ, ﬂ, ﬀ)", 3,
      """
Algunas fuentes y LaTeX (pdfTeX) unen pares como 'fi', 'fl' o 'ff' en un solo
glifo. Al extraer el texto, 'ﬁnanzas' o 'certiﬁcación' no coinciden con
'finanzas' o 'certificación' en una búsqueda literal (Taleo, Lever): esas
palabras clave se pierden.
""", "En LaTeX agrega \\usepackage{cmap} y \\input{glyphtounicode} + \\pdfgentounicode=1, o desactiva las ligaduras; en Word cambia la fuente.",
      ("pdftex", "reddit"))
def check_ligatures(doc: Doc, r: Emitter):
    lig = re.findall(r"\w*[ﬀ-ﬆ]\w*", doc.full_text)
    if lig:
        examples = ", ".join(sorted(set(lig))[:6])
        r.warn(f"{plural(len(lig), 'palabra contiene', 'palabras contienen')} ligaduras tipográficas: {examples}",
               spans=[Span.of(l) for l in doc.lines if re.search(r"[ﬀ-ﬆ]", l.text)][:3],
               notes=["una búsqueda literal de 'certificación' no encontrará 'certiﬁcación'"])
    else:
        return "No se detectaron ligaduras en el texto extraído."


def _is_white(color) -> bool:
    if color is None:
        return False
    if isinstance(color, (int, float)):
        color = (color,)
    try:
        vals = [float(v) for v in color]
    except (TypeError, ValueError):
        return False
    if len(vals) == 1:
        return vals[0] >= 0.97
    if len(vals) == 3:
        return all(v >= 0.97 for v in vals)
    if len(vals) == 4:
        return all(v <= 0.03 for v in vals)
    return False


def _covered_by_dark(c: dict, page: PageInfo) -> bool:
    cx, cy = (c["x0"] + c["x1"]) / 2, (c["top"] + c["bottom"]) / 2
    for rc in page.rects:
        if rc.get("fill") and not _is_white(rc.get("color")):
            if rc["x0"] <= cx <= rc["x1"] and rc["top"] <= cy <= rc["bottom"]:
                return True
    for im in page.images:
        if (im.get("x0") or 0) <= cx <= (im.get("x1") or 0) and (im.get("top") or 0) <= cy <= (im.get("bottom") or 0):
            return True
    return False


@rule("CV108", "texto-oculto", "parseo", "Texto oculto (blanco, diminuto o fuera de página)", 5,
      """
Pegar la descripción del cargo en letra blanca o de 1 pt es un truco obsoleto.
Los ATS modernos eliminan el color, muestran ese bloque en la vista de texto
plano y varios lo marcan como spam. El reclutador lo ve y descarta el CV por
falta de honestidad. También se revisa texto ubicado fuera del área visible.
""", "Elimina cualquier texto invisible; integra las palabras clave reales en tus logros, de forma visible.",
      ("reddit", "atsscreener"))
def check_hidden_text(doc: Doc, r: Emitter):
    white, tiny, offpage = [], [], []
    for p in doc.pages:
        for c in p.chars:
            if not c["text"].strip():
                continue
            if c["x1"] < 0 or c["x0"] > p.width or c["bottom"] < 0 or c["top"] > p.height:
                offpage.append(c)
            elif 0 < c["size"] < 3.5:
                tiny.append(c)
            elif _is_white(c["color"]) and not _covered_by_dark(c, p):
                white.append(c)
    if len(white) > 15:
        r.error(f"{len(white)} caracteres en color blanco sobre fondo claro (texto invisible)",
                notes=["el ATS y el reclutador verán este texto en la vista de texto plano"])
    if len(tiny) > 15:
        r.error(f"{len(tiny)} caracteres con tamaño menor a 3.5 pt (texto prácticamente invisible)")
    if len(offpage) > 5:
        r.error(f"{len(offpage)} caracteres ubicados fuera del área visible de la página")
    if len(white) <= 15 and len(tiny) <= 15 and len(offpage) <= 5:
        return "No se detectó texto oculto."


@rule("CV109", "fuentes", "parseo", "Fuentes incrustadas y con mapa Unicode", 3,
      """
Las fuentes no incrustadas se sustituyen en el equipo del reclutador (el
diseño se descuadra) y algunos ATS en la nube no tienen la fuente original,
lo que puede romper la extracción. Las fuentes Type3 (mapas de bits, típicas
de LaTeX antiguo) y las fuentes compuestas sin tabla ToUnicode suelen
extraerse como texto ilegible.
""", "Activa 'Incrustar fuentes' al exportar (Word: Opciones > Guardar > Incrustar fuentes; LaTeX: usa fuentes Type1/OTF).",
      ("pdfspec", "pdftex"))
def check_fonts(doc: Doc, r: Emitter):
    fonts = doc.pdf.get("fonts") or []
    if not doc.pdf.get("pypdf"):
        r.skip("requiere la librería pypdf")
        return None
    if not fonts:
        return "No se encontraron fuentes que evaluar."
    not_emb = [f["name"] for f in fonts if not f["embedded"] and not f["standard14"]]
    type3 = [f["name"] for f in fonts if f["subtype"] == "Type3"]
    no_uni = [f["name"] for f in fonts if f["subtype"] in ("Type0", "Type3") and not f["tounicode"]]
    if no_uni:
        r.warn(f"{plural(len(no_uni), 'fuente compuesta sin', 'fuentes compuestas sin')} tabla ToUnicode: "
               f"{', '.join(_font_family(n) for n in no_uni[:4])}",
               notes=["el texto con estas fuentes puede extraerse como caracteres basura"])
    if type3:
        r.warn(f"{plural(len(type3), 'fuente Type3', 'fuentes Type3')} (mapa de bits): "
               f"{', '.join(_font_family(n) for n in type3[:4])}",
               notes=["típicas de LaTeX con fuentes bitmap; varios parsers las extraen mal"])
    if not_emb:
        r.note(f"{plural(len(not_emb), 'fuente no incrustada', 'fuentes no incrustadas')}: "
               f"{', '.join(sorted({_font_family(n) for n in not_emb})[:5])}",
               notes=["en otro equipo se reemplazarán por una fuente similar y el diseño puede cambiar"])
    if not (no_uni or type3 or not_emb):
        return f"{plural(len(fonts), 'fuente incrustada', 'fuentes incrustadas')} con mapeo Unicode."


@rule("CV110", "contenido-activo", "parseo", "Sin JavaScript, formularios ni adjuntos", 3,
      """
Los portales de empleo y los filtros de seguridad corporativos analizan los
archivos subidos. Un PDF con JavaScript o archivos adjuntos puede ser
bloqueado como potencialmente malicioso. Los campos de formulario rellenables
no siempre se 'aplanan' y su contenido puede no extraerse.
""", "Usa 'Imprimir > Guardar como PDF' o 'Aplanar formulario' para generar un PDF estático.",
      ("pdfspec",))
def check_active_content(doc: Doc, r: Emitter):
    if not doc.pdf.get("pypdf"):
        r.skip("requiere la librería pypdf")
        return None
    if doc.pdf.get("javascript"):
        r.error("el PDF contiene JavaScript; puede ser bloqueado por filtros de seguridad")
    if doc.pdf.get("embedded_files"):
        r.warn(f"el PDF contiene {plural(doc.pdf['embedded_files'], 'archivo adjunto', 'archivos adjuntos')}")
    if doc.pdf.get("form_fields"):
        r.warn(f"el PDF tiene {plural(doc.pdf['form_fields'], 'campo', 'campos')} de formulario rellenable",
               notes=["el texto dentro de los campos de formulario puede no extraerse"])
    if not (doc.pdf.get("javascript") or doc.pdf.get("embedded_files") or doc.pdf.get("form_fields")):
        return "PDF estático: sin JavaScript, formularios ni adjuntos."


@rule("CV111", "metadatos", "parseo", "Metadatos del documento (título, autor, generador)", 1,
      """
El título del PDF aparece en la pestaña del navegador y en algunos visores de
ATS. Un título como 'Microsoft Word - Documento1' o 'Untitled design' se ve
descuidado. El campo 'Producer' revela la herramienta usada: impresoras
virtuales y Canva merecen una revisión extra del texto extraído.
""", "Define título ('Nombre Apellido — CV') y autor en Archivo > Propiedades antes de exportar.",
      ("adobe",))
def check_metadata(doc: Doc, r: Emitter):
    title = (doc.meta.get("Title") or "").strip()
    author = (doc.meta.get("Author") or "").strip()
    producer = " ".join(filter(None, [doc.meta.get("Producer"), doc.meta.get("Creator")]))
    generic = re.compile(r"(microsoft word -|untitled|sin t[ií]tulo|documento\s*\d|document\s*\d|"
                         r"^cv$|^resume$|^curr[ií]culum|copia de|copy of|\.docx?$|^\s*$)", re.IGNORECASE)
    issues = 0
    if not title or generic.search(title):
        r.note(f"el título del PDF es {'genérico: ' + repr(title) if title else 'vacío'}",
               help="Usa un título como 'Nombre Apellido — CV' en las propiedades del documento.")
        issues += 1
    if not author:
        r.note("el campo 'Autor' de los metadatos está vacío")
        issues += 1
    if re.search(r"print to pdf|pdfcreator|cutepdf|bullzip|ghostscript|microsoft: print", producer, re.IGNORECASE):
        r.note(f"generado por una impresora virtual ({shorten(producer, 60)})",
               notes=["algunas impresoras virtuales pierden la estructura del texto; prefiere 'Guardar como PDF'"])
        issues += 1
    elif re.search(r"canva", producer, re.IGNORECASE):
        r.note("generado con Canva",
               notes=["verifica en la vista de texto plano que todo el contenido se extraiga y en orden"])
        issues += 1
    if not issues:
        return f"Título: '{shorten(title, 50)}'; autor: '{shorten(author, 40)}'."


@rule("CV112", "pdf-etiquetado", "parseo", "PDF etiquetado (estructura y accesibilidad)", 1,
      """
Un PDF 'etiquetado' (Tagged PDF) incluye un árbol de estructura con el orden
lógico de lectura, títulos y listas. Mejora la accesibilidad (lectores de
pantalla) y ayuda a los parsers modernos a reconstruir el orden correcto.
Word y Google Docs lo generan con la opción de accesibilidad activada.
""", "En Word: Guardar como PDF > Opciones > 'Etiquetas de estructura del documento para accesibilidad'.",
      ("pdfspec", "adobe"))
def check_tagged(doc: Doc, r: Emitter):
    if not doc.pdf.get("pypdf"):
        r.skip("requiere la librería pypdf")
        return None
    if doc.pdf.get("tagged"):
        return "El PDF está etiquetado (incluye estructura lógica)."
    r.note("el PDF no está etiquetado (sin árbol de estructura lógica)")
    return None


@rule("CV113", "tamano-archivo", "parseo", "Tamaño del archivo", 2,
      """
Un CV de texto pesa típicamente menos de 500 KB. Un archivo de varios MB
indica imágenes de alta resolución, fuentes completas o escaneos, y puede
superar el límite de carga de algunos portales o adjuntos de correo.
""", "Comprime las imágenes o elimínalas; exporta con 'Tamaño mínimo' o 'Optimizado para web'.",
      ("chile",))
def check_file_size(doc: Doc, r: Emitter):
    kb = doc.size_bytes / 1024
    if kb > 5 * 1024:
        r.error(f"el archivo pesa {kb / 1024:.1f} MB; varios portales rechazan archivos de este tamaño")
    elif kb > 2 * 1024:
        r.warn(f"el archivo pesa {kb / 1024:.1f} MB; es grande para un CV de texto")
    elif kb > 1024:
        r.note(f"el archivo pesa {kb / 1024:.1f} MB; un CV de texto suele pesar menos de 500 KB")
    else:
        return f"Tamaño adecuado ({kb:.0f} KB)."


@rule("CV114", "nombre-archivo", "parseo", "Nombre del archivo", 1,
      """
El reclutador ve el nombre del archivo al descargarlo. 'CV final (2).pdf' o
'Documento1.pdf' se pierde entre cientos de archivos. El formato recomendado
es 'Nombre_Apellido_Cargo_CV.pdf', sin tildes ni espacios para evitar
problemas de codificación en sistemas antiguos.
""", "Renombra el archivo como Nombre_Apellido_Cargo_CV.pdf.",
      ("chile", "reddit"))
def check_file_name(doc: Doc, r: Emitter):
    stem = Path(doc.filename).stem
    low = norm(stem)
    generic = ["final", "nuevo", "copia", "sin titulo", "untitled", "documento", "document",
               "version", "borrador", "draft", "copy", "new", "actualizado"]
    issues = []
    if any(re.search(rf"\b{g}\b", low) for g in generic) or re.search(r"\(\d+\)|\bv\d+\b", low):
        issues.append("parece un borrador o una versión ('final', 'copia', '(2)', 'v3')")
    tokens = [t for t in re.split(r"[\s_\-.]+", low) if t]
    name_tokens = [t for t in tokens if t.isalpha() and t not in
                   {"cv", "resume", "curriculum", "vitae", "hoja", "de", "vida", "cv2026"}]
    if len(name_tokens) < 2:
        issues.append("no incluye tu nombre y apellido")
    if Path(doc.filename).suffix.lower() != ".pdf":
        issues.append(f"la extensión '{Path(doc.filename).suffix}' no es .pdf")
    if issues:
        r.warn(f"el nombre de archivo '{doc.filename}' " + "; ".join(issues))
    elif re.search(r"[^\w\-.]", stem) or stem != strip_accents(stem):
        r.note(f"el nombre '{doc.filename}' tiene espacios, tildes o símbolos",
               notes=["algunos sistemas antiguos los reemplazan por códigos como '%20'"])
    else:
        return f"'{doc.filename}' es descriptivo y seguro."


@rule("CV115", "espaciado-texto", "parseo", "Letras espaciadas o palabras pegadas", 3,
      """
El espaciado de letras decorativo ('E X P E R I E N C I A') se extrae como
letras sueltas: el ATS no reconoce el título de la sección. El problema
inverso, palabras pegadas ('IngenieroMecánicoSantiago'), ocurre cuando el PDF
posiciona cada palabra sin espacios reales e impide encontrar palabras clave.
En LaTeX pasa con texto justificado: pdfTeX no escribe espacios, solo deja un
hueco, y si una línea queda muy comprimida el hueco es tan chico que el parser
une todas sus palabras ('Coordinéelmantenimientodelaplanta...').
""", "Quita el espaciado de caracteres en los títulos y vuelve a exportar con otra herramienta si las palabras salen pegadas.",
      ("openresume", "reddit", "pdftex"))
def check_spacing(doc: Doc, r: Emitter):
    spaced = [l for l in doc.lines if re.search(r"(?:\b\w ){4,}\w\b", l.text)
              and not re.search(r"\d", l.text)]
    camel_lines, long_lines = [], []
    for l in doc.lines:
        for tok in l.text.split():
            if "@" in tok or "/" in tok or re.search(r"www\.|\.(?:com|cl|org|net|io)\b", tok, re.IGNORECASE):
                continue  # correos y URLs pueden ser largos sin estar pegados
            letters = re.findall(r"[A-Za-zÁÉÍÓÚÑÜáéíóúñü]+", tok)
            # Ninguna palabra real del español o del inglés de un CV llega a 25 letras
            # ('internacionalización' tiene 20); un token así son palabras unidas.
            if any(len(w) >= 25 for w in letters) or (len(tok) >= 30 and len(letters) >= 3):
                long_lines.append(l)
                break
            if any(len(w) >= 18 and len(re.findall(r"[a-záéíóúñ][A-ZÁÉÍÓÚÑ]", w)) >= 2 for w in letters):
                camel_lines.append(l)
                break
    # Un token de 25+ letras basta (una sola línea pegada esconde una docena de palabras);
    # las mayúsculas internas ('SolidWorks', 'JavaScript') exigen al menos dos líneas.
    glued_lines = long_lines + (camel_lines if len(camel_lines) >= 2 else [])
    glued_lines.sort(key=lambda l: (l.page, l.idx))
    if spaced:
        r.warn(f"{plural(len(spaced), 'línea tiene', 'líneas tienen')} letras separadas por espacios",
               spans=[Span.of(l) for l in spaced[:3]],
               notes=["el ATS lee letras sueltas y no reconoce la palabra"])
    if glued_lines:
        notes = ["así llega el texto al ATS: las palabras de esas líneas no se encuentran en una búsqueda"]
        help_ = None
        if _made_with_tex(doc):
            help_ = ("En LaTeX: agrega '\\pdfinterwordspaceon' al preámbulo (pdfTeX escribe espacios reales) "
                     "y evita que los espacios se compriman con "
                     "'\\spaceskip=0.333em plus 0.3em minus 0.03em' después de \\begin{document}.")
        r.warn(f"{plural(len(glued_lines), 'línea tiene', 'líneas tienen')} palabras pegadas sin espacio",
               spans=[Span.of(l, shorten(l.text, 90)) for l in glued_lines[:3]], notes=notes, help=help_)
    if not spaced and not glued_lines:
        return "El espaciado entre letras y palabras se extrae correctamente."


# ============================================================================
# CV2xx — Diseño
# ============================================================================

def _segments(words: list, gap: float) -> List[List[dict]]:
    """Agrupa palabras de una línea en segmentos separados por más de `gap` pt."""
    ws = sorted(words, key=lambda w: w["x0"])
    segs = [[ws[0]]]
    for a, b in zip(ws, ws[1:]):
        if b["x0"] - a["x1"] > gap:
            segs.append([b])
        else:
            segs[-1].append(b)
    return segs


def _is_datey(text: str) -> bool:
    n = norm(text)
    stripped = PRESENT_RE.sub("", n)
    for _, rx in DATE_PATTERNS:
        stripped = rx.sub("", stripped)
    return len(re.findall(r"[a-z]{3,}", stripped)) <= 1


def detect_columns(page: PageInfo) -> Tuple[bool, List[str]]:
    """Detecta un canal vertical (gutter) con prosa a ambos lados."""
    words = page.words
    if len(words) < 40:
        return False, []
    x_min = min(w["x0"] for w in words)
    x_max = max(w["x1"] for w in words)
    width = x_max - x_min
    if width < 200:
        return False, []
    bins = [0] * (int(width) + 2)
    for w in words:
        for x in range(int(w["x0"] - x_min), int(w["x1"] - x_min) + 1):
            if 0 <= x < len(bins):
                bins[x] += 1
    lo, hi = int(width * 0.15), int(width * 0.85)
    best, run_start, best_span = 0, None, None
    for x in range(lo, hi + 1):
        if bins[x] == 0:
            if run_start is None:
                run_start = x
            if x - run_start + 1 > best:
                best, best_span = x - run_start + 1, (run_start, x)
        else:
            run_start = None
    if best < 10 or best_span is None:
        return False, []
    gutter = x_min + (best_span[0] + best_span[1]) / 2
    left = [w for w in words if w["x1"] <= gutter]
    right = [w for w in words if w["x0"] >= gutter]
    if min(len(left), len(right)) < 0.15 * len(words):
        return False, []

    def prose_ratio(ws):
        rows = defaultdict(list)
        for w in ws:
            rows[round(w["top"] / 3)].append(w)
        segs = [" ".join(x["text"] for x in sorted(v, key=lambda q: q["x0"])) for v in rows.values()]
        if len(segs) < 6:
            return 0.0, len(segs)
        prose = sum(1 for s in segs if len(s.split()) >= 4 and not _is_datey(s))
        return prose / len(segs), len(segs)

    lp, ln = prose_ratio(left)
    rp, rn = prose_ratio(right)
    if lp >= 0.25 and rp >= 0.25 and ln >= 6 and rn >= 6:
        rows = defaultdict(list)
        for w in words:
            rows[round(w["top"] / 3)].append(w)
        mixed = []
        for key in sorted(rows):
            ws = rows[key]
            if any(w["x1"] <= gutter for w in ws) and any(w["x0"] >= gutter for w in ws):
                mixed.append(" ".join(w["text"] for w in sorted(ws, key=lambda q: q["x0"])))
        return True, mixed[:3]
    return False, []


@rule("CV201", "columnas", "diseno", "Diseño de una sola columna", 5,
      """
Muchos parsers leen de izquierda a derecha a lo ancho de toda la página. En un
CV de dos columnas, la línea 'Ingeniero de Procesos' de la izquierda se mezcla
con 'Python · SQL' de la derecha. Workday suele leer una columna completa y
luego la otra; iCIMS y Taleo pueden intercalar líneas. Algunas pruebas
recientes muestran que los parsers modernos toleran columnas simples, pero el
riesgo persiste y el diseño de una columna es la opción segura.
""", "Usa una sola columna: mueve la barra lateral (habilidades, idiomas) a secciones propias bajo la experiencia.",
      ("reddit", "jobscan", "atsscreener", "openresume"))
def check_columns(doc: Doc, r: Emitter):
    found = False
    for p in doc.pages:
        multi, mixed = detect_columns(p)
        if multi:
            found = True
            r.warn(f"la página {p.number} usa un diseño de varias columnas",
                   spans=[Span(p.number, None, shorten(m, 100)) for m in mixed],
                   notes=["así lee un parser simple las líneas: ambas columnas mezcladas en una sola línea"])
    if not found:
        return "Diseño de una sola columna (las fechas alineadas a la derecha no cuentan como columna)."


@rule("CV202", "tablas", "diseno", "Tablas y cuadrículas", 3,
      """
Las tablas desordenan la extracción: las celdas se leen fila por fila o se
fusionan de forma impredecible (Workday). Una tabla de habilidades o una
tabla usada para maquetar el CV puede terminar con el cargo en una línea y la
empresa varias líneas después.
""", "Reemplaza las tablas por texto con viñetas o líneas separadas por comas.",
      ("jobscan", "atsscreener"))
def check_tables(doc: Doc, r: Emitter):
    pages = [(p.number, p.table_count) for p in doc.pages if p.table_count]
    if pages:
        r.warn(f"se detectaron tablas con bordes en {', '.join(f'p. {n} ({c})' for n, c in pages)}",
               spans=[Span(n) for n, _ in pages])
    else:
        return "No se detectaron tablas con bordes."


@rule("CV203", "encabezado-pie", "diseno", "Datos de contacto fuera del encabezado/pie", 3,
      """
Muchos parsers (sobre todo con archivos .docx) ignoran los encabezados y pies
de página. Si tu correo o teléfono solo aparecen en esa franja, tu perfil
puede quedar sin datos de contacto en la base de datos del reclutador.
""", "Pon nombre, correo y teléfono en el cuerpo del documento, en las primeras líneas.",
      ("reddit", "atsscreener", "chile"))
def check_header_footer(doc: Doc, r: Emitter):
    if not doc.pages or not doc.pages[0].words:
        return "Sin texto en la primera página."
    p = doc.pages[0]
    top_band, bottom_band = p.height * 0.07, p.height * 0.93
    email_re = re.compile(r"[\w.+\-]+@[\w\-]+\.[\w.\-]+")
    band = " ".join(w["text"] for w in p.words if w["top"] < top_band or w["top"] > bottom_band)
    body = " ".join(w["text"] for w in p.words if top_band <= w["top"] <= bottom_band)
    if email_re.search(band) and not email_re.search(body):
        r.warn("el correo solo aparece en la franja de encabezado o pie de la página 1",
               spans=[Span(1, None, shorten(band, 100))])
    else:
        return "El contacto está en el cuerpo del documento."


@rule("CV204", "extension", "diseno", "Extensión del CV (número de páginas)", 3,
      """
En Chile se espera un CV de 1 página para estudiantes y perfiles junior, y de
2 páginas como máximo para perfiles con experiencia. Tres páginas solo se
justifican con más de 10 años de trayectoria o en contextos académicos. Una
última página con pocas líneas se ve descuidada.
""", "Recorta a 1-2 páginas: prioriza los últimos 10 años y los logros con métricas.",
      ("chile", "reddit"))
def check_page_count(doc: Doc, r: Emitter):
    n = len(doc.pages)
    if n > 3:
        r.error(f"el CV tiene {n} páginas; lo recomendado en Chile es 1-2")
        return None
    if n == 3:
        r.warn("el CV tiene 3 páginas; solo se justifica con 10+ años de experiencia")
        return None
    if n >= 2:
        last = doc.pages[-1]
        if 0 < len(last.lines) <= 6:
            r.note(f"la última página tiene solo {plural(len(last.lines), 'línea', 'líneas')}",
                   help="Ajusta márgenes o recorta contenido para que el CV quepa en una página menos.")
            return None
    return f"{plural(n, 'página', 'páginas')}: dentro del rango recomendado."


@rule("CV205", "tamano-pagina", "diseno", "Tamaño y orientación de página", 2,
      """
Los tamaños esperados son Carta (216 × 279 mm), A4 (210 × 297 mm) u Oficio
chileno (216 × 330 mm), en orientación vertical. Páginas horizontales,
tamaños mixtos o formatos tipo póster se imprimen mal y algunos parsers los
procesan como imágenes.
""", "Configura la página en tamaño Carta o A4, orientación vertical.",
      ("chile",))
def check_page_size(doc: Doc, r: Emitter):
    def kind(p: PageInfo) -> str:
        w, h = sorted((round(p.width), round(p.height)))
        for name, (a, b) in {"Carta": (612, 792), "A4": (595, 842), "Oficio": (612, 936),
                             "Legal": (612, 1008)}.items():
            if abs(w - a) <= 6 and abs(h - b) <= 6:
                return name
        return f"{w}×{h} pt"
    kinds = [kind(p) for p in doc.pages]
    # pdfplumber ya intercambia ancho y alto según /Rotate
    landscape = [p.number for p in doc.pages if p.width > p.height]
    ok = True
    if landscape:
        r.warn(f"página(s) en orientación horizontal: {landscape}")
        ok = False
    odd = sorted({k for k in kinds if k not in ("Carta", "A4", "Oficio", "Legal")})
    if odd:
        r.warn(f"tamaño de página no estándar: {', '.join(odd)}")
        ok = False
    if len(set(kinds)) > 1:
        r.note(f"el documento mezcla tamaños de página: {', '.join(sorted(set(kinds)))}")
        ok = False
    if ok:
        return f"Tamaño {kinds[0]}, orientación vertical."


@rule("CV206", "margenes", "diseno", "Márgenes", 2,
      """
Los márgenes recomendados están entre 1,27 cm (0,5") y 2,54 cm (1"). Con
márgenes menores, el texto se corta al imprimir y algunos parsers descartan
contenido pegado al borde; con márgenes muy amplios se desperdicia espacio.
""", "Ajusta los márgenes a 1,5-2,5 cm por lado.",
      ("reddit",))
def check_margins(doc: Doc, r: Emitter):
    p = doc.pages[0] if doc.pages else None
    chars = [c for c in (p.chars if p else []) if c["text"].strip()
             and 0 <= c["x0"] <= p.width and 0 <= c["top"] <= p.height]
    if not chars:
        return "Sin texto para medir márgenes."
    left = min(c["x0"] for c in chars)
    right = p.width - max(c["x1"] for c in chars)
    top = min(c["top"] for c in chars)
    mm = lambda pt: pt * 25.4 / 72  # noqa: E731
    narrow = {k: v for k, v in {"izquierdo": left, "derecho": right, "superior": top}.items() if v < 18}
    wide = {k: v for k, v in {"izquierdo": left, "derecho": right}.items() if v > 100}
    if narrow:
        r.warn("márgenes muy estrechos: " + ", ".join(f"{k} {mm(v):.0f} mm" for k, v in narrow.items()),
               notes=["menos de ~6 mm puede cortarse al imprimir"])
    elif wide:
        r.note("márgenes muy amplios: " + ", ".join(f"{k} {mm(v):.0f} mm" for k, v in wide.items()))
    else:
        return f"Márgenes: izq. {mm(left):.0f} mm, der. {mm(right):.0f} mm, sup. {mm(top):.0f} mm."


@rule("CV207", "tamano-letra", "diseno", "Tamaño de letra del cuerpo", 3,
      """
El texto principal debe medir entre 10 y 12 pt. Bajo 9,5 pt cuesta leerlo en
pantalla y en papel; sobre 13 pt se ve poco profesional y desperdicia espacio.
Los textos secundarios (fechas, ubicación) pueden ser algo menores, pero no
bajo 8 pt.
""", "Usa 10-12 pt para el cuerpo, 13-16 pt para títulos y 18-24 pt para tu nombre.",
      ("reddit", "adobe"))
def check_font_size(doc: Doc, r: Emitter):
    if not doc.body_size:
        return "Sin texto que medir."
    body = doc.body_size
    all_chars = [c for p in doc.pages for c in p.chars if c["text"].strip() and c["size"] >= 3.5]
    small = sum(1 for c in all_chars if c["size"] < 8)
    ok = True
    if body < 9.5:
        r.warn(f"el texto principal mide {body:g} pt; lo recomendado es 10-12 pt")
        ok = False
    elif body > 13:
        r.note(f"el texto principal mide {body:g} pt; lo habitual es 10-12 pt")
        ok = False
    if all_chars and small / len(all_chars) > 0.08:
        r.warn(f"el {small / len(all_chars):.0%} del texto mide menos de 8 pt")
        ok = False
    if ok:
        return f"Texto principal de {body:g} pt."


@rule("CV208", "variedad-fuentes", "diseno", "Cantidad de tipografías", 1,
      """
Usar más de 2-3 familias tipográficas se percibe desordenado y aumenta la
probabilidad de que alguna no esté incrustada o no tenga mapa Unicode. Lo
estándar: una familia para todo el CV (variando peso y tamaño).
""", "Limita el CV a una o dos familias (por ejemplo, Calibri para todo, o Georgia + Arial).",
      ("adobe",))
def check_font_variety(doc: Doc, r: Emitter):
    fams = Counter()
    for p in doc.pages:
        for c in p.chars:
            if c["text"].strip() and not is_pua(c["text"]):
                fam = _font_family(c["fontname"])
                if not re.search(r"symbol|wingding|dingbat|awesome|icon|material|emoji", fam, re.IGNORECASE):
                    fams[fam] += 1
    total = sum(fams.values())
    main = [f for f, n in fams.items() if n / max(total, 1) > 0.01]
    if len(main) > 3:
        r.warn(f"se usan {len(main)} familias tipográficas: {', '.join(main[:6])}")
    else:
        return f"Tipografías: {', '.join(main) or 'n/d'}."


@rule("CV209", "graficos", "diseno", "Gráficos de nivel, íconos e imágenes", 3,
      """
Las barras o estrellas de nivel ('Excel ★★★★☆', barras de progreso) no
transmiten ningún dato al ATS y ocupan espacio valioso. Para el reclutador
tampoco son comparables (¿qué es '4 estrellas' de Python?). Los íconos como
imagen se pierden en la extracción.
""", "Reemplaza los gráficos por texto: 'Excel (avanzado: tablas dinámicas, Power Query)'.",
      ("reddit", "atsscreener"))
def check_graphics(doc: Doc, r: Emitter):
    found = False
    for p in doc.pages:
        bars = [rc for rc in p.rects if rc.get("fill") and 2 <= rc["height"] <= 10 and 15 <= rc["width"] <= 200]
        groups = Counter(round(rc["x0"]) for rc in bars)
        bar_count = sum(n for n in groups.values() if n >= 3)
        stars = len(re.findall(r"[★☆●○◉◯]{3,}", p.text))
        small_imgs = [im for im in p.images if (im.get("width") or 0) < 24 and (im.get("height") or 0) < 24]
        if bar_count >= 4 or stars >= 2:
            r.warn(f"la página {p.number} tiene barras o puntuaciones gráficas de nivel "
                   f"({bar_count + stars} elementos)", spans=[Span(p.number)])
            found = True
        if len(small_imgs) >= 4:
            r.note(f"la página {p.number} tiene {len(small_imgs)} íconos como imagen", spans=[Span(p.number)])
            found = True
    if not found:
        return "Sin barras de nivel ni íconos como imagen."


@rule("CV210", "densidad", "diseno", "Densidad del texto", 2,
      """
En el escaneo de 6 a 10 segundos el reclutador busca cargo, empresa, fechas y
los primeros logros. Un muro de texto (más de ~750 palabras por página)
dificulta encontrar esa información; un CV con muy poco texto (menos de 200
palabras) no entrega evidencia suficiente para el ranking semántico.
""", "Apunta a 350-650 palabras por página, con viñetas de 1-2 líneas.",
      ("reddit",))
def check_density(doc: Doc, r: Emitter):
    words = doc.word_count
    n = max(len(doc.pages), 1)
    per = words / n
    if words and words < 200:
        r.warn(f"el CV tiene solo {words} palabras; aporta poca evidencia para el ranking")
    elif per > 750:
        r.warn(f"{per:.0f} palabras por página; es un muro de texto difícil de escanear")
    else:
        return f"{words} palabras ({per:.0f} por página)."


@rule("CV211", "consistencia-vinetas", "diseno", "Consistencia de viñetas", 1,
      """
Mezclar símbolos de viñeta ('•', '-', '➢', '✓') se ve descuidado, y algunos
símbolos de fuentes especiales (Wingdings, Symbol) se extraen como caracteres
de uso privado. Una sola viñeta estándar ('•') es lo más seguro.
""", "Usa un único símbolo de viñeta, preferentemente '•'.",
      ("adobe",))
def check_bullet_consistency(doc: Doc, r: Emitter):
    glyphs = Counter(b.glyph for b in doc.bullets)
    if not glyphs:
        return "No se detectaron viñetas."
    drawn = sum(1 for b in doc.bullets if b.drawn)
    pua = sum(n for g, n in glyphs.items() if is_pua(g))
    main = [g for g, n in glyphs.items() if n >= 2]
    if len(main) > 2:
        shown = ", ".join("□" if is_pua(g) else repr(g) for g in main)
        r.note(f"se mezclan {len(main)} símbolos de viñeta: {shown}")
    elif pua:
        r.note(f"{plural(pua, 'viñeta usa', 'viñetas usan')} un símbolo de fuente especial (se extrae como '□')")
    elif drawn:
        return (f"Viñetas consistentes ({len(doc.bullets)} detectadas; {drawn} dibujadas como figura, "
                "que el ATS no lee como texto y no afectan el contenido).")
    else:
        return f"Viñetas consistentes ({len(doc.bullets)} detectadas)."


# ============================================================================
# CV3xx — Contenido
# ============================================================================

EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
PHONE_CL_RE = re.compile(r"(?:\+?\s?56[\s\-.]?)?\(?0?9\)?[\s\-.]?\d{4}[\s\-.]?\d{4}\b")
PHONE_CL_FIXED_RE = re.compile(r"\+?\s?56[\s\-.]?\(?\d{1,2}\)?[\s\-.]?\d{3,4}[\s\-.]?\d{4}\b")
PHONE_INTL_RE = re.compile(r"\+\d{1,3}[\s\-.]?\(?\d{1,4}\)?(?:[\s\-.]?\d{2,4}){2,4}")
PHONE_GENERIC_RE = re.compile(r"(?<!\d)\(?\d{3}\)?[\s\-.]\d{3}[\s\-.]\d{4}(?!\d)")
LINKEDIN_RE = re.compile(r"linkedin\.com/in/[\w\-%]+", re.IGNORECASE)
GITHUB_RE = re.compile(r"(github\.com|gitlab\.com|behance\.net|dribbble\.com)/[\w\-]+", re.IGNORECASE)
URL_RE = re.compile(r"\b(?:https?://|www\.)[\w\-.]+\.[a-z]{2,}(?:/[\w\-./%?=&#]*)?", re.IGNORECASE)
RUT_RE = re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}\s?-\s?[\dkK]\b")


def _find_phone(text: str):
    return (PHONE_CL_RE.search(text) or PHONE_CL_FIXED_RE.search(text) or PHONE_INTL_RE.search(text)
            or PHONE_GENERIC_RE.search(text))


@rule("CV301", "contacto-esencial", "contenido", "Correo y teléfono", 5,
      """
El correo y el teléfono son los dos campos que todo ATS intenta extraer
primero. Sin ellos, aunque tu CV quede primero en el ranking, el reclutador no
puede contactarte. Deben estar en texto plano (no como imagen ni ícono).
""", "Agrega tu correo y tu celular con formato internacional (+56 9 XXXX XXXX) en las primeras líneas.",
      ("chile", "openresume"))
def check_contact_core(doc: Doc, r: Emitter):
    email = EMAIL_RE.search(doc.full_text)
    phone = _find_phone(doc.full_text)
    if not email:
        r.error("no se encontró un correo electrónico en el texto")
    if not phone:
        r.error("no se encontró un número de teléfono en el texto")
    elif not phone.group(0).strip().startswith("+") and PHONE_CL_RE.search(doc.full_text):
        r.note(f"el teléfono '{phone.group(0).strip()}' no usa formato internacional",
               help="Escríbelo como +56 9 XXXX XXXX para que lo reconozcan portales y reclutadores extranjeros.")
    if email and phone:
        return f"Correo ({email.group(0)}) y teléfono detectados."


@rule("CV302", "contacto-complementario", "contenido", "LinkedIn, ubicación y portafolio", 2,
      """
Los reclutadores chilenos revisan LinkedIn casi siempre, y los ATS filtran por
ubicación ('Santiago', 'Región Metropolitana'). Basta con comuna y ciudad; no
pongas tu dirección completa. Para perfiles técnicos, un enlace a GitHub o
portafolio aporta evidencia. El RUT es opcional: inclúyelo solo si la
postulación lo pide (es un dato personal según la Ley 21.719).
""", "Agrega 'Comuna, Ciudad' y la URL corta de tu LinkedIn (linkedin.com/in/tu-nombre).",
      ("chile", "ley21719"))
def check_contact_extra(doc: Doc, r: Emitter):
    missing = []
    if not LINKEDIN_RE.search(doc.full_text):
        missing.append("LinkedIn")
    n = doc.ntext
    if not any(re.search(rf"\b{re.escape(loc)}\b", n) for loc in CHILE_LOCATIONS):
        missing.append("ubicación (comuna/ciudad)")
    urls = URL_RE.findall(doc.full_text)
    insecure = [u for u in urls if u.lower().startswith("http://")]
    if missing:
        r.warn("falta(n) en el texto: " + ", ".join(missing))
    if insecure:
        r.note(f"{plural(len(insecure), 'enlace usa', 'enlaces usan')} http:// en lugar de https://",
               notes=insecure[:3])
    if RUT_RE.search(doc.full_text):
        r.note("el CV incluye tu RUT",
               notes=["es opcional; inclúyelo solo si la oferta lo pide (dato personal, Ley 21.719)"])
    if not missing and not insecure:
        extra = " y portafolio" if GITHUB_RE.search(doc.full_text) else ""
        return f"LinkedIn, ubicación{extra} detectados."


@rule("CV303", "contacto-arriba", "contenido", "Contacto en las primeras líneas", 3,
      """
En el escaneo humano de 6 a 10 segundos, la vista empieza arriba a la
izquierda: nombre, cargo actual y contacto. Los parsers también asumen que
el bloque de perfil (nombre, correo, teléfono) está al inicio del documento.
""", "Ubica nombre, titular, correo, teléfono, ciudad y LinkedIn en las primeras 5-8 líneas.",
      ("openresume", "reddit"))
def check_contact_position(doc: Doc, r: Emitter):
    lines = doc.lines
    if not lines:
        return "Sin texto."
    m = EMAIL_RE.search(doc.full_text)
    if not m:
        return "Sin correo que ubicar (ver CV301)."
    first_page = [l for l in lines if l.page == 1]
    limit = max(10, int(len(first_page) * 0.25))
    for l in first_page[:limit]:
        if EMAIL_RE.search(l.text):
            return f"El correo aparece en la línea {l.idx} de la página 1."
    where = next((l for l in lines if EMAIL_RE.search(l.text)), None)
    r.warn("el correo no aparece en el bloque superior de la página 1",
           spans=[Span.of(where)] if where else [])
    return None


@rule("CV304", "nombre-arriba", "contenido", "Nombre como primera línea", 3,
      """
La primera línea extraída debería ser tu nombre: es lo que el parser asigna al
campo 'Nombre' y lo primero que lee el reclutador. Si el CV empieza con
'Curriculum Vitae', una foto o una barra lateral, el perfil puede quedar con
un nombre incorrecto.
""", "Haz que la primera línea del documento sea tu nombre completo (sin el título 'Curriculum Vitae').",
      ("openresume",))
def check_name_top(doc: Doc, r: Emitter):
    first = next((l for l in doc.lines if l.page == 1 and len(l.text.strip()) > 1), None)
    if first is None:
        return "Sin texto."
    t = re.sub(r"[|,•·].*$", "", first.text).strip()
    words = t.split()
    looks_name = (2 <= len(words) <= 6 and not re.search(r"[\d@/:]", t)
                  and all(w[0].isupper() for w in words if w[0].isalpha() and len(w) > 3)
                  and norm(t) not in HEADING_LOOKUP
                  and not re.search(r"curriculum|resume|hoja de vida|\bcv\b", norm(t)))
    if not looks_name:
        r.warn("la primera línea extraída no parece un nombre", spans=[Span.of(first)])
        return None
    sizes = [l.size for l in doc.lines if l.page == 1]
    if first.size and sizes and first.size < max(sizes) - 0.5:
        r.note("tu nombre no es el texto más grande de la página 1", spans=[Span.of(first)])
        return None
    return f"Primera línea: '{shorten(first.text, 50)}'."


@rule("CV305", "correo-profesional", "contenido", "Correo profesional", 2,
      """
Un correo como 'gatito_xd92@...' resta credibilidad inmediata. Lo ideal es
nombre.apellido@ (Gmail u Outlook sirven perfectamente) o tu dominio propio.
Correos institucionales antiguos (de un empleo anterior) también son mala idea.
""", "Crea un correo con tu nombre y apellido, por ejemplo nombre.apellido@gmail.com.",
      ("reddit", "chile"))
def check_email_pro(doc: Doc, r: Emitter):
    m = EMAIL_RE.search(doc.full_text)
    if not m:
        return "Sin correo (ver CV301)."
    local = m.group(0).split("@")[0]
    issues = []
    if UNPRO_EMAIL.search(local):
        issues.append("contiene términos informales")
    if len(re.findall(r"\d", local)) >= 5:
        issues.append("tiene muchos números")
    if issues:
        r.warn(f"el correo '{m.group(0)}' " + " y ".join(issues))
    else:
        return f"'{m.group(0)}' es un correo apropiado."


@rule("CV306", "secciones-estandar", "contenido", "Secciones estándar", 5,
      """
Los ATS clasifican el texto según los títulos de sección. Con títulos
estándar ('Experiencia Laboral', 'Educación', 'Habilidades') cada bloque llega
al campo correcto; sin ellos, el texto cae en un campo 'misceláneo' que no se
indexa para las búsquedas del reclutador.
""", "Usa títulos simples: Perfil, Experiencia Laboral, Educación, Habilidades, Proyectos, Certificaciones, Idiomas.",
      ("openresume", "reddit", "chile"))
def check_sections(doc: Doc, r: Emitter):
    found = [s for s in doc.sections_found if not s.startswith("creativa:") and s != "desconocida"]
    has_exp = "experiencia" in found or "proyectos" in found
    has_edu = "educacion" in found
    has_skills = "habilidades" in found
    labels = ", ".join(SECTION_LABELS.get(s, s) for s in found) or "ninguna"
    if not has_exp and not has_edu:
        r.error("no se detectaron títulos de 'Experiencia' ni de 'Educación'",
                notes=[f"secciones reconocidas: {labels}"])
    else:
        missing = []
        if not has_exp:
            missing.append("Experiencia (o Proyectos/Prácticas)")
        if not has_edu:
            missing.append("Educación")
        if not has_skills:
            missing.append("Habilidades")
        if missing:
            r.warn("falta(n) sección(es) clave: " + ", ".join(missing),
                   notes=[f"secciones reconocidas: {labels}"])
        else:
            return f"Secciones reconocidas: {labels}."


@rule("CV307", "titulos-creativos", "contenido", "Títulos de sección no estándar", 3,
      """
Títulos como 'Mi trayectoria', 'Dónde he estado' o 'Toolkit' confunden al
clasificador de secciones. El contenido termina sin clasificar y no aparece
cuando el reclutador filtra por experiencia o habilidades.
""", "Renombra el título con su equivalente estándar (ej. 'Mi trayectoria' → 'Experiencia Laboral').",
      ("reddit", "openresume"))
def check_creative_headings(doc: Doc, r: Emitter):
    creative = [l for l in doc.headings if l.heading and l.heading.startswith("creativa:")]
    unknown = [l for l in doc.headings if l.heading == "desconocida"]
    for l in creative:
        canon = l.heading.split(":", 1)[1]
        r.warn(f"título de sección creativo: '{l.text.strip()}'", spans=[Span.of(l)],
               help=f"Usa un título estándar como '{SECTION_LABELS.get(canon, canon)}'.")
    if unknown:
        r.note(f"{plural(len(unknown), 'título no reconocido', 'títulos no reconocidos')} como sección estándar",
               spans=[Span.of(l) for l in unknown[:4]],
               notes=["si es una sección importante, usa un nombre estándar para que el ATS la clasifique"])
    if not creative and not unknown:
        return "Todos los títulos de sección son estándar."


@rule("CV308", "formato-fechas", "contenido", "Formato de fechas consistente", 4,
      """
Mezclar formatos ('Ene 2021', '2022-03', '05/23') hace que la calculadora de
antigüedad del ATS lea mal tus años de experiencia: hay casos documentados de
8 años leídos como 2-3 en los filtros del reclutador. Elige un formato y úsalo
en todo el CV, incluido el término para el cargo actual ('Presente').
""", "Usa un único formato, por ejemplo 'Mar 2023 – Presente', en todos los cargos y estudios.",
      ("reddit", "atsscreener"))
def check_date_format(doc: Doc, r: Emitter):
    fmts: Dict[str, List[Line]] = defaultdict(list)
    present_words: Dict[str, List[Line]] = defaultdict(list)
    birth = re.compile(r"nacimiento|nacid[oa]|birth|edad")
    for l in doc.lines:
        if EMAIL_RE.search(l.text) or _find_phone(l.text) or birth.search(l.ntext):
            continue
        for t in find_dates(l.ntext):
            if t.present:
                present_words[t.raw].append(l)
            elif t.fmt != "aaaa":
                fmts[t.fmt].append(l)
    real = {k: v for k, v in fmts.items() if k != "mes (ambiguo)"}
    if not fmts and not present_words:
        return "No se encontraron fechas con mes (solo años o ninguna)."
    ok = True
    if len(real) > 1:
        detail = "; ".join(f"{k}: «{shorten(v[0].text, 40)}»" for k, v in real.items())
        r.warn(f"se mezclan {len(real)} formatos de fecha", notes=[detail],
               spans=[Span.of(v[0]) for v in real.values()][:4])
        ok = False
    if len(present_words) > 1:
        r.note("se usan distintos términos para el cargo actual: " + ", ".join(sorted(present_words)))
        ok = False
    if ok:
        k = next(iter(real), "mes")
        return f"Formato de fecha consistente ({k})."


@rule("CV309", "fechas-validas", "contenido", "Rangos de fechas válidos", 4,
      """
Un rango cuyo fin es anterior a su inicio, o una fecha futura en un cargo ya
terminado, rompe el cálculo de experiencia del ATS y es una señal de
descuido para el reclutador.
""", "Revisa que cada rango sea 'inicio – fin' y que no haya fechas futuras salvo 'Presente'.",
      ("atsscreener",))
def check_date_validity(doc: Doc, r: Emitter):
    today = date.today()
    bad = False
    for l in doc.lines:
        for rg in find_ranges(l.ntext, l):
            s, e = rg.months(today)
            if e < s:
                r.error("el rango de fechas termina antes de empezar", spans=[Span.of(l)])
                bad = True
            elif not rg.end.present and e > today.year * 12 + today.month - 1 and l.section == "experiencia":
                r.warn("un cargo termina en una fecha futura", spans=[Span.of(l)],
                       help="Si sigue vigente, usa 'Presente'.")
                bad = True
    if not bad:
        return "Todos los rangos de fechas son coherentes."


@rule("CV310", "orden-cronologico", "contenido", "Orden cronológico inverso", 3,
      """
El formato esperado por ATS y reclutadores es cronológico inverso: el cargo
más reciente primero. El parser asume que el primer cargo es el actual para
llenar los campos 'Cargo actual' y 'Empresa actual'.
""", "Ordena la experiencia del cargo más reciente al más antiguo.",
      ("reddit", "openresume"))
def check_chronology(doc: Doc, r: Emitter):
    rngs = doc.experience_ranges()
    if len(rngs) < 2:
        return "No hay suficientes cargos con fechas para evaluar el orden."
    today = date.today()
    seen: List[Tuple[int, int]] = []
    for prev, cur in zip(rngs, rngs[1:]):
        ps, pe = prev.months(today)
        cs, ce = cur.months(today)
        seen.append((ps, pe))
        contained = any(a <= cs and ce <= b for a, b in seen)
        if cs > ps + 1 and not contained:
            r.warn("la experiencia no está en orden cronológico inverso",
                   spans=[Span.of(prev.line), Span.of(cur.line)])
            return None
    return f"{len(rngs)} rangos en orden cronológico inverso."


@rule("CV311", "estadias-y-brechas", "contenido", "Periodos cortos y brechas sin explicar", 2,
      """
Un cargo de 3 meses sin contexto se lee como un despido o una renuncia
rápida. Si fue un contrato, práctica o proyecto, indícalo junto al cargo
('Analista de Datos (Contrato)'). Las brechas de más de 12 meses no son
descalificantes, pero conviene explicarlas brevemente (estudios, proyecto
propio, cuidado familiar).
""", "Agrega '(Contrato)', '(Práctica)' o '(Proyecto)' a los cargos cortos y una línea para brechas largas.",
      ("reddit",))
def check_stints(doc: Doc, r: Emitter):
    rngs = doc.experience_ranges()
    if not rngs:
        return "Sin rangos de experiencia que evaluar."
    today = date.today()
    lines_by_page = {(l.page, l.idx): l for l in doc.lines}
    issues = False
    for rg in rngs:
        s, e = rg.months(today)
        dur = e - s + 1
        if rg.end.present or dur > 5 or dur <= 0:
            continue
        ctx = " ".join(lines_by_page[(rg.line.page, i)].ntext for i in range(rg.line.idx - 1, rg.line.idx + 2)
                       if (rg.line.page, i) in lines_by_page)
        if not STINT_MARKERS.search(ctx):
            r.note(f"cargo de {dur} meses sin indicar si fue contrato, práctica o proyecto",
                   spans=[Span.of(rg.line)])
            issues = True
    spans = sorted(rg.months(today) for rg in rngs)
    merged: List[List[int]] = []
    for s, e in spans:
        if merged and s <= merged[-1][1] + 1:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])
    for (a1, b1), (a2, b2) in zip(merged, merged[1:]):
        gap = a2 - b1 - 1
        if gap > 12:
            r.note(f"brecha de {gap} meses entre cargos ({(b1 // 12)}–{(a2 // 12)})",
                   help="Si corresponde a estudios o un proyecto propio, menciónalo brevemente.")
            issues = True
    if not issues:
        total = sum(b - a + 1 for a, b in merged)
        return f"Sin periodos cortos sin explicar; ~{total / 12:.1f} años de experiencia con fechas."


@rule("CV312", "datos-sensibles", "contenido", "Datos personales innecesarios", 2,
      """
Fecha de nacimiento, edad, estado civil, nacionalidad, religión, número de
hijos, previsión o una foto no aportan al ATS y exponen a sesgos. En Chile es
una práctica aún común, pero las guías actuales recomiendan omitirlos; la Ley
21.719 de datos personales refuerza el principio de minimización. Inclúyelos
solo si la oferta los pide expresamente.
""", "Elimina los datos personales que no sean nombre, contacto, ciudad y LinkedIn (y la foto, salvo que la pidan).",
      ("ley21719", "chile", "reddit"))
def check_sensitive(doc: Doc, r: Emitter):
    found = []
    for rx, label in SENSITIVE_PATTERNS:
        for l in doc.lines:
            if re.search(rx, l.ntext):
                found.append((label, l))
                break
    photo = None
    if doc.pages:
        p = doc.pages[0]
        for im in p.images:
            w, h = im.get("width") or 0, im.get("height") or 0
            if h and 0.6 <= w / h <= 1.6 and 0.01 <= (w * h) / (p.width * p.height) <= 0.15 \
                    and (im.get("top") or 0) < p.height * 0.4:
                photo = im
                break
    if found:
        r.note("el CV incluye datos personales innecesarios: " + ", ".join(sorted({f for f, _ in found})),
               spans=[Span.of(l) for _, l in found[:4]])
    if photo:
        r.note("parece haber una fotografía en la parte superior de la página 1",
               notes=["los ATS la ignoran; inclúyela solo si la oferta la pide"])
    if not found and not photo:
        return "Sin datos personales innecesarios ni fotografía."


@rule("CV313", "texto-plantilla", "contenido", "Texto de plantilla sin reemplazar", 5,
      """
'Lorem ipsum', '[Nombre de la empresa]' o 'correo@ejemplo.com' olvidados en
el CV son un descarte inmediato: demuestran falta de revisión.
""", "Busca y reemplaza todo el texto de ejemplo de la plantilla.",
      ("reddit",))
def check_placeholders(doc: Doc, r: Emitter):
    hits = []
    for l in doc.lines:
        for rx in PLACEHOLDER_PATTERNS:
            if re.search(rx, l.ntext):
                hits.append(l)
                break
    if hits:
        r.error(f"{plural(len(hits), 'línea parece', 'líneas parecen')} texto de plantilla sin reemplazar",
                spans=[Span.of(l) for l in hits[:4]])
    else:
        return "No hay texto de plantilla."


@rule("CV314", "elementos-obsoletos", "contenido", "Elementos obsoletos", 1,
      """
'Referencias disponibles a solicitud' se da por entendido; la sección
'Objetivo' fue reemplazada por un 'Perfil' de 2-3 líneas orientado al cargo;
el título 'Curriculum Vitae' ocupa el lugar de tu nombre. Ocupan espacio
sin aportar.
""", "Elimina estas líneas y usa ese espacio para logros.",
      ("reddit",))
def check_outdated(doc: Doc, r: Emitter):
    found = []
    n = doc.ntext
    if re.search(r"referencias (?:disponibles|a solicitud)|references available", n):
        found.append("'Referencias a solicitud'")
    if "objetivo" in doc.sections_found:
        found.append("sección 'Objetivo'")
    first = next((l for l in doc.lines if l.page == 1), None)
    if first and re.search(r"^(curriculum vitae|curriculum|hoja de vida|resume|cv)$", first.ntext.strip(" .:")):
        found.append("título 'Curriculum Vitae'")
    if found:
        r.note("elementos obsoletos: " + ", ".join(found))
    else:
        return "Sin elementos obsoletos."


@rule("CV315", "largo-perfil", "contenido", "Largo del perfil profesional", 1,
      """
El perfil o resumen debe tener 2-4 líneas (40-80 palabras): cargo objetivo,
años de experiencia, 2-3 fortalezas con evidencia. Un párrafo largo no se lee
en el escaneo inicial.
""", "Reduce el perfil a 2-4 líneas concretas, sin adjetivos genéricos.",
      ("reddit",))
def check_summary(doc: Doc, r: Emitter):
    lines = doc.section_lines("perfil", "objetivo")
    if not lines:
        return "Sin sección de perfil (opcional)."
    words = sum(len(l.text.split()) for l in lines)
    if words > 110:
        r.note(f"el perfil tiene {words} palabras; lo ideal son 40-80", spans=[Span.of(lines[0])])
    else:
        return f"Perfil de {words} palabras."


@rule("CV316", "lista-habilidades", "contenido", "Lista de habilidades", 2,
      """
Listar 50 herramientas sin mostrar cómo las usaste no gana puntos en el
ranking semántico (Workday/HiredScore, iCIMS) y no convence a un revisor
técnico. Una sección con 10-30 habilidades relevantes, respaldadas en la
experiencia, es más efectiva.
""", "Deja 10-30 habilidades relevantes al cargo y menciona las principales dentro de tus logros.",
      ("reddit", "atsscreener"))
def check_skills_list(doc: Doc, r: Emitter):
    lines = doc.section_lines("habilidades")
    if not lines:
        return "Sin sección de habilidades (ver CV306)."
    items = [t for t in re.split(r"[,;|•·/\n]| - ", "\n".join(l.text for l in lines)) if len(t.strip()) > 1]
    if len(items) > 45:
        r.warn(f"la sección de habilidades enumera ~{len(items)} elementos", spans=[Span.of(lines[0])],
               notes=["una lista tan extensa se percibe como relleno de palabras clave"])
    elif len(items) < 4:
        r.note(f"la sección de habilidades tiene solo ~{len(items)} elementos", spans=[Span.of(lines[0])])
    else:
        return f"~{len(items)} habilidades listadas."


# ============================================================================
# CV4xx — Redacción
# ============================================================================

def _has_metric(text: str) -> bool:
    n = norm(text)
    n = EMAIL_RE.sub(" ", n)
    n = URL_RE.sub(" ", n)
    n = PHONE_CL_RE.sub(" ", n)
    for t in sorted(find_dates(n), key=lambda t: -t.start):
        n = n[:t.start] + " " + n[t.end:]
    n = re.sub(r"\b(?:19|20)\d{2}\b", " ", n)
    if re.search(r"\d+(?:[.,]\d+)?\s*%|\$\s?\d|\b(?:uf|usd|clp|us\$|eur)\b|\d", n):
        return True
    return bool(re.search(r"\b(?:el doble|la mitad|un tercio|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
                          r"doubled|tripled|halved)\b", n))


@rule("CV401", "cuantificacion", "redaccion", "Logros cuantificados", 4,
      """
Los modelos de ranking semántico y los reclutadores buscan evidencia medible:
'Reduje la latencia p95 en 42% (380 → 220 ms) implementando caché' pesa mucho
más que 'Encargado de optimizar sistemas'. La fórmula XYZ de Google:
'Logré [X], medido por [Y], haciendo [Z]'.
""", "Agrega números a tus logros: %, montos ($, UF), tiempos, cantidades de personas, clientes o proyectos.",
      ("reddit", "atsscreener", "resumematcher"))
def check_quantification(doc: Doc, r: Emitter):
    stmts = statement_lines(doc)
    if not stmts:
        return "Sin viñetas o logros que evaluar."
    quant = [s for s in stmts if _has_metric(s[0])]
    ratio = len(quant) / len(stmts)
    if not quant:
        r.error(f"ninguna de tus {len(stmts)} viñetas/logros contiene una cifra",
                spans=[Span.of(l, t) for t, l in stmts[:2]])
    elif ratio < 0.25:
        r.warn(f"solo {len(quant)} de {len(stmts)} viñetas ({ratio:.0%}) contienen cifras",
               notes=["apunta a que al menos 1 de cada 3 viñetas tenga una métrica"])
    else:
        return f"{len(quant)} de {len(stmts)} viñetas ({ratio:.0%}) contienen cifras."


def _first_word(text: str) -> str:
    m = re.match(r"\s*[\W\d_]*([A-Za-zÁÉÍÓÚÑáéíóúñü\-]+)", text)
    return norm(m.group(1)) if m else ""


@rule("CV402", "verbos-accion", "redaccion", "Viñetas que empiezan con verbo de acción", 3,
      """
Una viñeta que empieza con un verbo de acción en pasado ('Diseñé', 'Reduje',
'Implementé') comunica responsabilidad y resultado. Las que empiezan con
sustantivos o con 'Responsable de...' describen funciones, no logros.
""", "Empieza cada viñeta con un verbo de acción: Lideré, Diseñé, Implementé, Reduje, Aumenté, Automaticé.",
      ("reddit",))
def check_action_verbs(doc: Doc, r: Emitter):
    stmts = statement_lines(doc)
    if len(stmts) < 3:
        return "Muy pocas viñetas para evaluar."
    stems = ACTION_STEMS_ES + ACTION_STEMS_EN
    strong = [s for s in stmts if _first_word(s[0]).startswith(stems)]
    ratio = len(strong) / len(stmts)
    if ratio < 0.3:
        weak = [s for s in stmts if s not in strong][:3]
        r.warn(f"solo {len(strong)} de {len(stmts)} viñetas ({ratio:.0%}) empiezan con un verbo de acción",
               spans=[Span.of(l, t) for t, l in weak])
    elif ratio < 0.6:
        r.note(f"{len(strong)} de {len(stmts)} viñetas ({ratio:.0%}) empiezan con un verbo de acción")
    else:
        return f"{ratio:.0%} de las viñetas empiezan con un verbo de acción."


@rule("CV403", "frases-debiles", "redaccion", "Frases pasivas o débiles", 3,
      """
'Responsable de', 'Encargado de', 'Apoyo en' o 'Tareas varias' copian la
descripción del cargo en lugar de mostrar resultados. Para el reclutador
indican qué debías hacer, no qué lograste.
""", "Reescribe: 'Responsable de inventario' → 'Reduje quiebres de stock en 30% rediseñando el control de inventario'.",
      ("reddit",))
def check_weak_phrases(doc: Doc, r: Emitter):
    hits = []
    for l in doc.lines:
        for p in WEAK_PHRASES:
            if re.search(rf"\b{re.escape(p)}\b", l.ntext):
                hits.append((p, l))
                break
    if len(hits) >= 3:
        r.warn(f"{plural(len(hits), 'frase débil', 'frases débiles')}: "
               + ", ".join(sorted({p for p, _ in hits})), spans=[Span.of(l) for _, l in hits[:4]])
    elif hits:
        r.note(f"{plural(len(hits), 'frase débil', 'frases débiles')}: "
               + ", ".join(sorted({p for p, _ in hits})), spans=[Span.of(l) for _, l in hits[:3]])
    else:
        return "Sin frases pasivas del tipo 'Responsable de'."


@rule("CV404", "cliches-ia", "redaccion", "Clichés y señales de texto generado por IA", 3,
      """
Con portales inundados de CVs generados por LLM, los reclutadores descartan
rápido el texto con clichés ('spearheaded', 'leveraged', 'sinergia',
'apasionado por', 'orientado a resultados') y viñetas con la misma plantilla
('..., lo que resultó en...'). Datos de Simplify muestran un alza marcada de
estos verbos desde 2023. Usar IA para pulir está bien; el problema es el
texto genérico sin cifras ni hechos propios.
""", "Reemplaza los clichés por hechos concretos: qué hiciste, con qué herramienta y qué resultado medible obtuviste.",
      ("simplify", "reddit"))
def check_ai_cliches(doc: Doc, r: Emitter):
    n = doc.ntext
    found = sorted({c for c in AI_CLICHES if re.search(rf"\b{re.escape(c)}\b", n)})
    templ = len(RESULT_TEMPLATES.findall(n))
    msgs = []
    if found:
        msgs.append(f"{plural(len(found), 'cliché', 'clichés')}: " + ", ".join(found[:8]))
    if templ >= 3:
        msgs.append(f"{templ} viñetas con la plantilla '..., lo que resultó en...'")
    score = len(found) + (2 if templ >= 3 else 0)
    if score >= 4:
        r.warn("; ".join(msgs))
    elif score >= 2:
        r.note("; ".join(msgs))
    else:
        return "Sin clichés frecuentes de textos generados por IA."


@rule("CV405", "largo-vinetas", "redaccion", "Largo de las viñetas", 2,
      """
Las viñetas efectivas tienen 1-2 líneas (12-30 palabras). Más de 35 palabras
es un párrafo que nadie lee en el escaneo inicial; menos de 5 palabras suele
ser una tarea sin contexto ni resultado.
""", "Divide las viñetas largas y complementa las muy cortas con el resultado obtenido.",
      ("reddit",))
def check_bullet_length(doc: Doc, r: Emitter):
    if len(doc.bullets) < 3:
        return "Muy pocas viñetas para evaluar."
    long_ = [b for b in doc.bullets if len(b.text.split()) > 35]
    short = [b for b in doc.bullets if len(b.text.split()) < 5 and b.first.section in ("experiencia", "proyectos")]
    if long_:
        r.warn(f"{plural(len(long_), 'viñeta supera', 'viñetas superan')} las 35 palabras",
               spans=[Span.of(b.first, b.text) for b in long_[:3]])
    if len(short) >= 3:
        r.note(f"{plural(len(short), 'viñeta de experiencia tiene', 'viñetas de experiencia tienen')} menos de 5 palabras",
               spans=[Span.of(b.first, b.text) for b in short[:3]])
    if not long_ and len(short) < 3:
        avg = sum(len(b.text.split()) for b in doc.bullets) / len(doc.bullets)
        return f"Viñetas de {avg:.0f} palabras en promedio."


@rule("CV406", "pronombres", "redaccion", "Pronombres en primera persona", 1,
      """
La convención del CV es omitir el sujeto: 'Diseñé...' en lugar de 'Yo
diseñé...' o 'I designed...'. Los pronombres alargan las viñetas sin aportar.
""", "Elimina 'yo', 'I', 'my', 'me' al inicio de las viñetas.",
      ("reddit",))
def check_pronouns(doc: Doc, r: Emitter):
    hits = [(t, l) for t, l in statement_lines(doc)
            if re.match(r"\s*(yo|i|my|me)\b", norm(t))]
    if len(hits) >= 2:
        r.note(f"{plural(len(hits), 'viñeta empieza', 'viñetas empiezan')} con un pronombre",
               spans=[Span.of(l, t) for t, l in hits[:3]])
    else:
        return "Sin pronombres al inicio de las viñetas."


def _far_apart(doc: Doc, line: Line, word: str) -> bool:
    """True si las dos apariciones seguidas de `word` en la línea están separadas por
    un hueco grande: son dos bloques distintos (institución a la izquierda y ciudad
    alineada a la derecha, como 'Liceo de Rancagua ........ Rancagua, Chile')."""
    page = next((p for p in doc.pages if p.number == line.page), None)
    if page is None:
        return False
    key = norm(word)
    row = sorted((w for w in page.words if abs(w["top"] - line.top) <= 2.5
                  and line.x0 - 1 <= w["x0"] <= line.x1 + 1), key=lambda w: w["x0"])
    for a, b in zip(row, row[1:]):
        if norm(a["text"]).strip(".,;:()") == key == norm(b["text"]).strip(".,;:()"):
            if b["x0"] - a["x1"] > max(line.size, 8) * 2:
                return True
    return False


@rule("CV407", "palabras-repetidas", "redaccion", "Palabras duplicadas ('de de')", 3,
      """
Una palabra repetida por error ('de de', 'the the') es un error tipográfico
que el reclutador detecta enseguida. Los errores tipográficos son, según los
reclutadores, la causa número uno de descarte humano inmediato.
""", "Corrige la repetición.",
      ("reddit",))
def check_repeated_words(doc: Doc, r: Emitter):
    hits = []
    for l in doc.lines:
        m = re.search(r"\b([A-Za-zÁÉÍÓÚÑáéíóúñ]{2,})\s+\1\b", l.text, re.IGNORECASE)
        if m and m.group(1).lower() not in {"no", "si", "ha", "bye"} and not _far_apart(doc, l, m.group(1)):
            hits.append((m.group(0), l))
    if hits:
        r.warn(f"{plural(len(hits), 'palabra duplicada', 'palabras duplicadas')}",
               spans=[Span.of(l, f"…{w}…  ←  {shorten(l.text, 70)}") for w, l in hits[:4]])
    else:
        return "Sin palabras duplicadas consecutivas."


_SPELLERS: Dict[str, object] = {}


def _speller(lang: str):
    if SpellChecker is None:
        return None
    if lang not in _SPELLERS:
        try:
            _SPELLERS[lang] = SpellChecker(language=lang, distance=1)
        except Exception:
            _SPELLERS[lang] = None
    return _SPELLERS[lang]


@rule("CV408", "ortografia", "redaccion", "Posibles errores ortográficos", 3,
      """
Los errores de ortografía y de tildes son el descarte humano número uno según
reclutadores (r/humanresources, r/recruitinghell): señalan falta de atención
al detalle. Este chequeo usa diccionarios de español e inglés y solo marca
palabras en minúscula con una corrección cercana; los nombres propios y
términos técnicos se ignoran. Revisa cada sugerencia: puede haber falsos
positivos.
""", "Corrige las palabras marcadas y pasa el corrector de Word/Google Docs antes de exportar.",
      ("reddit",))
def check_spelling(doc: Doc, r: Emitter):
    if SpellChecker is None:
        r.skip("instala 'pyspellchecker' para habilitar la revisión ortográfica")
        return None
    lang = doc.language if doc.language in ("es", "en") else "es"
    main, other = _speller(lang), _speller("en" if lang == "es" else "es")
    if main is None:
        r.skip("no se pudo cargar el diccionario")
        return None
    job = norm(doc.job_text)
    words = re.findall(r"(?<![\w@./])([a-záéíóúñü]{5,})(?![\w@./])", doc.full_text)
    counts = Counter(words)
    candidates = [w for w in counts if w not in job]
    unknown = main.unknown(candidates)
    if other is not None:
        unknown = other.unknown(unknown)
    def known_variant(w: str) -> bool:
        vs = set()
        for suf, rep_ in (("es", ""), ("s", ""), ("ando", "ar"), ("iendo", "er"), ("iendo", "ir"),
                          ("mente", ""), ("ados", "ado"), ("idas", "ida"), ("ion", "ión"),
                          ("ciones", "ción"), ("ces", "z"), ("ado", "ar"), ("ada", "ar"),
                          ("ido", "er"), ("ido", "ir"), ("ida", "er"), ("ida", "ir"),
                          ("aron", "ar"), ("ieron", "er"), ("ieron", "ir"), ("aba", "ar"),
                          ("aban", "ar"), ("ia", "er"), ("ia", "ir"), ("ian", "er")):
            if w.endswith(suf) and len(w) - len(suf) >= 3 and not w.endswith("ss"):
                vs.add(w[: len(w) - len(suf)] + rep_)
        return bool(vs) and bool(main.known(vs) or (other is not None and other.known(vs)))

    suspects = []
    for w in sorted(unknown)[:80]:
        if known_variant(w):
            continue
        if any(c in w for c in "áéíóú") and lang == "es":
            continue  # conjugaciones con tilde ausentes del diccionario
        corr = main.correction(w)
        if corr and corr != w:
            if strip_accents(corr) == w:
                suspects.append((w, corr, "tilde"))
            elif counts[w] == 1 and (lang == "en" or len(corr) != len(w) or sorted(corr) == sorted(w)):
                # En español solo se marcan letras faltantes, sobrantes o
                # transpuestas: las sustituciones suelen ser conjugaciones
                # ausentes del diccionario ("redujo" -> "rebujo").
                suspects.append((w, corr, "letra"))
    if not suspects:
        return f"Sin errores ortográficos evidentes (diccionario: {lang})."
    found = []
    for w, corr, _ in suspects[:8]:
        l = next((x for x in doc.lines if re.search(rf"\b{re.escape(w)}\b", x.text)), None)
        if l:
            found.append((l, w, corr))
    found.sort(key=lambda t: (t[0].page, t[0].idx))
    lines = [Span.of(l, f"«{w}» → ¿«{corr}»?  ({shorten(l.text, 60)})") for l, w, corr in found]
    msg = f"{plural(len(suspects), 'posible error ortográfico', 'posibles errores ortográficos')}"
    tildes = sum(1 for s in suspects if s[2] == "tilde")
    if tildes:
        msg += f" ({tildes} por tilde faltante)"
    (r.warn if len(suspects) >= 4 else r.note)(msg, spans=lines)
    return None


@rule("CV409", "puntuacion", "redaccion", "Puntuación y espacios", 1,
      """
Espacios antes de comas o puntos, y viñetas que a veces terminan con punto y a
veces no, son detalles que un revisor atento nota. Elige una regla (con o sin
punto final) y aplícala en todas las viñetas.
""", "Unifica el punto final de las viñetas y elimina espacios antes de signos de puntuación.",
      ("adobe",))
def check_punctuation(doc: Doc, r: Emitter):
    issues = False
    sp = [l for l in doc.lines if re.search(r"\w \s*[,;](?!\d)|\w [.](?=\s|$)", l.text)]
    if len(sp) >= 2:
        r.note(f"{plural(len(sp), 'línea tiene', 'líneas tienen')} un espacio antes de una coma o punto",
               spans=[Span.of(l) for l in sp[:3]])
        issues = True
    if len(doc.bullets) >= 5:
        dots = sum(1 for b in doc.bullets if b.text.rstrip().endswith("."))
        frac = dots / len(doc.bullets)
        if 0.2 < frac < 0.8:
            r.note(f"{dots} de {len(doc.bullets)} viñetas terminan con punto; el resto no")
            issues = True
    if not issues:
        return "Puntuación consistente."


@rule("CV410", "verbos-repetidos", "redaccion", "Verbos iniciales repetidos", 1,
      """
Empezar cinco viñetas con 'Desarrollé' empobrece la lectura y hace parecer que
todas las tareas fueron iguales. Varía los verbos según el tipo de logro.
""", "Alterna verbos: Desarrollé, Diseñé, Implementé, Automaticé, Optimicé, Lideré.",
      ("reddit",))
def check_repeated_verbs(doc: Doc, r: Emitter):
    firsts = Counter(_first_word(t) for t, _ in statement_lines(doc))
    rep = [(w, n) for w, n in firsts.most_common() if n >= 4 and len(w) > 3]
    if rep:
        r.note("verbos iniciales repetidos: " + ", ".join(f"'{w}' ×{n}" for w, n in rep[:4]))
    else:
        return "Verbos iniciales variados."


TRUNCATED_FIGURE_RE = re.compile(
    # Preposiciones que en un CV anteceden a un porcentaje ('del 10 %', 'en un 25 %',
    # 'by 15%'). Se excluyen los años ('desde junio del 2023') y los conteos ('equipo de 6').
    r"\b(?:del|en un|en una|de un|un|hasta un|sobre un|cerca de un|by|by over|up to)\s+"
    r"(?!(?:19|20)\d\d\b)\d+(?:[.,]\d+)?$", re.IGNORECASE)


@rule("CV412", "cifras-truncadas", "redaccion", "Viñetas cortadas en una cifra", 3,
      """
Una viñeta que termina en 'bajando los costos del 15' o 'creció un 30',
sin el signo % ni el resto de la frase, quedó cortada. La causa más común es
LaTeX: '%' inicia un comentario, así que '15% respecto al año anterior'
sin escapar borra el signo y todo lo que sigue en esa línea del código fuente.
El reclutador ve una frase incompleta y el ATS pierde la cifra y el contexto.
""", "Revisa la frase completa en el archivo fuente; en LaTeX escribe '\\%' en vez de '%'.",
      ("pdftex", "reddit"))
def check_truncated_figures(doc: Doc, r: Emitter):
    hits = []
    for text, line in statement_lines(doc):
        t = text.rstrip()
        if TRUNCATED_FIGURE_RE.search(norm(t)):
            hits.append((t, line))
    if not hits:
        return "Ninguna viñeta termina en una cifra sin unidad."
    notes = []
    if _made_with_tex(doc):
        notes.append("el PDF se generó con LaTeX: un '%' sin escapar ('15%' en vez de '15\\%') "
                     "comenta el resto de la línea del archivo fuente")
    r.warn(f"{plural(len(hits), 'viñeta termina', 'viñetas terminan')} en una cifra sin unidad: "
           "parece texto cortado",
           spans=[Span.of(l, "…" + t[-60:]) for t, l in hits[:4]], notes=notes)


@rule("CV411", "mezcla-idiomas", "redaccion", "Idioma consistente", 2,
      """
Un CV que mezcla secciones en español e inglés confunde al clasificador de
idioma del ATS y al reclutador. Escribe todo el CV en el idioma de la oferta;
los nombres de tecnologías pueden quedar en inglés.
""", "Unifica el idioma del CV según la oferta.",
      ("reddit",))
def check_language_mix(doc: Doc, r: Emitter):
    toks = re.findall(r"[a-z]+", doc.ntext)
    es = sum(1 for t in toks if t in ES_MARKERS)
    en = sum(1 for t in toks if t in EN_MARKERS)
    total = es + en
    if total < 25:
        return "Texto insuficiente para evaluar el idioma."
    minority = min(es, en) / total
    if minority > 0.25:
        r.note(f"el CV mezcla español ({es / total:.0%}) e inglés ({en / total:.0%})")
    else:
        return f"Idioma predominante: {'español' if es >= en else 'inglés'}."


# ============================================================================
# CV5xx — Palabras clave (requieren la descripción del cargo)
# ============================================================================

def _stem(w: str) -> str:
    """Raíz liviana: quita plural y género (ingenieros/ingeniera -> ingenier)."""
    if len(w) > 5 and w.endswith("es") and not w.endswith(("ees", "ies")):
        w = w[:-2]
    elif len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
        w = w[:-1]
    if len(w) > 5 and w[-1] in "ao" and w.isalpha():
        w = w[:-1]
    return w


def _tokens(text: str) -> List[str]:
    raw = re.findall(r"[a-z0-9][a-z0-9+#.\-]*[a-z0-9+#]|[a-z0-9]", norm(text))
    return [t.strip(".-") for t in raw]


SHORT_TECH = {"c", "r", "ai", "bi", "ml", "ux", "ui", "qa", "go", "ia", "ti", "rr", "hh", "pp", "mm"}


def extract_keywords(job_text: str, top_n: int = 30) -> List[Tuple[str, float]]:
    """Términos relevantes de la oferta: frecuencia + bonus técnico + frases propias."""
    toks = _tokens(job_text)
    uni = Counter(_stem(t) for t in toks if t not in STOPWORDS and not t.isdigit()
                  and (len(t) >= 3 or re.search(r"[+#]|\d", t) or t in SHORT_TECH))
    display: Dict[str, str] = {}
    for t in toks:
        display.setdefault(_stem(t), t)
    acr = {_stem(norm(a)) for a in re.findall(r"\b[A-Z][A-Z0-9+#./]{1,9}\b", job_text)}
    scored: Dict[str, float] = {}
    for t, c in uni.items():
        bonus = 1.5 if (t in acr or re.search(r"[+#.\d]", t)) else 1.0
        scored[t] = c * bonus

    # Frases: bigramas repetidos o nombres propios/técnicos ("Power BI", "Six Sigma")
    phrases: Counter = Counter()
    for a, b in zip(toks, toks[1:]):
        if a in STOPWORDS or b in STOPWORDS or a.isdigit() or b.isdigit():
            continue
        if len(a) < 2 or len(b) < 2:
            continue
        phrases[f"{_stem(a)} {_stem(b)}"] += 1
    proper = set()
    for m in re.finditer(r"\b([A-Z][\w+#.]*|[A-Z]{2,})[ ]+([A-Z][\w+#.]*|[A-Z]{2,})\b", job_text):
        a, b = norm(m.group(1)), norm(m.group(2))
        if a not in STOPWORDS and b not in STOPWORDS:
            proper.add(f"{_stem(a)} {_stem(b)}")
    for bg, c in phrases.items():
        if c >= 2 or bg in proper:
            a, b = bg.split()
            scored[bg] = max(c, 1) * 1.8
            display[bg] = f"{display.get(a, a)} {display.get(b, b)}"
            # la frase reemplaza a sus partes cuando estas no aparecen solas
            for part in (a, b):
                if part in scored and uni.get(part, 0) <= c:
                    del scored[part]
    ranked = sorted(scored.items(), key=lambda kv: (-kv[1], kv[0]))[:top_n]
    return [(display.get(k, k), v) for k, v in ranked]


def _stem_seq(text: str) -> str:
    return " " + " ".join(_stem(t) for t in _tokens(text)) + " "


def _present(term: str, seq: str) -> bool:
    """¿Aparece el término (o frase) en la secuencia de raíces del texto?"""
    target = " " + " ".join(_stem(t) for t in _tokens(term)) + " "
    return target.strip() != "" and target in seq


def keyword_analysis(doc: Doc) -> Optional[dict]:
    if not doc.job_text.strip():
        return None
    kws = extract_keywords(doc.job_text)
    seq = _stem_seq(doc.full_text)
    matched = [k for k, _ in kws if _present(k, seq)]
    missing = [k for k, _ in kws if k not in matched]
    total_w = sum(w for _, w in kws) or 1
    weighted = sum(w for k, w in kws if k in matched) / total_w
    return {"terms": [k for k, _ in kws], "matched": matched, "missing": missing,
            "ratio": len(matched) / max(len(kws), 1), "weighted_ratio": weighted}


@rule("CV501", "coincidencia-keywords", "keywords", "Coincidencia de palabras clave con la oferta", 5,
      """
Taleo y otros ATS hacen coincidencia literal: si la oferta dice 'gestión de
proyectos' y tu CV dice 'administración de iniciativas', no hay coincidencia.
Los ATS semánticos (Workday, iCIMS) son más flexibles, pero igual premian el
vocabulario exacto. El rango recomendado es incluir de forma natural 25-35
términos de la oferta, con la sigla y su forma completa al menos una vez
(ej. 'Control Estadístico de Procesos (SPC)').
""", "Incorpora los términos faltantes que sí correspondan a tu experiencia, con el mismo vocabulario de la oferta.",
      ("atsscreener", "resumematcher", "reddit"), needs_job=True)
def check_keyword_match(doc: Doc, r: Emitter):
    ka = keyword_analysis(doc)
    if not ka or not ka["terms"]:
        r.skip("la descripción del cargo es demasiado corta para extraer palabras clave")
        return None
    pct = ka["weighted_ratio"]
    msg = (f"coincidencia ponderada de {pct:.0%} ({len(ka['matched'])} de {len(ka['terms'])} términos clave)")
    notes = [f"faltan: {', '.join(ka['missing'][:15])}"] if ka["missing"] else []
    if pct < 0.3:
        r.error(msg, notes=notes)
    elif pct < 0.6:
        r.warn(msg, notes=notes)
    else:
        return msg[0].upper() + msg[1:] + "."


@rule("CV502", "keywords-con-evidencia", "keywords", "Palabras clave respaldadas en la experiencia", 3,
      """
Los modelos de ranking actuales (HiredScore en Workday, el matcher de iCIMS)
evalúan el contexto: una habilidad vale más cuando aparece en una viñeta con
una acción y un resultado que cuando solo figura en la lista de habilidades.
""", "Menciona las habilidades clave dentro de tus logros: 'Automaticé reportes con Python y SQL, ahorrando 6 h semanales'.",
      ("atsscreener", "reddit"), needs_job=True)
def check_keyword_context(doc: Doc, r: Emitter):
    ka = keyword_analysis(doc)
    if not ka or not ka["matched"]:
        return "Sin coincidencias que evaluar."
    exp_text = norm(" ".join(l.text for l in doc.lines
                             if l.section in ("experiencia", "proyectos", "perfil", "logros")))
    exp_seq = _stem_seq(exp_text)
    langs = {"ingles", "english", "frances", "portugues", "aleman", "chino", "italiano", "mandarin"}
    only_list = [k for k in ka["matched"] if not _present(k, exp_seq) and norm(k) not in langs]
    if len(only_list) >= 3 and len(only_list) / len(ka["matched"]) > 0.4:
        r.warn(f"{len(only_list)} palabras clave aparecen solo en listas, sin evidencia en tu experiencia",
               notes=[", ".join(only_list[:12])])
    elif only_list:
        r.note(f"sin evidencia en la experiencia: {', '.join(only_list[:8])}")
    else:
        return "Las palabras clave coincidentes aparecen en tu experiencia."


@rule("CV503", "keyword-stuffing", "keywords", "Relleno de palabras clave", 4,
      """
Repetir un término decenas de veces o pegar trozos de la oferta en el CV es
'keyword stuffing'. Los ATS modernos lo detectan (y algunos lo marcan como
spam) y el reclutador lo nota en segundos.
""", "Menciona cada término de forma natural 1-3 veces y elimina fragmentos copiados de la oferta.",
      ("reddit", "atsscreener"), needs_job=True)
def check_stuffing(doc: Doc, r: Emitter):
    toks = [t for t in _tokens(doc.full_text) if t not in STOPWORDS and len(t) >= 3]
    issues = False
    if toks:
        c = Counter(_stem(t) for t in toks)
        heavy = [(w, n) for w, n in c.most_common(5) if n >= 8 and n / len(toks) > 0.03]
        if heavy:
            r.warn("términos repetidos en exceso: " + ", ".join(f"'{w}' ×{n}" for w, n in heavy))
            issues = True
    jt = _tokens(doc.job_text)
    cvt = " ".join(_tokens(doc.full_text))
    window = 12
    copied = 0
    for i in range(0, max(len(jt) - window, 0), 4):
        chunk = " ".join(jt[i:i + window])
        if len(chunk) > 40 and chunk in cvt:
            copied += 1
    if copied:
        r.error(f"{plural(copied, 'fragmento', 'fragmentos')} de 12+ palabras copiados textualmente de la oferta")
        issues = True
    if not issues:
        return "Sin relleno de palabras clave."


@rule("CV504", "titulo-cargo", "keywords", "Título del cargo en el CV", 2,
      """
Los reclutadores buscan por título de cargo ('Ingeniero de Procesos',
'Analista de Datos'). Si tu titular o tu último cargo usan el mismo nombre que
la oferta (cuando es veraz), apareces en más búsquedas.
""", "Si corresponde, usa el título exacto de la oferta en tu titular o perfil.",
      ("reddit", "atsscreener"), needs_job=True)
def check_job_title(doc: Doc, r: Emitter):
    first = next((l.strip() for l in doc.job_text.splitlines() if l.strip()), "")
    first = re.sub(r"^(cargo|puesto|position|job title|titulo)\s*:\s*", "", first, flags=re.IGNORECASE)
    if not first or len(first.split()) > 8:
        return "No se identificó un título de cargo en la primera línea de la oferta."
    title = norm(re.split(r"[-–|,(]", first)[0]).strip()
    if len(title) < 4:
        return "Título de cargo demasiado corto para evaluar."
    stem_seq = " ".join(_stem(t) for t in _tokens(title))
    cv_seq = " ".join(_stem(t) for t in _tokens(doc.full_text))
    if title in doc.ntext or (stem_seq and stem_seq in cv_seq):
        return f"El título '{shorten(first, 50)}' aparece en tu CV."
    r.note(f"el título del cargo '{shorten(first, 60)}' no aparece en tu CV")
    return None


@rule("CV505", "requisitos-excluyentes", "keywords", "Requisitos excluyentes de la oferta", 3,
      """
El rechazo automático real suele venir de preguntas excluyentes (años de
experiencia, licencias, idioma, ubicación), no del texto del CV. Aun así,
conviene que tu CV refleje esos requisitos de forma explícita para pasar los
filtros del reclutador.
""", "Si cumples el requisito, hazlo explícito en el CV (ej. 'Inglés avanzado (C1)', 'Licencia clase B').",
      ("reddit", "atsscreener"), needs_job=True)
def check_knockouts(doc: Doc, r: Emitter):
    jt = norm(doc.job_text)
    cv = doc.ntext
    issues = []
    m = re.search(r"(\d{1,2})\+?\s*(?:a|o)?\s*(?:anos|years)\s+(?:de\s+)?(?:experiencia|experience)", jt)
    if m:
        req = int(m.group(1))
        rngs = doc.experience_ranges()
        if rngs:
            today = date.today()
            spans = sorted(rg.months(today) for rg in rngs)
            merged: List[List[int]] = []
            for s, e in spans:
                if merged and s <= merged[-1][1] + 1:
                    merged[-1][1] = max(merged[-1][1], e)
                else:
                    merged.append([s, e])
            years = sum(b - a + 1 for a, b in merged) / 12
            if years + 0.25 < req:
                issues.append(f"la oferta pide {req} años de experiencia; tus fechas suman ~{years:.1f}")
    if re.search(r"licencia de conducir|licencia clase|driver'?s license", jt) and not re.search(r"licencia|license", cv):
        issues.append("la oferta pide licencia de conducir y tu CV no la menciona")
    if re.search(r"\bingles\b|\benglish\b", jt) and not re.search(r"\bingles\b|\benglish\b", cv):
        issues.append("la oferta menciona inglés y tu CV no indica tu nivel")
    if re.search(r"\btitulo de\b|\btitulad[oa]\b|\begresad[oa]\b|\bdegree\b", jt) and \
            "educacion" not in doc.sections_found:
        issues.append("la oferta exige un título y no se detectó la sección Educación")
    if issues:
        r.warn("posibles requisitos no reflejados en el CV", notes=issues)
    else:
        return "No se detectaron requisitos excluyentes sin reflejar."


@rule("CV506", "idioma-oferta", "keywords", "Idioma del CV y de la oferta", 3,
      """
Si la oferta está en inglés y tu CV en español (o al revés), la coincidencia
de palabras clave cae drásticamente y el reclutador puede asumir que no
dominas el idioma de trabajo.
""", "Postula con un CV en el mismo idioma de la oferta.",
      ("reddit",), needs_job=True)
def check_job_language(doc: Doc, r: Emitter):
    jl, cl = detect_language(doc.job_text), doc.language
    if "desconocido" in (jl, cl):
        return "No se pudo determinar el idioma."
    if jl != cl:
        names = {"es": "español", "en": "inglés"}
        r.warn(f"la oferta está en {names[jl]} y tu CV en {names[cl]}")
    else:
        return "El CV y la oferta están en el mismo idioma."


# ---------------------------------------------------------------------------
# Motor
# ---------------------------------------------------------------------------

@dataclass
class Report:
    doc: Doc
    diagnostics: List[Diagnostic] = field(default_factory=list)
    evaluated: Dict[str, str] = field(default_factory=dict)   # código -> peor severidad
    keywords: Optional[dict] = None
    fatal: bool = False

    # ---- métricas ---------------------------------------------------------
    def count(self, sev: str) -> int:
        return sum(1 for d in self.diagnostics if d.severity == sev)

    def _score(self, codes: List[str]) -> Optional[float]:
        tw = sum(RULES[c].weight for c in codes)
        if not tw:
            return None
        got = sum(RULES[c].weight * SEVERITY_FACTOR[self.evaluated[c]] for c in codes)
        return round(100 * got / tw, 1)

    def scored_codes(self) -> List[str]:
        return [c for c, s in self.evaluated.items() if s in SEVERITY_FACTOR]

    def _error_penalty(self, base: float) -> float:
        errs = len([c for c, s in self.evaluated.items() if s == ERROR])
        return min(base * (0.88 ** errs), 84.0) if errs else base

    def score_value(self) -> float:
        """Promedio ponderado de reglas; cada error multiplica por 0,88 y el
        puntaje no puede quedar en la banda 'listo' (>= 85) mientras haya errores."""
        if self.fatal:
            return 0.0
        return self._error_penalty(self._score(self.scored_codes()) or 0.0)

    def category_scores(self) -> Dict[str, Optional[float]]:
        return {cat: self._score([c for c in self.scored_codes() if RULES[c].category == cat])
                for cat in CATEGORIES}

    def platform_scores(self) -> List[dict]:
        cats = self.category_scores()
        out = []
        for name, focus, weights in PLATFORM_PROFILES:
            avail = {k: w for k, w in weights.items() if cats.get(k) is not None}
            tw = sum(avail.values()) or 1
            val = 0.0 if self.fatal else self._error_penalty(sum(cats[k] * w for k, w in avail.items()) / tw)
            out.append({"name": name, "focus": focus, "score": round(val)})
        return out

    def verdict(self) -> Tuple[str, str]:
        s, errs = self.score_value(), self.count(ERROR)
        if self.fatal:
            return "ilegible", "El PDF no se puede leer: ningún ATS podrá procesarlo."
        if errs:
            return "requiere-correcciones", (
                f"Hay {plural(errs, 'error que puede', 'errores que pueden')} dejar tu CV invisible o descartado. "
                f"{'Corrígelo' if errs == 1 else 'Corrígelos'} antes de postular.")
        if s >= 85:
            return "listo", "Tu CV está bien estructurado para ATS y para el escaneo humano. Revisa las notas para pulirlo."
        if s >= 65:
            return "compatible-con-observaciones", "Tu CV es legible, pero las advertencias pueden bajar tu posición en el ranking."
        return "alto-riesgo", "Varias advertencias acumuladas: alto riesgo de quedar bajo en el ranking del reclutador."

    def stats(self) -> dict:
        d = self.doc
        ranges = d.experience_ranges() if d.lines else []
        today = date.today()
        merged: List[List[int]] = []
        for s, e in sorted(rg.months(today) for rg in ranges):
            if merged and s <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], e)
            else:
                merged.append([s, e])
        fams = sorted({_font_family(c["fontname"]) for p in d.pages for c in p.chars if c["text"].strip()})
        return {
            "pages": len(d.pages), "words": d.word_count, "characters": len(d.full_text),
            "language": d.language, "body_font_size": d.body_size,
            "fonts": fams[:8], "sections": [SECTION_LABELS.get(s.split(":")[-1], s) for s in d.sections_found],
            "bullets": len(d.bullets),
            "experience_years": round(sum(b - a + 1 for a, b in merged) / 12, 1) if merged else None,
            "size_kb": round(d.size_bytes / 1024, 1),
            "producer": d.meta.get("Producer") or d.meta.get("Creator"),
        }

    # ---- serialización -----------------------------------------------------
    def sorted_diagnostics(self, include_pass: bool = True) -> List[Diagnostic]:
        ds = [d for d in self.diagnostics if include_pass or d.severity != PASS]
        return sorted(ds, key=lambda d: (SEVERITY_ORDER[d.severity], -RULES[d.code].weight, d.code))

    def summary(self) -> dict:
        verdict_key, verdict_text = self.verdict()
        cats = self.category_scores()
        return {
            "score": round(self.score_value()),
            "verdict": verdict_key, "verdict_text": verdict_text,
            "errors": self.count(ERROR), "warnings": self.count(WARNING),
            "notes": self.count(NOTE), "passed": self.count(PASS), "skipped": self.count(SKIP),
            "rules_evaluated": len(self.scored_codes()),
            "categories": [{"id": k, "label": v, "score": None if cats[k] is None else round(cats[k])}
                           for k, v in CATEGORIES.items()],
            "platforms": self.platform_scores(),
        }

    def raw_output(self, verbose: bool = False) -> str:
        """Salida de texto del motor, idéntica a la de la consola (sin colores)."""
        return render_text(self, Style(False), verbose=verbose)

    def to_dict(self) -> dict:
        diags = [d.to_dict() for d in self.sorted_diagnostics()]
        legacy = []
        worst: Dict[str, Diagnostic] = {}
        for d in self.sorted_diagnostics():
            if d.severity != SKIP and d.code not in worst:
                worst[d.code] = d
        for code, d in worst.items():
            legacy.append({"name": RULES[code].title, "status": LEGACY_STATUS.get(d.severity, "PASS"),
                           "detail": d.message})
        earned = sum(SEVERITY_FACTOR[self.evaluated[c]] for c in self.scored_codes())
        return {
            "tool": {"name": TOOL_NAME, "version": __version__, "author": AUTHOR, "url": AUTHOR_URL},
            "file": {"name": self.doc.filename, "size_bytes": self.doc.size_bytes},
            "summary": self.summary(),
            "diagnostics": diags,
            "keywords": self.keywords,
            "stats": self.stats(),
            "plain_text": self.doc.full_text[:6000],
            "raw_output": self.raw_output(),
            # Compatibilidad con la versión 1.x
            "checks": legacy,
            "score": [round(earned, 1), len(self.scored_codes())],
        }

    def to_sarif(self) -> dict:
        used = sorted({d.code for d in self.diagnostics if d.severity in (ERROR, WARNING, NOTE)})
        level = {ERROR: "error", WARNING: "warning", NOTE: "note"}
        return {
            "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
            "version": "2.1.0",
            "runs": [{
                "tool": {"driver": {
                    "name": TOOL_NAME, "version": __version__, "informationUri": AUTHOR_URL,
                    "rules": [{
                        "id": c, "name": RULES[c].slug,
                        "shortDescription": {"text": RULES[c].title},
                        "fullDescription": {"text": RULES[c].explain},
                        "help": {"text": RULES[c].help},
                        "properties": {"category": CATEGORIES[RULES[c].category]},
                    } for c in used],
                }},
                "results": [{
                    "ruleId": d.code, "level": level[d.severity],
                    "message": {"text": d.message + (f" Ayuda: {d.help or RULES[d.code].help}")},
                    "locations": [{
                        "physicalLocation": {"artifactLocation": {"uri": self.doc.filename}},
                        "logicalLocations": [{"name": f"página {s.page}" + (f", línea {s.line}" if s.line else "")}],
                    } for s in d.spans if s.page] or [{
                        "physicalLocation": {"artifactLocation": {"uri": self.doc.filename}}}],
                } for d in self.sorted_diagnostics(include_pass=False) if d.severity in level],
            }],
        }


def run_checks(resume_path: Path, job_text: str = "", display_name: Optional[str] = None,
               allow: Optional[List[str]] = None) -> Report:
    """Ejecuta todas las reglas sobre el PDF y devuelve un Report."""
    resume_path = Path(resume_path)
    doc = load_document(resume_path, job_text, display_name)
    report = Report(doc=doc)
    allow = {a.upper() for a in (allow or [])}

    fatal_codes = ("CV100", "CV101", "CV102")
    for code in sorted(RULES):
        rl = RULES[code]
        if code in allow:
            continue
        if rl.needs_job and not doc.job_text.strip():
            continue
        if report.fatal and (rl.category != "parseo" or doc.open_error):
            continue
        em = Emitter(code)
        try:
            ok_msg = rl.fn(doc, em)
        except Exception as exc:  # una regla rota no debe tumbar el análisis
            em.diags = [Diagnostic(code, SKIP, f"no se pudo evaluar ({type(exc).__name__}: {exc})")]
            ok_msg = None
        real = [d for d in em.diags if d.severity != SKIP]
        if not em.diags:
            em.diags.append(Diagnostic(code, PASS, ok_msg or rl.title))
        report.diagnostics.extend(em.diags)
        if real:
            report.evaluated[code] = min((d.severity for d in real), key=lambda s: SEVERITY_ORDER[s])
        elif not any(d.severity == SKIP for d in em.diags):
            report.evaluated[code] = PASS
        if code in fatal_codes and any(d.severity == ERROR for d in real):
            report.fatal = True
    if not report.fatal:
        report.keywords = keyword_analysis(doc)
    return report


# ---------------------------------------------------------------------------
# Salida de texto estilo compilador
# ---------------------------------------------------------------------------

class Style:
    def __init__(self, enabled: bool):
        self.on = enabled

    def _c(self, code: str, s: str) -> str:
        return f"\033[{code}m{s}\033[0m" if self.on else s

    def bold(self, s): return self._c("1", s)
    def red(self, s): return self._c("1;31", s)
    def yellow(self, s): return self._c("1;33", s)
    def cyan(self, s): return self._c("1;36", s)
    def green(self, s): return self._c("1;32", s)
    def blue(self, s): return self._c("1;34", s)
    def dim(self, s): return self._c("2", s)


def _sev_label(sev: str, st: Style) -> str:
    return {ERROR: st.red("error"), WARNING: st.yellow("advertencia"), NOTE: st.cyan("nota"),
            PASS: st.green("ok"), SKIP: st.dim("omitido")}[sev]


def render_text(report: Report, st: Style, verbose: bool = False) -> str:
    out: List[str] = []
    fname = report.doc.filename
    for d in report.sorted_diagnostics(include_pass=verbose):
        if d.severity == SKIP and not verbose:
            continue
        head = f"{_sev_label(d.severity, st)}{st.bold('[' + d.code + ']')}: {st.bold(d.message)}"
        out.append(head)
        loc = next((s for s in d.spans if s.page), None)
        where = fname + (f":{loc.page}" if loc else "") + (f":{loc.line}" if loc and loc.line else "")
        out.append(f"  {st.blue('-->')} {where}")
        if d.severity in (ERROR, WARNING, NOTE):
            snippets = [s for s in d.spans if s.snippet]
            width = max([len(str(s.line or s.page or "")) for s in snippets] + [1])
            if snippets:
                out.append(f"{' ' * width} {st.blue('|')}")
                for s in snippets:
                    num = str(s.line or "")
                    pg = st.dim(f"p{s.page} ") if s.page and len(report.doc.pages) > 1 else ""
                    out.append(f"{st.blue(num.rjust(width))} {st.blue('|')} {pg}{s.snippet}")
                out.append(f"{' ' * width} {st.blue('|')}")
            pad = " " * width
            for n in d.notes:
                out.append(f"{pad} {st.blue('=')} {st.bold('nota')}: {n}")
            hlp = d.help or RULES[d.code].help
            out.append(f"{pad} {st.blue('=')} {st.bold('ayuda')}: {hlp}")
        out.append("")

    s = report.summary()
    color = st.green if s["score"] >= 85 and not s["errors"] else st.yellow if s["score"] >= 65 else st.red
    out.append(st.bold("resumen") + f": {plural(s['errors'], 'error', 'errores')}, "
               f"{plural(s['warnings'], 'advertencia', 'advertencias')}, {plural(s['notes'], 'nota', 'notas')}; "
               f"{s['passed']} de {s['rules_evaluated']} reglas aprobadas")
    cats = " · ".join(f"{c['label']} {c['score']}" for c in s["categories"] if c["score"] is not None)
    out.append(st.bold("puntaje") + f": {color(str(s['score']) + '/100')}  ({cats})")
    out.append(st.bold("veredicto") + f": {s['verdict_text']}")
    if report.keywords:
        k = report.keywords
        out.append(st.bold("palabras clave") + f": {len(k['matched'])}/{len(k['terms'])} coinciden; "
                   f"faltan: {', '.join(k['missing'][:10]) or '—'}")
    plats = " · ".join(f"{p['name']} {p['score']}" for p in s["platforms"])
    out.append(st.dim(f"estimación por plataforma (orientativa): {plats}"))
    codes = sorted({d.code for d in report.diagnostics if d.severity in (ERROR, WARNING)})
    if codes:
        out.append(st.dim(f"Para más información sobre una regla, ejecuta: "
                          f"python ats_checker_chile.py --explain {codes[0]}"))
    out.append(st.dim(f"{TOOL_NAME} v{__version__} · {AUTHOR} · {AUTHOR_URL}"))
    return "\n".join(out)


def render_explain(code: str, st: Style) -> str:
    code = code.upper()
    if code not in RULES:
        return f"No existe la regla '{code}'. Usa --list-rules para ver todas."
    r = RULES[code]
    lines = [st.bold(f"{r.code} · {r.slug}") + f"  ({CATEGORIES[r.category]}, peso {r.weight:g})",
             st.bold(r.title), "", r.explain, "", st.bold("Cómo corregirlo: ") + r.help]
    if r.needs_job:
        lines.append(st.dim("Requiere la descripción del cargo (--job)."))
    if r.sources:
        lines += ["", st.bold("Fuentes:")] + [f"  - {SOURCES[s]}" for s in r.sources]
    return "\n".join(lines)


def render_rule_list(st: Style) -> str:
    out = []
    for cat, label in CATEGORIES.items():
        out.append(st.bold(label))
        for code in sorted(RULES):
            r = RULES[code]
            if r.category == cat:
                extra = st.dim(" (requiere oferta)") if r.needs_job else ""
                out.append(f"  {code}  {r.slug:<26} {r.title}{extra}")
        out.append("")
    return "\n".join(out)


def _setup_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if os.name == "nt":
        os.system("")  # habilita secuencias ANSI en consolas de Windows 10+


def main(argv: Optional[List[str]] = None) -> int:
    _setup_console()
    parser = argparse.ArgumentParser(
        prog="ats_checker_chile.py",
        description=f"{TOOL_NAME}: linter de CVs en PDF para ATS (mercado chileno).",
        epilog=f"{AUTHOR} · {AUTHOR_URL}")
    parser.add_argument("pdf", nargs="?", type=Path, help="ruta al CV en PDF")
    parser.add_argument("--resume", type=Path, help="(compatibilidad) ruta al CV en PDF")
    parser.add_argument("--job", type=Path, help="archivo .txt con la descripción del cargo")
    parser.add_argument("--job-text", default="", help="descripción del cargo como texto")
    parser.add_argument("--format", choices=["text", "json", "sarif"], default="text")
    parser.add_argument("--json", type=Path, help="guarda además el reporte JSON en este archivo")
    parser.add_argument("--allow", action="append", default=[], metavar="CODIGO",
                        help="desactiva una regla (repetible), ej. --allow CV312")
    parser.add_argument("--strict", action="store_true",
                        help="trata las advertencias como errores (código de salida 1)")
    parser.add_argument("-v", "--verbose", action="store_true", help="muestra también las reglas aprobadas")
    parser.add_argument("--no-color", action="store_true", help="desactiva los colores")
    parser.add_argument("--explain", metavar="CODIGO", help="explica una regla en detalle")
    parser.add_argument("--list-rules", action="store_true", help="lista todas las reglas")
    parser.add_argument("--version", action="version", version=f"{TOOL_NAME} {__version__}")
    args = parser.parse_args(argv)

    color = (not args.no_color and sys.stdout.isatty() and not os.environ.get("NO_COLOR"))
    st = Style(bool(color))

    if args.explain:
        print(render_explain(args.explain, st))
        return 0 if args.explain.upper() in RULES else 2
    if args.list_rules:
        print(render_rule_list(st))
        return 0

    pdf_path = args.pdf or args.resume
    if pdf_path is None:
        parser.print_usage(sys.stderr)
        print("error: indica la ruta del CV en PDF", file=sys.stderr)
        return 2
    if not pdf_path.exists():
        print(f"error: no se encontró el archivo: {pdf_path}", file=sys.stderr)
        return 2

    job_text = args.job_text
    if args.job:
        if not args.job.exists():
            print(f"error: no se encontró el archivo de oferta: {args.job}", file=sys.stderr)
            return 2
        job_text = args.job.read_text(encoding="utf-8", errors="ignore")

    report = run_checks(pdf_path, job_text, allow=args.allow)

    if args.format == "json":
        print(json.dumps(report.to_dict(), ensure_ascii=False, indent=2))
    elif args.format == "sarif":
        print(json.dumps(report.to_sarif(), ensure_ascii=False, indent=2))
    else:
        print(render_text(report, st, verbose=args.verbose))
    if args.json:
        args.json.write_text(json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        if args.format == "text":
            print(f"Reporte JSON guardado en: {args.json}")

    if report.fatal or report.count(ERROR):
        return 1
    if args.strict and report.count(WARNING):
        return 1
    return 0


# Alias de compatibilidad con la versión 1.x
def load_pdf(path: Path):
    doc = load_document(Path(path))
    return [p.text for p in doc.pages], [p.words for p in doc.pages]


def tokenize_keywords(text: str) -> Counter:
    return Counter(_stem(t) for t in _tokens(text) if t not in STOPWORDS and len(t) >= 3)


if __name__ == "__main__":
    sys.exit(main())
