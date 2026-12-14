#!/usr/bin/env python3
"""
Sincroniza el skill `skills/valida-tu-cv` con el motor del repositorio.

Copia `ats_checker_chile.py` a `skills/valida-tu-cv/scripts/` y regenera
`skills/valida-tu-cv/references/rules.md` a partir del catálogo de reglas.
Ejecútalo cada vez que cambies el motor:

    python tools/sync_skill.py          # sincroniza
    python tools/sync_skill.py --check  # solo verifica (código de salida 1 si difiere)
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skills" / "valida-tu-cv"
ENGINE = ROOT / "ats_checker_chile.py"
ENGINE_COPY = SKILL / "scripts" / "ats_checker_chile.py"
RULES_MD = SKILL / "references" / "rules.md"

sys.path.insert(0, str(ROOT))


def render_rules() -> str:
    import ats_checker_chile as cv

    out = [
        "# Catálogo de reglas de Valida tu CV",
        "",
        f"Generado desde `ats_checker_chile.py` v{cv.__version__} con `tools/sync_skill.py`; no lo edites a mano.",
        "Severidad por defecto: la regla decide `error`, `advertencia` o `nota` según lo que encuentra.",
        "Peso: importancia relativa en el puntaje (1 a 5).",
        "",
        "## Índice",
        "",
    ]
    for cat, label in cv.CATEGORIES.items():
        codes = [c for c in sorted(cv.RULES) if cv.RULES[c].category == cat]
        out.append(f"- **{label}**: " + ", ".join(f"`{c}`" for c in codes))
    for cat, label in cv.CATEGORIES.items():
        out += ["", f"## {label}"]
        for code in sorted(cv.RULES):
            r = cv.RULES[code]
            if r.category != cat:
                continue
            out += ["", f"### {code} · {r.slug} — {r.title}", ""]
            meta = f"Peso {r.weight:g}"
            if r.needs_job:
                meta += " · requiere la descripción del cargo (`--job`)"
            out += [f"*{meta}*", "", " ".join(r.explain.split()), "", f"**Cómo corregirlo:** {r.help}"]
            if r.sources:
                out += ["", "Fuentes: " + "; ".join(cv.SOURCES[s] for s in r.sources) + "."]
    return "\n".join(out) + "\n"


def main() -> int:
    check = "--check" in sys.argv[1:]
    rules = render_rules()
    engine_ok = ENGINE_COPY.exists() and ENGINE_COPY.read_bytes() == ENGINE.read_bytes()
    rules_ok = RULES_MD.exists() and RULES_MD.read_text(encoding="utf-8") == rules
    if check:
        if not engine_ok:
            print(f"desactualizado: {ENGINE_COPY.relative_to(ROOT)}")
        if not rules_ok:
            print(f"desactualizado: {RULES_MD.relative_to(ROOT)}")
        return 0 if engine_ok and rules_ok else 1
    ENGINE_COPY.parent.mkdir(parents=True, exist_ok=True)
    RULES_MD.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ENGINE, ENGINE_COPY)
    RULES_MD.write_text(rules, encoding="utf-8")
    print(f"Skill sincronizado: {ENGINE_COPY.relative_to(ROOT)}, {RULES_MD.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
