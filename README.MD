# Valida tu CV — linter de CVs en PDF

**Valida tu CV** revisa tu currículum como un compilador revisa código. Cada problema llega con un código de regla (`CV201`), una severidad (`error`, `advertencia`, `nota`), la página y línea donde ocurre, y una `ayuda` con la corrección. Igual que `rustc --explain`, cualquier regla se puede consultar en detalle.

Está pensado para el mercado laboral chileno (Laborum, Trabajando.com, Computrabajo, Buk, LinkedIn) y para los ATS corporativos más usados (Workday, Taleo, iCIMS, SAP SuccessFactors, Greenhouse, Lever). Funciona en tu equipo: el PDF no se sube a ningún servidor externo.

Una herramienta de **[Industrias MT](https://industriasmt.cl)**, desarrollada por **Matías Ignacio Saavedra Guerra**.

```text
advertencia[CV201]: la página 1 usa un diseño de varias columnas
  --> Pedro_Soto_CV.pdf:1
  |
  | Manejo avanzado de herramienta número 1 en proyectos • Desarrollé el módulo 5 del sistema d…
  | Manejo avanzado de herramienta número 2 en proyectos • Desarrollé el módulo 6 del sistema d…
  |
  = nota: así lee un parser simple las líneas: ambas columnas mezcladas en una sola línea
  = ayuda: Usa una sola columna: mueve la barra lateral (habilidades, idiomas) a secciones propias bajo la experiencia.
```

## Inicio rápido

Necesitas Python 3.9 o superior.

**Windows:** haz doble clic en `run.bat` (o ejecútalo desde una terminal).
**Linux y macOS:** `./run.sh`

El script revisa Python y las dependencias, te pregunta si quieres crear un entorno virtual `.venv` e instalar lo que falte, inicia `app.py` y te ofrece abrir [http://127.0.0.1:5000](http://127.0.0.1:5000) en tu navegador predeterminado.

| Opción (`run.sh` / `run.bat`) | Efecto |
|---|---|
| `-y` / `/y` | Responde "sí" a todo (sin preguntas) |
| `--no-browser` / `/nobrowser` | No abre el navegador |
| `--port N` / `/port N` | Usa otro puerto (por defecto 5000; si está ocupado se usa el siguiente libre) |
| `--no-venv` / `/novenv` | Usa el Python del sistema en vez de `.venv` |
| `--check` / `/check` | Solo revisa las dependencias y sale |

Instalación manual, si prefieres:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt      # Windows: .venv\Scripts\pip install -r requirements.txt
.venv/bin/python app.py --open
```

## Uso en consola

```bash
python ats_checker_chile.py mi_cv.pdf                       # diagnóstico con colores
python ats_checker_chile.py mi_cv.pdf --job oferta.txt      # activa las reglas de palabras clave
python ats_checker_chile.py mi_cv.pdf -v                    # incluye las reglas aprobadas
python ats_checker_chile.py mi_cv.pdf --format json         # reporte JSON
python ats_checker_chile.py mi_cv.pdf --format sarif        # SARIF 2.1.0 (editores, CI)
python ats_checker_chile.py mi_cv.pdf --allow CV312         # desactiva una regla
python ats_checker_chile.py mi_cv.pdf --strict              # las advertencias también fallan
python ats_checker_chile.py --explain CV201                  # explica una regla
python ats_checker_chile.py --list-rules                     # lista todas las reglas
```

Códigos de salida: `0` sin errores, `1` hay errores (o advertencias con `--strict`), `2` error de uso o archivo inexistente. La opción `--resume` de la versión 1.x sigue funcionando.

## Severidades y puntaje

- **error**: puede dejar tu CV ilegible, invisible en las búsquedas o descartado. Corrígelo antes de postular.
- **advertencia**: baja tu posición en el ranking o empeora el escaneo humano de 6 a 10 segundos.
- **nota**: buena práctica con impacto menor.

El puntaje (0-100) es el promedio de las reglas evaluadas, ponderado por el peso de cada una (aprobada 100 %, nota 90 %, advertencia 50 %, error 0 %). Cada error multiplica el total por 0,88 y, mientras quede alguno, el puntaje no supera 84. Un PDF sin texto, cifrado o corrupto obtiene 0. La interfaz también muestra una estimación por plataforma (Workday, Taleo, iCIMS, SuccessFactors, Greenhouse, Lever), que reparte el peso entre categorías según los perfiles públicos de [ats-screener](https://github.com/sunnypatell/ats-screener). Es orientativa: no reproduce el algoritmo de ningún proveedor.

## Reglas

**Parseo del PDF**

| Código | Regla | Peso |
|---|---|---|
| `CV100` | El archivo es un PDF válido | 5 |
| `CV101` | Sin contraseña ni restricciones de copia | 5 |
| `CV102` | Capa de texto seleccionable (prueba de texto plano) | 5 |
| `CV103` | Páginas escaneadas o convertidas en imagen | 5 |
| `CV104` | Texto convertido a contornos vectoriales | 4 |
| `CV105` | Codificación del texto (caracteres basura) | 5 |
| `CV106` | Íconos y caracteres de uso privado | 2 |
| `CV107` | Ligaduras tipográficas (ﬁ, ﬂ, ﬀ) | 3 |
| `CV108` | Texto oculto (blanco, diminuto o fuera de página) | 5 |
| `CV109` | Fuentes incrustadas y con mapa Unicode | 3 |
| `CV110` | Sin JavaScript, formularios ni adjuntos | 3 |
| `CV111` | Metadatos del documento (título, autor, generador) | 1 |
| `CV112` | PDF etiquetado (estructura y accesibilidad) | 1 |
| `CV113` | Tamaño del archivo | 2 |
| `CV114` | Nombre del archivo | 1 |
| `CV115` | Letras espaciadas o palabras pegadas | 3 |

**Diseño**

| Código | Regla | Peso |
|---|---|---|
| `CV201` | Diseño de una sola columna | 5 |
| `CV202` | Tablas y cuadrículas | 3 |
| `CV203` | Datos de contacto fuera del encabezado/pie | 3 |
| `CV204` | Extensión del CV (número de páginas) | 3 |
| `CV205` | Tamaño y orientación de página | 2 |
| `CV206` | Márgenes | 2 |
| `CV207` | Tamaño de letra del cuerpo | 3 |
| `CV208` | Cantidad de tipografías | 1 |
| `CV209` | Gráficos de nivel, íconos e imágenes | 3 |
| `CV210` | Densidad del texto | 2 |
| `CV211` | Consistencia de viñetas | 1 |

**Contenido**

| Código | Regla | Peso |
|---|---|---|
| `CV301` | Correo y teléfono | 5 |
| `CV302` | LinkedIn, ubicación y portafolio | 2 |
| `CV303` | Contacto en las primeras líneas | 3 |
| `CV304` | Nombre como primera línea | 3 |
| `CV305` | Correo profesional | 2 |
| `CV306` | Secciones estándar | 5 |
| `CV307` | Títulos de sección no estándar | 3 |
| `CV308` | Formato de fechas consistente | 4 |
| `CV309` | Rangos de fechas válidos | 4 |
| `CV310` | Orden cronológico inverso | 3 |
| `CV311` | Periodos cortos y brechas sin explicar | 2 |
| `CV312` | Datos personales innecesarios | 2 |
| `CV313` | Texto de plantilla sin reemplazar | 5 |
| `CV314` | Elementos obsoletos | 1 |
| `CV315` | Largo del perfil profesional | 1 |
| `CV316` | Lista de habilidades | 2 |

**Redacción**

| Código | Regla | Peso |
|---|---|---|
| `CV401` | Logros cuantificados | 4 |
| `CV402` | Viñetas que empiezan con verbo de acción | 3 |
| `CV403` | Frases pasivas o débiles | 3 |
| `CV404` | Clichés y señales de texto generado por IA | 3 |
| `CV405` | Largo de las viñetas | 2 |
| `CV406` | Pronombres en primera persona | 1 |
| `CV407` | Palabras duplicadas ('de de') | 3 |
| `CV408` | Posibles errores ortográficos | 3 |
| `CV409` | Puntuación y espacios | 1 |
| `CV410` | Verbos iniciales repetidos | 1 |
| `CV411` | Idioma consistente | 2 |
| `CV412` | Viñetas cortadas en una cifra (p. ej. un `%` sin escapar en LaTeX) | 3 |

**Palabras clave**

| Código | Regla | Peso |
|---|---|---|
| `CV501` | Coincidencia de palabras clave con la oferta *(requiere oferta)* | 5 |
| `CV502` | Palabras clave respaldadas en la experiencia *(requiere oferta)* | 3 |
| `CV503` | Relleno de palabras clave *(requiere oferta)* | 4 |
| `CV504` | Título del cargo en el CV *(requiere oferta)* | 2 |
| `CV505` | Requisitos excluyentes de la oferta *(requiere oferta)* | 3 |
| `CV506` | Idioma del CV y de la oferta *(requiere oferta)* | 3 |

Con `--explain CODIGO` o en la sección **Reglas** de la interfaz web verás el fundamento, la corrección y las fuentes de cada regla.

## Interfaz web

- Carga por arrastrar y soltar, con descripción del cargo opcional.
- Puntaje, veredicto, puntaje por categoría y estimación por plataforma.
- Diagnósticos filtrables por severidad, con el fragmento exacto del texto extraído, la ayuda y la explicación de la regla.
- Palabras clave presentes y faltantes respecto de la oferta.
- **Así ve tu CV un ATS**: el texto plano extraído del PDF, en orden (la prueba de "copiar y pegar en el Bloc de notas").
- **Salida del motor**: el reporte de texto exacto de `ats_checker_chile.py` (el mismo de la consola, sin colores), con botones para copiarlo de un clic o descargarlo como `.txt`, listo para pegarlo en un correo, un chat o un asistente de IA.
- Descarga del reporte en JSON y catálogo completo de reglas.

API local: `POST /api/analyze` (multipart: `resume`, `job_text`), `GET /api/rules`, `GET /api/health`. La respuesta de `/api/analyze` incluye `raw_output` (salida de texto del motor) y `plain_text` (texto extraído del PDF).

## Skill para Claude

`skills/valida-tu-cv/` es un skill (formato Agent Skills de Claude) que incluye el motor completo. Con él instalado, Claude puede auditar un CV en PDF como un compilador, contrastar los hallazgos con el texto extraído, presentar la salida del motor lista para copiar y proponer correcciones priorizadas sin inventar cifras.

```text
skills/valida-tu-cv/
├── SKILL.md                    # instrucciones y flujo de trabajo
├── scripts/ats_checker_chile.py  # copia del motor
├── scripts/requirements.txt
└── references/rules.md         # catálogo de reglas con explicación y fuentes
```

Para instalarlo en Claude Code, copia la carpeta a `~/.claude/skills/valida-tu-cv/` (o a `.claude/skills/` de un proyecto); en Claude.ai, súbelo como skill desde la configuración. Cada vez que cambies el motor, sincroniza la copia con `python tools/sync_skill.py`; la prueba `test_skill_is_in_sync_with_engine` falla si quedan desfasados.

## Pruebas

```bash
pip install -r requirements-dev.txt
pytest tests/
```

Las pruebas generan CVs sintéticos con reportlab (una columna, fechas alineadas a la derecha, dos columnas, texto blanco oculto, PDF escaneado y un CV con errores típicos) y verifican las reglas, la salida JSON/SARIF, la salida de texto, los códigos de salida, la API y que el skill esté sincronizado con el motor.

## Fuentes de la investigación

Reglas y umbrales basados en repositorios de código abierto, ordenados por estrellas (consulta del 14 de diciembre de 2026), y en el consenso de comunidades de reclutamiento:

| Repositorio | ★ | Último push | Uso en este proyecto |
|---|---|---|---|
| [srbhr/Resume-Matcher](https://github.com/srbhr/Resume-Matcher) | 29,6k | dic 2026 | Extracción local y brechas de palabras clave frente a la oferta |
| [posquit0/Awesome-CV](https://github.com/posquit0/Awesome-CV) | 29,1k | oct 2026 | Plantilla LaTeX de referencia; ligaduras y mapeo Unicode en pdfTeX |
| [pymupdf/PyMuPDF](https://github.com/pymupdf/PyMuPDF) · [jsvine/pdfplumber](https://github.com/jsvine/pdfplumber) · [py-pdf/pypdf](https://github.com/py-pdf/pypdf) | 11,3k · 11,0k · 10,3k | dic 2026 | Motores de extracción; aquí se usan pdfplumber y pypdf (MIT/BSD) |
| [xitanggg/open-resume](https://github.com/xitanggg/open-resume) | 9,0k | oct 2024 | Algoritmo de parser documentado: líneas, títulos de sección, puntaje de atributos |
| [sb2nov/resume](https://github.com/sb2nov/resume) | 7,1k | may 2026 | Diseño de una columna como referencia de parseo limpio |
| [sunnypatell/ats-screener](https://github.com/sunnypatell/ats-screener) | 208 | dic 2026 | Perfiles de 6 ATS (Workday, Taleo, iCIMS, Greenhouse, Lever, SuccessFactors) |

Comunidades y guías: r/resumes, r/recruitinghell, r/humanresources, r/jobs; [Adobe Acrobat: errores de formato](https://www.adobe.com/acrobat/resources/resume-formatting-mistakes.html); [Jobscan: tablas y columnas](https://www.jobscan.co/blog/resume-tables-columns-ats/); [Enhancv: prueba de CV en dos columnas](https://enhancv.com/blog/two-column-resume-ats-test/); [Simplify: señales de CV escrito con IA](https://simplify.jobs/blog/can-recruiters-tell-if-ai-wrote-your-resume); guías de Laborum, Computrabajo y Adecco Chile.

Varias cifras que circulan en estas fuentes (porcentajes de rechazo, "92 % de los ATS no rechazan automáticamente") provienen de blogs de empresas con interés comercial y no están verificadas de forma independiente. Por eso las reglas se basan en mecanismos comprobables (¿se extrae el texto?, ¿hay columnas?, ¿las fechas son consistentes?) y no en esas cifras. El caso de las columnas también está en disputa: algunas pruebas recientes muestran que los parsers modernos toleran diseños simples de dos columnas, por lo que `CV201` es una advertencia y no un error.

## Limitaciones

- Es una heurística abierta: no reproduce el algoritmo propietario de ningún ATS.
- La detección de columnas, tablas, gráficos y fotos usa la geometría del PDF y puede dar falsos positivos o negativos en diseños poco comunes.
- La ortografía (`CV408`) usa diccionarios generales de español e inglés. En español solo marca tildes faltantes y letras sobrantes, faltantes o transpuestas, porque el diccionario no incluye muchas conjugaciones. Revisa cada sugerencia.
- La coincidencia de palabras clave es léxica (raíces y frases), no semántica.
- No reemplaza la revisión de una persona.

## Créditos y licencia

Desarrollado por **Matías Ignacio Saavedra Guerra**, fundador de [Industrias MT](https://industriasmt.cl) (Maipú, Santiago).
Licencia MIT (ver `LICENSE`).
