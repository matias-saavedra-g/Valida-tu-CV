# ATS Checker Chile — Guía rápida

## Instalación

Para utilizar la herramienta (tanto la versión CLI como la versión Web), debes instalar las dependencias requeridas:

```bash
# Dependencia base (CLI y Web)
pip install pdfplumber --break-system-packages

# Dependencia adicional para la versión Web
pip install flask --break-system-packages
```

## Uso de la Versión Web (Interfaz Interactiva)

Para ejecutar la aplicación con interfaz web responsiva y amigable:

```bash
python3 app.py
```

Esto levantará el servidor en tu entorno local. Luego, abre tu navegador y accede a:
[http://127.0.0.1:5000](http://127.0.0.1:5000)

**Características de la versión Web:**

- Carga de archivos por arrastrar y soltar (Drag & Drop).
- Pegado interactivo de descripción de cargo para matching de palabras clave.
- Nube visual de palabras clave coincidentes y recomendadas faltantes.
- Filtros rápidos por estado de chequeo (Críticos, Advertencias, Aprobados).

---

## Uso de la Versión CLI (Consola)

### Uso básico

```bash
python3 ats_checker_chile.py --resume mi_cv.pdf
```

### Con descripción de cargo (matching de palabras clave)

```bash
python3 ats_checker_chile.py --resume mi_cv.pdf --job oferta.txt
```

### Exportar reporte a JSON

```bash
python3 ats_checker_chile.py --resume mi_cv.pdf --job oferta.txt --json reporte.json
```

## Qué revisa (10 checks)

1. Extraibilidad de texto (Notepad/Highlight Test)
2. Columnas paralelas / tablas (rompen Buk, Workday, SAP SuccessFactors)
3. Riesgo de datos de contacto solo en encabezado/pie de página
4. Email, teléfono +56, LinkedIn, RUT
5. Títulos de sección estándar en español
6. Cuantificación de logros ($, %, números)
7. Verbos de acción vs. frases débiles ("responsable de")
8. Nombre y formato de archivo (PDF, sin "final_final(2)")
9. Extensión (1–2 páginas recomendado en Chile)
10. Coincidencia de palabras clave vs. la oferta (opcional)

## Limitaciones (léelas antes de confiar 100% en el resultado)

- Es una **heurística de código abierto**, no replica el algoritmo interno real
  de Buk, Workday, SAP SuccessFactors, LinkedIn Talent Hub, Teamtailor,
  Greenhouse o Lever — cada ATS propietario pondera distinto.
- La detección de columnas/tablas usa geometría de texto (gaps de x0 > 100pt
  en una misma línea); diseños poco convencionales pueden dar falsos
  positivos/negativos — úsalo como señal, no como veredicto absoluto.
- No evalúa diseño visual, tipografía real ni compatibilidad de fuentes.
- No reemplaza una revisión humana ni herramientas comerciales como Jobscan.
