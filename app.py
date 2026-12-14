#!/usr/bin/env python3
"""
app.py — Valida tu CV (interfaz web)
====================================

Servidor Flask local que expone la interfaz web y la API del linter de CVs
(`ats_checker_chile.py`). El PDF se procesa en tu equipo y el archivo temporal
se elimina al terminar cada análisis.

Uso:
    python app.py                    # http://127.0.0.1:5000
    python app.py --open             # abre el navegador al iniciar
    python app.py --port 8080        # otro puerto (o variable de entorno PORT)

Desarrollado por Matías Ignacio Saavedra Guerra — Industrias MT
https://industriasmt.cl
"""

from __future__ import annotations

import argparse
import os
import socket
import sys
import tempfile
import threading
import webbrowser
from pathlib import Path

try:
    from flask import Flask, jsonify, render_template, request
except ImportError:  # pragma: no cover
    print("Falta la dependencia 'flask'. Instálala con:\n    pip install -r requirements.txt",
          file=sys.stderr)
    sys.exit(2)

from ats_checker_chile import (AUTHOR, AUTHOR_URL, CATEGORIES, RULES, SOURCES, TOOL_NAME,
                               __version__, run_checks)

BASE_DIR = Path(__file__).resolve().parent
MAX_MB = 16

app = Flask(__name__, template_folder=str(BASE_DIR / "templates"),
            static_folder=str(BASE_DIR / "static"))
app.config["MAX_CONTENT_LENGTH"] = MAX_MB * 1024 * 1024
app.json.ensure_ascii = False


@app.context_processor
def inject_meta():
    return {"tool_name": TOOL_NAME, "version": __version__, "author": AUTHOR,
            "author_url": AUTHOR_URL, "rule_count": len(RULES), "max_mb": MAX_MB}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "version": __version__})


@app.route("/api/rules")
def rules():
    """Catálogo de reglas (para la sección 'Reglas' y las explicaciones)."""
    return jsonify({
        "categories": [{"id": k, "label": v} for k, v in CATEGORIES.items()],
        "rules": [{
            "code": r.code, "slug": r.slug, "category": r.category, "title": r.title,
            "weight": r.weight, "explain": r.explain, "help": r.help,
            "needs_job": r.needs_job, "sources": [SOURCES[s] for s in r.sources],
        } for r in sorted(RULES.values(), key=lambda r: r.code)],
    })


@app.route("/api/analyze", methods=["POST"])
def analyze():
    """
    Analiza un CV en PDF.
      - resume (archivo, obligatorio): CV en PDF.
      - job_text (texto, opcional): descripción del cargo.
    Devuelve el reporte en JSON (ver Report.to_dict).
    """
    file = request.files.get("resume")
    if file is None:
        return jsonify({"error": "No se recibió ningún archivo de CV."}), 400
    filename = os.path.basename(file.filename or "").strip()
    if not filename:
        return jsonify({"error": "El archivo no tiene nombre."}), 400
    if not filename.lower().endswith(".pdf"):
        return jsonify({"error": "El archivo debe estar en formato PDF."}), 400

    job_text = request.form.get("job_text", "")[:20000]
    fd, tmp_name = tempfile.mkstemp(prefix="validatucv_", suffix=".pdf")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        file.save(str(tmp_path))
        with open(tmp_path, "rb") as fh:
            if b"%PDF-" not in fh.read(1024):
                return jsonify({"error": "El archivo no es un PDF válido (falta la firma %PDF)."}), 400
        report = run_checks(tmp_path, job_text, display_name=filename)
        result = report.to_dict()
        result["filename"] = filename
        return jsonify(result)
    except Exception as exc:  # pragma: no cover - se informa al usuario
        app.logger.error("Error al analizar el CV: %s", exc, exc_info=True)
        return jsonify({"error": f"Error interno al procesar el CV: {exc}"}), 500
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError as exc:  # pragma: no cover
            app.logger.warning("No se pudo borrar el archivo temporal %s: %s", tmp_path, exc)


@app.errorhandler(413)
def too_large(_err):
    return jsonify({"error": f"El archivo supera el máximo de {MAX_MB} MB."}), 413


def _port_free(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=f"{TOOL_NAME} — servidor web local")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "5000")))
    parser.add_argument("--open", action="store_true", help="abre el navegador al iniciar")
    parser.add_argument("--debug", action="store_true", help="modo desarrollo (recarga automática)")
    args = parser.parse_args(argv)

    port = args.port
    if not _port_free(args.host, port):
        for candidate in range(port + 1, port + 20):
            if _port_free(args.host, candidate):
                print(f"El puerto {port} está ocupado; se usará el {candidate}.")
                port = candidate
                break
        else:
            print(f"No hay puertos libres entre {port} y {port + 19}.", file=sys.stderr)
            return 1

    shown_host = "127.0.0.1" if args.host in ("0.0.0.0", "::") else args.host
    url = f"http://{shown_host}:{port}"
    print(f"\n  {TOOL_NAME} v{__version__} — {AUTHOR} · {AUTHOR_URL}")
    print(f"  Servidor local en: {url}")
    print("  Presiona Ctrl+C para detenerlo.\n")

    is_reloader_child = os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    if args.open and not is_reloader_child:
        threading.Timer(1.2, lambda: webbrowser.open(url)).start()

    app.run(host=args.host, port=port, debug=args.debug, use_reloader=args.debug)
    return 0


if __name__ == "__main__":
    sys.exit(main())
