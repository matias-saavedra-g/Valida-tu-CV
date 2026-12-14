"""
Generadores de CVs sintéticos en PDF para las pruebas (requiere reportlab).

Cada función escribe un PDF en `path` y lo devuelve. Los CVs son ficticios.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas

W, H = LETTER
MARGIN = 54  # 0,75"

GOOD_LINES = [
    ("Camila Rojas Fuentes", "Helvetica-Bold", 20),
    ("Ingeniera de Procesos", "Helvetica", 12),
    ("camila.rojas@gmail.com | +56 9 8765 4321 | Maipú, Santiago | linkedin.com/in/camila-rojas", "Helvetica", 9.5),
    ("", None, 0),
    ("PERFIL PROFESIONAL", "Helvetica-Bold", 12),
    ("Ingeniera de procesos con 5 años de experiencia en manufactura y mejora continua.", "Helvetica", 10.5),
    ("", None, 0),
    ("EXPERIENCIA LABORAL", "Helvetica-Bold", 12),
    ("Ingeniera de Procesos — Alimentos del Sur S.A.   Mar 2022 – Presente", "Helvetica-Bold", 10.5),
    ("• Reduje las mermas de producción en 18% implementando control estadístico de procesos (SPC).", "Helvetica", 10.5),
    ("• Lideré un equipo de 6 técnicos en la puesta en marcha de 2 líneas de envasado.", "Helvetica", 10.5),
    ("• Automaticé reportes de OEE con Python y SQL, ahorrando 6 horas semanales.", "Helvetica", 10.5),
    ("Analista de Mejora Continua — Envases Andinos Ltda.   Ene 2019 – Feb 2022", "Helvetica-Bold", 10.5),
    ("• Diseñé 12 procedimientos estándar que bajaron los reclamos de clientes en 25%.", "Helvetica", 10.5),
    ("• Coordiné 4 proyectos Lean con ahorros por $45 millones anuales.", "Helvetica", 10.5),
    ("• Implementé tableros en Power BI para 3 plantas.", "Helvetica", 10.5),
    ("", None, 0),
    ("EDUCACIÓN", "Helvetica-Bold", 12),
    ("Ingeniería Civil Industrial — Universidad de Chile   Mar 2013 – Dic 2018", "Helvetica", 10.5),
    ("", None, 0),
    ("HABILIDADES", "Helvetica-Bold", 12),
    ("Python, SQL, Power BI, Lean Manufacturing, Six Sigma, SPC, Excel avanzado, SAP PP", "Helvetica", 10.5),
    ("", None, 0),
    ("IDIOMAS", "Helvetica-Bold", 12),
    ("Inglés avanzado (C1)", "Helvetica", 10.5),
]


def _write_lines(c: canvas.Canvas, lines, x=MARGIN, y=H - MARGIN, leading=1.45):
    for text, font, size in lines:
        if not text:
            y -= 8
            continue
        c.setFont(font, size)
        c.drawString(x, y, text)
        y -= size * leading
    return y


def good_cv(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    c.setTitle("Camila Rojas Fuentes — CV")
    c.setAuthor("Camila Rojas Fuentes")
    _write_lines(c, GOOD_LINES)
    c.save()
    return path


def two_column_cv(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    left = [
        ("Pedro Soto", "Helvetica-Bold", 18),
        ("pedro.soto@gmail.com", "Helvetica", 9),
        ("+56 9 1234 9876", "Helvetica", 9),
        ("HABILIDADES", "Helvetica-Bold", 11),
    ] + [(f"Manejo avanzado de herramienta número {i} en proyectos", "Helvetica", 9) for i in range(1, 16)]
    right = [
        ("EXPERIENCIA LABORAL", "Helvetica-Bold", 11),
    ] + [(f"• Desarrollé el módulo {i} del sistema de inventario para la planta", "Helvetica", 9)
         for i in range(1, 22)]
    _write_lines(c, left, x=40)
    _write_lines(c, right, x=320)
    c.save()
    return path


def hidden_text_cv(path: Path) -> Path:
    c = canvas.Canvas(str(path), pagesize=LETTER)
    _write_lines(c, GOOD_LINES)
    c.setFillColorRGB(1, 1, 1)
    c.setFont("Helvetica", 9)
    c.drawString(MARGIN, 60, "python sql excel liderazgo gestion de proyectos lean six sigma kpi " * 2)
    c.save()
    return path


def image_only_cv(path: Path) -> Path:
    from reportlab.lib.utils import ImageReader
    from PIL import Image

    img = Image.new("RGB", (850, 1100), "white")
    c = canvas.Canvas(str(path), pagesize=LETTER)
    c.drawImage(ImageReader(img), 0, 0, width=W, height=H)
    c.save()
    return path


def messy_cv(path: Path) -> Path:
    """CV con fechas mezcladas, plantilla sin reemplazar, frases débiles y clichés."""
    lines = [
        ("CURRICULUM VITAE", "Helvetica-Bold", 16),
        ("Juan Pérez", "Helvetica", 12),
        ("Correo: gamerxd_1999@hotmail.com", "Helvetica", 10),
        ("Fecha de nacimiento: 01/01/1999   Estado civil: soltero", "Helvetica", 10),
        ("MI TRAYECTORIA", "Helvetica-Bold", 12),
        ("Vendedor — Tienda Uno   Ene 2020 – 2021-03", "Helvetica", 10),
        ("• Responsable de atender clientes de de la tienda.", "Helvetica", 10),
        ("• Encargado de la caja y tareas varias.", "Helvetica", 10),
        ("• Apasionado por la sinergia y orientado a resultados, proactivo y altamente motivado.", "Helvetica", 10),
        ("Asistente — Lorem ipsum dolor   05/23 – 08/23", "Helvetica", 10),
        ("• Apoyo en tareas administrativas.", "Helvetica", 10),
        ("Referencias disponibles a solicitud", "Helvetica", 10),
    ]
    c = canvas.Canvas(str(path), pagesize=LETTER)
    _write_lines(c, lines)
    c.save()
    return path


def right_dates_cv(path: Path) -> Path:
    """Una columna con fechas alineadas a la derecha y habilidades una por línea."""
    c = canvas.Canvas(str(path), pagesize=LETTER)
    y = H - MARGIN
    c.setFont("Helvetica-Bold", 20)
    c.drawString(MARGIN, y, "Valentina Muñoz Araya")
    y -= 22
    c.setFont("Helvetica", 10)
    c.drawString(MARGIN, y, "valentina.munoz@gmail.com | +56 9 5555 1212 | Providencia, Santiago")
    y -= 26
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN, y, "EXPERIENCIA LABORAL")
    y -= 18
    for i in range(6):
        c.setFont("Helvetica-Bold", 10.5)
        c.drawString(MARGIN, y, f"Analista de Datos {i + 1} — Empresa Ejemplo {i + 1}")
        c.setFont("Helvetica", 10.5)
        c.drawRightString(W - MARGIN, y, f"Mar {2025 - 2 * i} – Feb {2027 - 2 * i}" if i else "Mar 2025 – Presente")
        y -= 15
        for j in range(2):
            c.drawString(MARGIN + 10, y, f"- Automaticé {j + 3} reportes con Python y SQL para el área comercial, ahorrando {j + 4} horas semanales.")
            y -= 14
        y -= 4
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN, y, "HABILIDADES")
    y -= 16
    c.setFont("Helvetica", 10.5)
    for skill in ("Liderazgo", "Software", "Python", "SQL"):
        c.drawString(MARGIN, y, skill)
        y -= 14
    c.setFont("Helvetica-Bold", 12)
    c.drawString(MARGIN, y, "EDUCACIÓN")
    y -= 16
    c.setFont("Helvetica", 10.5)
    c.drawString(MARGIN, y, "Ingeniería Comercial — Universidad de Santiago")
    c.drawRightString(W - MARGIN, y, "Mar 2014 – Dic 2018")
    c.save()
    return path


JOB_TEXT = """Ingeniero de Procesos
Buscamos Ingeniero de Procesos con 3 años de experiencia en manufactura.
Requisitos: control estadístico de procesos (SPC), Lean Manufacturing, Six Sigma,
Python, SQL, Power BI, SAP PP, mejora continua, OEE, gestión de proyectos.
Inglés avanzado. Deseable: Minitab, AutoCAD.
"""


def latex_like_cv(path: Path) -> Path:
    """CV estilo plantilla Harvard en LaTeX: viñetas dibujadas como cuadrados, ciudad
    alineada a la derecha, una viñeta cortada por un '%' sin escapar y una línea con
    las palabras pegadas (sin espacios, como la extrae un parser de una línea comprimida)."""
    c = canvas.Canvas(str(path), pagesize=LETTER)
    c.setTitle("Tomás Vidal Rojas — CV")
    c.setAuthor("Tomás Vidal Rojas")
    c.setCreator("LaTeX with hyperref")
    c.setProducer("pdfTeX-1.40.25")
    y = H - MARGIN

    def center(text, font="Helvetica-Bold", size=11):
        nonlocal y
        c.setFont(font, size)
        c.drawCentredString(W / 2, y, text)
        y -= size * 1.8

    def left_right(left, right, bold=True):
        nonlocal y
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10.5)
        c.drawString(MARGIN, y, left)
        c.setFont("Helvetica", 10.5)
        c.drawRightString(W - MARGIN, y, right)
        y -= 14

    def item(*lines):
        nonlocal y
        c.rect(MARGIN + 12, y + 2, 3.3, 3.3, stroke=0, fill=1)  # viñeta dibujada (babel-spanish)
        c.setFont("Helvetica", 10.5)
        for text in lines:
            c.drawString(MARGIN + 22, y, text)
            y -= 13

    center("Tomás Vidal Rojas", size=12)
    c.setFont("Helvetica", 10.5)
    c.drawCentredString(W / 2, y, "Santiago, RM • tomas.vidal@gmail.com • +56 9 1111 2222")
    y -= 24
    center("Educación")
    left_right("Liceo Industrial de Rancagua", "Rancagua, Chile")
    left_right("Ingeniería Civil Mecánica", "Marzo 2018 – Diciembre 2023", bold=False)
    center("Experiencia")
    left_right("Metalúrgica Andes", "Santiago, RM")
    left_right("Ingeniero de Mantenimiento", "Enero 2024 – Presente", bold=False)
    item("Reduje las detenciones no programadas de la línea de laminado en un 18% con un plan",
         "de mantenimiento preventivo para 30 equipos críticos.")
    item("Superviso el plan de lubricación de las prensas, bajando el gasto de aceite del 12")
    item("Coordinéelmantenimientopreventivodelasbombasdeaguadeenfriamientodelaplanta")
    item("Implementé un tablero de indicadores de confiabilidad en Python para el área de mante-",
         "nimiento y sus 12 técnicos.")
    center("Habilidades e Intereses")
    c.setFont("Helvetica", 10.5)
    c.drawString(MARGIN, y, "Técnicas: SolidWorks, ANSYS, MATLAB, Python, AutoCAD, SAP PM.")
    c.save()
    return path
