"""Pruebas del linter con CVs sintéticos (pytest tests/)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import ats_checker_chile as cv  # noqa: E402
import samples  # noqa: E402


def codes(report, *sevs):
    return {d.code for d in report.diagnostics if d.severity in sevs}


@pytest.fixture(scope="module")
def pdfs(tmp_path_factory):
    d = tmp_path_factory.mktemp("cvs")
    return {
        "good": samples.good_cv(d / "Camila_Rojas_Ingeniera_Procesos_CV.pdf"),
        "two_col": samples.two_column_cv(d / "cv final (2).pdf"),
        "hidden": samples.hidden_text_cv(d / "Camila_Rojas_CV.pdf"),
        "image": samples.image_only_cv(d / "Escaneo_CV.pdf"),
        "messy": samples.messy_cv(d / "Juan_Perez_CV.pdf"),
        "right_dates": samples.right_dates_cv(d / "Valentina_Munoz_Analista_CV.pdf"),
        "latex": samples.latex_like_cv(d / "Tomas_Vidal_Ingeniero_CV.pdf"),
    }


def test_rules_have_unique_codes_and_docs():
    assert len(cv.RULES) >= 50
    for code, r in cv.RULES.items():
        assert code == r.code and code.startswith("CV")
        assert r.category in cv.CATEGORIES
        assert r.explain and r.help and r.fn is not None
        for s in r.sources:
            assert s in cv.SOURCES


def test_good_cv_has_no_errors(pdfs):
    rep = cv.run_checks(pdfs["good"], samples.JOB_TEXT)
    hard = codes(rep, cv.ERROR) - {"CV105"}  # reportlab no mapea la viñeta a Unicode
    assert not hard, hard
    assert rep.score_value() >= 70
    assert rep.keywords and "python" in rep.keywords["matched"]
    assert "CV201" not in codes(rep, cv.WARNING)


def test_two_column_layout_detected(pdfs):
    rep = cv.run_checks(pdfs["two_col"])
    assert "CV201" in codes(rep, cv.WARNING)
    assert "CV114" in codes(rep, cv.WARNING)  # 'cv final (2).pdf'


def test_right_aligned_dates_are_not_columns(pdfs):
    rep = cv.run_checks(pdfs["right_dates"])
    assert "CV201" not in codes(rep, cv.WARNING, cv.ERROR)
    sections = rep.doc.sections_found
    assert sections == ["experiencia", "habilidades", "educacion"], sections
    assert "CV310" not in codes(rep, cv.WARNING)  # orden cronológico inverso
    assert rep.stats()["experience_years"] and rep.stats()["experience_years"] > 10


def test_hidden_white_text_is_error(pdfs):
    rep = cv.run_checks(pdfs["hidden"])
    assert "CV108" in codes(rep, cv.ERROR)


def test_image_only_pdf_is_fatal(pdfs):
    rep = cv.run_checks(pdfs["image"])
    assert rep.fatal
    assert {"CV102", "CV103"} <= codes(rep, cv.ERROR)
    assert rep.score_value() == 0
    assert not any(cv.RULES[c].category != "parseo" for c in rep.evaluated)


def test_messy_cv_findings(pdfs):
    rep = cv.run_checks(pdfs["messy"])
    found = codes(rep, cv.ERROR, cv.WARNING, cv.NOTE)
    for expected in ("CV307", "CV308", "CV313", "CV403", "CV404", "CV407", "CV305", "CV312", "CV314", "CV304"):
        assert expected in found, expected
    assert rep.score_value() < 70
    assert rep.verdict()[0] == "requiere-correcciones"


def test_allow_suppresses_rule(pdfs):
    rep = cv.run_checks(pdfs["messy"], allow=["CV404"])
    assert "CV404" not in {d.code for d in rep.diagnostics}


def test_json_and_sarif_are_serializable(pdfs):
    rep = cv.run_checks(pdfs["messy"], samples.JOB_TEXT)
    data = json.loads(json.dumps(rep.to_dict(), ensure_ascii=False))
    assert {"summary", "diagnostics", "keywords", "plain_text", "checks", "score"} <= data.keys()
    sarif = rep.to_sarif()
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["results"]


def test_cli_exit_codes(pdfs, capsys):
    assert cv.main([str(pdfs["messy"]), "--no-color"]) == 1
    assert cv.main(["--explain", "CV201"]) == 0
    assert cv.main(["--explain", "XX999"]) == 2
    assert cv.main([str(ROOT / "no-existe.pdf")]) == 2
    capsys.readouterr()


@pytest.mark.parametrize("text,fmt", [
    ("mar 2021 - presente", "mes abreviado"),
    ("marzo de 2021", "mes completo"),
    ("03/2021", "mm/aaaa"),
    ("2021-03", "aaaa-mm"),
    ("05/23", "mm/aa"),
])
def test_date_formats(text, fmt):
    assert cv.find_dates(cv.norm(text))[0].fmt == fmt


def test_keyword_extraction_finds_phrases():
    terms = [t for t, _ in cv.extract_keywords(samples.JOB_TEXT)]
    assert "power bi" in terms and "six sigma" in terms


def test_flask_api(pdfs):
    pytest.importorskip("flask")
    import app as webapp
    client = webapp.app.test_client()
    assert client.get("/api/health").json["status"] == "ok"
    assert len(client.get("/api/rules").json["rules"]) == len(cv.RULES)
    with open(pdfs["good"], "rb") as fh:
        res = client.post("/api/analyze", data={"resume": (fh, "Camila_Rojas_CV.pdf"),
                                                "job_text": samples.JOB_TEXT},
                          content_type="multipart/form-data")
    assert res.status_code == 200
    assert res.json["file"]["name"] == "Camila_Rojas_CV.pdf"
    res = client.post("/api/analyze", data={"resume": (open(__file__, "rb"), "x.txt")},
                      content_type="multipart/form-data")
    assert res.status_code == 400


def test_skill_is_in_sync_with_engine():
    """skills/valida-tu-cv debe llevar la misma versión del motor (python tools/sync_skill.py)."""
    import subprocess
    res = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_skill.py"), "--check"],
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stdout


def test_raw_output_matches_cli(pdfs, capsys):
    rep = cv.run_checks(pdfs["messy"])
    raw = rep.to_dict()["raw_output"]
    assert raw.startswith("error[") and "resumen:" in raw and "\033[" not in raw


@pytest.mark.parametrize("font,bold", [
    ("HVIOBW+SFBX1095", True), ("SFRM1095", False), ("CMBX10", True), ("CMR10", False),
    ("ECBX1200", True), ("CMSSBX10", True), ("LMRoman10-Bold", True), ("LMRoman10-Regular", False),
    ("Helvetica-Bold", True), ("Calibri", False),
])
def test_tex_bold_fonts(font, bold):
    """Las negritas de TeX (CMBX, ECBX, SFBX) no dicen 'Bold' en el nombre."""
    assert cv._is_bold(font) is bold


def test_latex_like_cv(pdfs):
    rep = cv.run_checks(pdfs["latex"])
    found = codes(rep, cv.ERROR, cv.WARNING, cv.NOTE)
    doc = rep.doc
    # CV306: 'Habilidades e Intereses' (plantilla Harvard) cuenta como sección de habilidades
    assert "habilidades" in doc.sections_found and "CV306" not in found
    # CV211: las viñetas dibujadas como figuras se detectan y se unen sus líneas de continuación
    assert len(doc.bullets) == 4 and all(b.drawn for b in doc.bullets)
    assert doc.bullets[0].text.endswith("30 equipos críticos.")
    assert "mantenimiento y sus 12" in doc.bullets[3].text  # 'mante-' + 'nimiento' unidos
    ok211 = [d for d in rep.diagnostics if d.code == "CV211" and d.severity == cv.PASS]
    assert ok211 and "4 detectadas" in ok211[0].message
    # CV115: una sola línea con palabras pegadas basta
    assert "CV115" in codes(rep, cv.WARNING)
    # CV412: viñeta cortada en una cifra (el '%' sin escapar de LaTeX)
    d412 = [d for d in rep.diagnostics if d.code == "CV412"]
    assert d412 and d412[0].severity == cv.WARNING and len(d412[0].spans) == 1
    assert any("LaTeX" in n for n in d412[0].notes)
    # CV407: 'Rancagua ........ Rancagua, Chile' son dos bloques, no una palabra repetida
    assert "CV407" not in found


def test_truncated_figure_regex():
    rx = cv.TRUNCATED_FIGURE_RE
    for t in ("bajando el gasto de aceite del 12", "las ventas crecieron en un 30",
              "con una disponibilidad del 98", "increased retention by 15"):
        assert rx.search(t), t
    for t in ("reduje las fallas en un 20%.", "gestione un equipo de 6", "migracion para 40 empleados",
              "ahorrando 6 horas semanales", "en produccion desde junio del 2023"):
        assert not rx.search(t), t
