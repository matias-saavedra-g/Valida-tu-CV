#!/usr/bin/env bash
# run.sh — Valida tu CV (Linux / macOS)
# Revisa Python y las dependencias, ofrece instalarlas, inicia app.py y,
# si quieres, abre la aplicación en tu navegador predeterminado.
#
# Uso: ./run.sh [-y|--yes] [--no-browser] [--port N] [--no-venv] [--check]
#   -y, --yes      responde "sí" a todo (modo no interactivo)
#   --no-browser   no abre el navegador
#   --port N       puerto del servidor (por defecto 5000)
#   --no-venv      usa el Python del sistema en vez de .venv
#   --check        solo revisa las dependencias y sale
#
# Desarrollado por Matías Ignacio Saavedra Guerra — Industrias MT
# https://industriasmt.cl

set -u
cd "$(dirname "$0")" || exit 1

YES=0; BROWSER=ask; PORT="${PORT:-5000}"; USE_VENV=1; CHECK_ONLY=0
while [ $# -gt 0 ]; do
    case "$1" in
        -y|--yes) YES=1 ;;
        --no-browser) BROWSER=no ;;
        --port) shift; PORT="${1:-5000}" ;;
        --no-venv) USE_VENV=0 ;;
        --check) CHECK_ONLY=1 ;;
        -h|--help) sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "Opción desconocida: $1 (usa --help)"; exit 2 ;;
    esac
    shift
done

if [ -t 1 ]; then
    B=$'\033[1m'; G=$'\033[32m'; R=$'\033[31m'; Y=$'\033[33m'; C=$'\033[36m'; N=$'\033[0m'
else
    B=""; G=""; R=""; Y=""; C=""; N=""
fi
ok()   { echo "  ${G}✔${N} $*"; }
bad()  { echo "  ${R}✘${N} $*"; }
warn() { echo "  ${Y}!${N} $*"; }

# ask "pregunta" -> 0 si la respuesta es sí (por defecto: sí)
ask() {
    if [ "$YES" -eq 1 ]; then return 0; fi
    if [ ! -t 0 ]; then return 0; fi
    local ans
    read -r -p "  $1 [S/n] " ans
    case "$ans" in [nN]*) return 1 ;; *) return 0 ;; esac
}

echo
echo "${B}Valida tu CV${N} — linter de CVs en PDF"
echo "Industrias MT · Matías Ignacio Saavedra Guerra · ${C}https://industriasmt.cl${N}"
echo

# 1. Python ---------------------------------------------------------------------
echo "${B}1. Python${N}"
SYS_PY=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1 && \
       "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' 2>/dev/null; then
        SYS_PY="$cand"; break
    fi
done
if [ -z "$SYS_PY" ]; then
    bad "No se encontró Python 3.9 o superior."
    echo "    Instálalo desde https://www.python.org/downloads/ o con tu gestor de paquetes"
    echo "    (ej. 'sudo apt install python3 python3-venv' o 'brew install python')."
    exit 1
fi
ok "$("$SYS_PY" --version 2>&1) ($(command -v "$SYS_PY"))"

# 2. Entorno virtual --------------------------------------------------------------
echo
echo "${B}2. Entorno virtual${N}"
PY="$SYS_PY"
if [ "$USE_VENV" -eq 1 ]; then
    if [ -x ".venv/bin/python" ]; then
        PY=".venv/bin/python"
        ok "Usando .venv existente"
    elif [ "$CHECK_ONLY" -eq 1 ]; then
        warn "No existe .venv; se revisa el Python del sistema."
    elif ask "¿Crear un entorno virtual en .venv? (recomendado)"; then
        if "$SYS_PY" -m venv .venv; then
            PY=".venv/bin/python"
            ok "Entorno virtual creado en .venv"
        else
            bad "No se pudo crear .venv (en Debian/Ubuntu instala 'python3-venv')."
            warn "Se usará el Python del sistema."
        fi
    else
        warn "Se usará el Python del sistema."
    fi
else
    warn "Se usará el Python del sistema (--no-venv)."
fi

# 3. Dependencias -----------------------------------------------------------------
echo
echo "${B}3. Dependencias${N}"
check_deps() {
    MISSING_REQ=0; MISSING_OPT=0
    for spec in "flask:flask:requerida" "pdfplumber:pdfplumber:requerida" \
                "pypdf:pypdf:requerida" "spellchecker:pyspellchecker:opcional: ortografía"; do
        mod="${spec%%:*}"; rest="${spec#*:}"; pkg="${rest%%:*}"; kind="${rest#*:}"
        if ver=$("$PY" -c "import importlib.metadata as m; import $mod; print(m.version('$pkg'))" 2>/dev/null); then
            ok "$pkg $ver"
        else
            if [ "$kind" = "requerida" ]; then
                bad "$pkg — no instalada ($kind)"; MISSING_REQ=$((MISSING_REQ + 1))
            else
                warn "$pkg — no instalada ($kind)"; MISSING_OPT=$((MISSING_OPT + 1))
            fi
        fi
    done
}
check_deps

if [ $((MISSING_REQ + MISSING_OPT)) -gt 0 ] && [ "$CHECK_ONLY" -eq 0 ]; then
    echo
    if ask "¿Instalar las dependencias faltantes desde requirements.txt?"; then
        PIP_ARGS=(-m pip install -r requirements.txt)
        if [ "$PY" = "$SYS_PY" ]; then PIP_ARGS+=(--user); fi
        if ! "$PY" "${PIP_ARGS[@]}"; then
            bad "La instalación falló."
            if [ "$PY" = "$SYS_PY" ]; then
                echo "    Tu sistema puede bloquear pip fuera de un entorno virtual (PEP 668)."
                echo "    Vuelve a ejecutar ./run.sh y acepta crear el entorno .venv."
            fi
            exit 1
        fi
        echo
        check_deps
    fi
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
    [ "$MISSING_REQ" -eq 0 ] && exit 0 || exit 1
fi
if [ "$MISSING_REQ" -gt 0 ]; then
    bad "Faltan dependencias requeridas; no se puede iniciar la aplicación."
    echo "    Instálalas con: $PY -m pip install -r requirements.txt"
    exit 1
fi

# 4. Iniciar ----------------------------------------------------------------------
echo
echo "${B}4. Iniciar${N}"
APP_ARGS=(app.py --port "$PORT")
if [ "$BROWSER" = "ask" ]; then
    if ask "¿Abrir la aplicación en tu navegador predeterminado?"; then APP_ARGS+=(--open); fi
fi
echo
exec "$PY" "${APP_ARGS[@]}"
