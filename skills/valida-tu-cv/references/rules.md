# Catálogo de reglas de Valida tu CV

Generado desde `ats_checker_chile.py` v2.1.0 con `tools/sync_skill.py`; no lo edites a mano.
Severidad por defecto: la regla decide `error`, `advertencia` o `nota` según lo que encuentra.
Peso: importancia relativa en el puntaje (1 a 5).

## Índice

- **Parseo del PDF**: `CV100`, `CV101`, `CV102`, `CV103`, `CV104`, `CV105`, `CV106`, `CV107`, `CV108`, `CV109`, `CV110`, `CV111`, `CV112`, `CV113`, `CV114`, `CV115`
- **Diseño**: `CV201`, `CV202`, `CV203`, `CV204`, `CV205`, `CV206`, `CV207`, `CV208`, `CV209`, `CV210`, `CV211`
- **Contenido**: `CV301`, `CV302`, `CV303`, `CV304`, `CV305`, `CV306`, `CV307`, `CV308`, `CV309`, `CV310`, `CV311`, `CV312`, `CV313`, `CV314`, `CV315`, `CV316`
- **Redacción**: `CV401`, `CV402`, `CV403`, `CV404`, `CV405`, `CV406`, `CV407`, `CV408`, `CV409`, `CV410`, `CV411`, `CV412`
- **Palabras clave**: `CV501`, `CV502`, `CV503`, `CV504`, `CV505`, `CV506`

## Parseo del PDF

### CV100 · pdf-valido — El archivo es un PDF válido

*Peso 5*

El archivo debe ser un PDF legible (ISO 32000). Si la estructura interna está dañada, el portal de empleo o el ATS rechazará la carga o guardará un archivo vacío. Suele ocurrir con PDFs descargados a medias, renombrados desde .docx o generados por conversores en línea de baja calidad.

**Cómo corregirlo:** Vuelve a exportar el CV desde el editor original (Word, Google Docs, LaTeX) con 'Guardar como PDF'.

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado.

### CV101 · cifrado — Sin contraseña ni restricciones de copia

*Peso 5*

Un PDF protegido con contraseña no puede ser leído por ningún ATS. Un PDF con permisos restringidos (copia o extracción de texto deshabilitada) puede abrirse, pero varios parsers respetan esa restricción y no extraen el texto: el CV queda como un documento vacío en la base de datos del reclutador.

**Cómo corregirlo:** Quita la protección: en Acrobat, 'Proteger > Quitar seguridad'; o vuelve a exportar sin cifrado.

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado; Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV102 · capa-de-texto — Capa de texto seleccionable (prueba de texto plano)

*Peso 5*

Equivale a la 'prueba de Notepad': seleccionar todo, copiar y pegar en un editor de texto plano. Si no hay texto, el ATS recibe un CV vacío: sin nombre, sin contacto, sin experiencia. Es la causa más común de 'invisibilidad' en los filtros del reclutador, más que un rechazo automático.

**Cómo corregirlo:** Exporta desde Word/Google Docs con 'Guardar como PDF' (no 'Imprimir como imagen'); evita escanear el CV.

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources); Consenso de r/resumes, r/recruitinghell y r/humanresources; OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV103 · paginas-escaneadas — Páginas escaneadas o convertidas en imagen

*Peso 5*

Una página compuesta por una imagen grande y poco o nada de texto es un escaneo o una exportación 'como imagen' (común en Canva y apps móviles). Si además tiene texto, ese texto proviene de OCR, cuya calidad varía y suele introducir errores en nombres, correos y fechas.

**Cómo corregirlo:** Genera el PDF directamente desde el editor de texto, no desde una foto o escaneo.

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources); Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV104 · texto-en-curvas — Texto convertido a contornos vectoriales

*Peso 4*

Algunas herramientas de diseño (Canva, Illustrator, Figma) exportan el texto como trazos vectoriales ('outlines'). Visualmente se ve perfecto, pero para el ATS no hay letras, solo dibujos. Se detecta por una gran cantidad de curvas con muy pocos caracteres reales.

**Cómo corregirlo:** Al exportar, desactiva 'convertir texto en contornos' o usa 'PDF estándar' en lugar de 'PDF para imprimir'.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV105 · texto-ilegible — Codificación del texto (caracteres basura)

*Peso 5*

Cuando una fuente no incluye su tabla ToUnicode, el texto se ve bien en pantalla pero se extrae como '(cid:123)', '�' o símbolos sin sentido. El ATS almacena esa basura: tu nombre, correo y habilidades dejan de existir para los filtros de búsqueda. Pasa con fuentes decorativas y algunos exportadores.

**Cómo corregirlo:** Cambia a una fuente estándar (Calibri, Arial, Georgia, Garamond) y vuelve a exportar; en LaTeX usa \usepackage{cmap} o \input{glyphtounicode}.

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado; pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode; Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV106 · fuentes-de-iconos — Íconos y caracteres de uso privado

*Peso 2*

Los íconos de FontAwesome, Material Icons o los símbolos de Wingdings se codifican en el 'área de uso privado' de Unicode. El ATS los extrae como cuadrados vacíos o los elimina; si un ícono reemplaza a una palabra (un sobre en lugar de 'Correo:'), esa etiqueta se pierde.

**Cómo corregirlo:** Reemplaza los íconos por etiquetas de texto ('Correo:', 'Teléfono:', 'LinkedIn:') o déjalos solo como decoración.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV107 · ligaduras — Ligaduras tipográficas (ﬁ, ﬂ, ﬀ)

*Peso 3*

Algunas fuentes y LaTeX (pdfTeX) unen pares como 'fi', 'fl' o 'ff' en un solo glifo. Al extraer el texto, 'ﬁnanzas' o 'certiﬁcación' no coinciden con 'finanzas' o 'certificación' en una búsqueda literal (Taleo, Lever): esas palabras clave se pierden.

**Cómo corregirlo:** En LaTeX agrega \usepackage{cmap} y \input{glyphtounicode} + \pdfgentounicode=1, o desactiva las ligaduras; en Word cambia la fuente.

Fuentes: pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode; Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV108 · texto-oculto — Texto oculto (blanco, diminuto o fuera de página)

*Peso 5*

Pegar la descripción del cargo en letra blanca o de 1 pt es un truco obsoleto. Los ATS modernos eliminan el color, muestran ese bloque en la vista de texto plano y varios lo marcan como spam. El reclutador lo ve y descarta el CV por falta de honestidad. También se revisa texto ubicado fuera del área visible.

**Cómo corregirlo:** Elimina cualquier texto invisible; integra las palabras clave reales en tus logros, de forma visible.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV109 · fuentes — Fuentes incrustadas y con mapa Unicode

*Peso 3*

Las fuentes no incrustadas se sustituyen en el equipo del reclutador (el diseño se descuadra) y algunos ATS en la nube no tienen la fuente original, lo que puede romper la extracción. Las fuentes Type3 (mapas de bits, típicas de LaTeX antiguo) y las fuentes compuestas sin tabla ToUnicode suelen extraerse como texto ilegible.

**Cómo corregirlo:** Activa 'Incrustar fuentes' al exportar (Word: Opciones > Guardar > Incrustar fuentes; LaTeX: usa fuentes Type1/OTF).

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado; pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode.

### CV110 · contenido-activo — Sin JavaScript, formularios ni adjuntos

*Peso 3*

Los portales de empleo y los filtros de seguridad corporativos analizan los archivos subidos. Un PDF con JavaScript o archivos adjuntos puede ser bloqueado como potencialmente malicioso. Los campos de formulario rellenables no siempre se 'aplanan' y su contenido puede no extraerse.

**Cómo corregirlo:** Usa 'Imprimir > Guardar como PDF' o 'Aplanar formulario' para generar un PDF estático.

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado.

### CV111 · metadatos — Metadatos del documento (título, autor, generador)

*Peso 1*

El título del PDF aparece en la pestaña del navegador y en algunos visores de ATS. Un título como 'Microsoft Word - Documento1' o 'Untitled design' se ve descuidado. El campo 'Producer' revela la herramienta usada: impresoras virtuales y Canva merecen una revisión extra del texto extraído.

**Cómo corregirlo:** Define título ('Nombre Apellido — CV') y autor en Archivo > Propiedades antes de exportar.

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV112 · pdf-etiquetado — PDF etiquetado (estructura y accesibilidad)

*Peso 1*

Un PDF 'etiquetado' (Tagged PDF) incluye un árbol de estructura con el orden lógico de lectura, títulos y listas. Mejora la accesibilidad (lectores de pantalla) y ayuda a los parsers modernos a reconstruir el orden correcto. Word y Google Docs lo generan con la opción de accesibilidad activada.

**Cómo corregirlo:** En Word: Guardar como PDF > Opciones > 'Etiquetas de estructura del documento para accesibilidad'.

Fuentes: ISO 32000 (especificación PDF): fuentes, ToUnicode, cifrado; Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV113 · tamano-archivo — Tamaño del archivo

*Peso 2*

Un CV de texto pesa típicamente menos de 500 KB. Un archivo de varios MB indica imágenes de alta resolución, fuentes completas o escaneos, y puede superar el límite de carga de algunos portales o adjuntos de correo.

**Cómo corregirlo:** Comprime las imágenes o elimínalas; exporta con 'Tamaño mínimo' o 'Optimizado para web'.

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile.

### CV114 · nombre-archivo — Nombre del archivo

*Peso 1*

El reclutador ve el nombre del archivo al descargarlo. 'CV final (2).pdf' o 'Documento1.pdf' se pierde entre cientos de archivos. El formato recomendado es 'Nombre_Apellido_Cargo_CV.pdf', sin tildes ni espacios para evitar problemas de codificación en sistemas antiguos.

**Cómo corregirlo:** Renombra el archivo como Nombre_Apellido_Cargo_CV.pdf.

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile; Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV115 · espaciado-texto — Letras espaciadas o palabras pegadas

*Peso 3*

El espaciado de letras decorativo ('E X P E R I E N C I A') se extrae como letras sueltas: el ATS no reconoce el título de la sección. El problema inverso, palabras pegadas ('IngenieroMecánicoSantiago'), ocurre cuando el PDF posiciona cada palabra sin espacios reales e impide encontrar palabras clave. En LaTeX pasa con texto justificado: pdfTeX no escribe espacios, solo deja un hueco, y si una línea queda muy comprimida el hueco es tan chico que el parser une todas sus palabras ('Coordinéelmantenimientodelaplanta...').

**Cómo corregirlo:** Quita el espaciado de caracteres en los títulos y vuelve a exportar con otra herramienta si las palabras salen pegadas.

Fuentes: OpenResume — algoritmo del parser (github.com/xitanggg/open-resume); Consenso de r/resumes, r/recruitinghell y r/humanresources; pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode.

## Diseño

### CV201 · columnas — Diseño de una sola columna

*Peso 5*

Muchos parsers leen de izquierda a derecha a lo ancho de toda la página. En un CV de dos columnas, la línea 'Ingeniero de Procesos' de la izquierda se mezcla con 'Python · SQL' de la derecha. Workday suele leer una columna completa y luego la otra; iCIMS y Taleo pueden intercalar líneas. Algunas pruebas recientes muestran que los parsers modernos toleran columnas simples, pero el riesgo persiste y el diseño de una columna es la opción segura.

**Cómo corregirlo:** Usa una sola columna: mueve la barra lateral (habilidades, idiomas) a secciones propias bajo la experiencia.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; Jobscan — tablas y columnas en ATS (jobscan.co/blog/resume-tables-columns-ats); ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener); OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV202 · tablas — Tablas y cuadrículas

*Peso 3*

Las tablas desordenan la extracción: las celdas se leen fila por fila o se fusionan de forma impredecible (Workday). Una tabla de habilidades o una tabla usada para maquetar el CV puede terminar con el cargo en una línea y la empresa varias líneas después.

**Cómo corregirlo:** Reemplaza las tablas por texto con viñetas o líneas separadas por comas.

Fuentes: Jobscan — tablas y columnas en ATS (jobscan.co/blog/resume-tables-columns-ats); ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV203 · encabezado-pie — Datos de contacto fuera del encabezado/pie

*Peso 3*

Muchos parsers (sobre todo con archivos .docx) ignoran los encabezados y pies de página. Si tu correo o teléfono solo aparecen en esa franja, tu perfil puede quedar sin datos de contacto en la base de datos del reclutador.

**Cómo corregirlo:** Pon nombre, correo y teléfono en el cuerpo del documento, en las primeras líneas.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener); Guías de Laborum, Computrabajo y Adecco Chile.

### CV204 · extension — Extensión del CV (número de páginas)

*Peso 3*

En Chile se espera un CV de 1 página para estudiantes y perfiles junior, y de 2 páginas como máximo para perfiles con experiencia. Tres páginas solo se justifican con más de 10 años de trayectoria o en contextos académicos. Una última página con pocas líneas se ve descuidada.

**Cómo corregirlo:** Recorta a 1-2 páginas: prioriza los últimos 10 años y los logros con métricas.

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile; Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV205 · tamano-pagina — Tamaño y orientación de página

*Peso 2*

Los tamaños esperados son Carta (216 × 279 mm), A4 (210 × 297 mm) u Oficio chileno (216 × 330 mm), en orientación vertical. Páginas horizontales, tamaños mixtos o formatos tipo póster se imprimen mal y algunos parsers los procesan como imágenes.

**Cómo corregirlo:** Configura la página en tamaño Carta o A4, orientación vertical.

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile.

### CV206 · margenes — Márgenes

*Peso 2*

Los márgenes recomendados están entre 1,27 cm (0,5") y 2,54 cm (1"). Con márgenes menores, el texto se corta al imprimir y algunos parsers descartan contenido pegado al borde; con márgenes muy amplios se desperdicia espacio.

**Cómo corregirlo:** Ajusta los márgenes a 1,5-2,5 cm por lado.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV207 · tamano-letra — Tamaño de letra del cuerpo

*Peso 3*

El texto principal debe medir entre 10 y 12 pt. Bajo 9,5 pt cuesta leerlo en pantalla y en papel; sobre 13 pt se ve poco profesional y desperdicia espacio. Los textos secundarios (fechas, ubicación) pueden ser algo menores, pero no bajo 8 pt.

**Cómo corregirlo:** Usa 10-12 pt para el cuerpo, 13-16 pt para títulos y 18-24 pt para tu nombre.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV208 · variedad-fuentes — Cantidad de tipografías

*Peso 1*

Usar más de 2-3 familias tipográficas se percibe desordenado y aumenta la probabilidad de que alguna no esté incrustada o no tenga mapa Unicode. Lo estándar: una familia para todo el CV (variando peso y tamaño).

**Cómo corregirlo:** Limita el CV a una o dos familias (por ejemplo, Calibri para todo, o Georgia + Arial).

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV209 · graficos — Gráficos de nivel, íconos e imágenes

*Peso 3*

Las barras o estrellas de nivel ('Excel ★★★★☆', barras de progreso) no transmiten ningún dato al ATS y ocupan espacio valioso. Para el reclutador tampoco son comparables (¿qué es '4 estrellas' de Python?). Los íconos como imagen se pierden en la extracción.

**Cómo corregirlo:** Reemplaza los gráficos por texto: 'Excel (avanzado: tablas dinámicas, Power Query)'.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV210 · densidad — Densidad del texto

*Peso 2*

En el escaneo de 6 a 10 segundos el reclutador busca cargo, empresa, fechas y los primeros logros. Un muro de texto (más de ~750 palabras por página) dificulta encontrar esa información; un CV con muy poco texto (menos de 200 palabras) no entrega evidencia suficiente para el ranking semántico.

**Cómo corregirlo:** Apunta a 350-650 palabras por página, con viñetas de 1-2 líneas.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV211 · consistencia-vinetas — Consistencia de viñetas

*Peso 1*

Mezclar símbolos de viñeta ('•', '-', '➢', '✓') se ve descuidado, y algunos símbolos de fuentes especiales (Wingdings, Symbol) se extraen como caracteres de uso privado. Una sola viñeta estándar ('•') es lo más seguro.

**Cómo corregirlo:** Usa un único símbolo de viñeta, preferentemente '•'.

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

## Contenido

### CV301 · contacto-esencial — Correo y teléfono

*Peso 5*

El correo y el teléfono son los dos campos que todo ATS intenta extraer primero. Sin ellos, aunque tu CV quede primero en el ranking, el reclutador no puede contactarte. Deben estar en texto plano (no como imagen ni ícono).

**Cómo corregirlo:** Agrega tu correo y tu celular con formato internacional (+56 9 XXXX XXXX) en las primeras líneas.

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile; OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV302 · contacto-complementario — LinkedIn, ubicación y portafolio

*Peso 2*

Los reclutadores chilenos revisan LinkedIn casi siempre, y los ATS filtran por ubicación ('Santiago', 'Región Metropolitana'). Basta con comuna y ciudad; no pongas tu dirección completa. Para perfiles técnicos, un enlace a GitHub o portafolio aporta evidencia. El RUT es opcional: inclúyelo solo si la postulación lo pide (es un dato personal según la Ley 21.719).

**Cómo corregirlo:** Agrega 'Comuna, Ciudad' y la URL corta de tu LinkedIn (linkedin.com/in/tu-nombre).

Fuentes: Guías de Laborum, Computrabajo y Adecco Chile; Ley 21.719 de protección de datos personales (Chile).

### CV303 · contacto-arriba — Contacto en las primeras líneas

*Peso 3*

En el escaneo humano de 6 a 10 segundos, la vista empieza arriba a la izquierda: nombre, cargo actual y contacto. Los parsers también asumen que el bloque de perfil (nombre, correo, teléfono) está al inicio del documento.

**Cómo corregirlo:** Ubica nombre, titular, correo, teléfono, ciudad y LinkedIn en las primeras 5-8 líneas.

Fuentes: OpenResume — algoritmo del parser (github.com/xitanggg/open-resume); Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV304 · nombre-arriba — Nombre como primera línea

*Peso 3*

La primera línea extraída debería ser tu nombre: es lo que el parser asigna al campo 'Nombre' y lo primero que lee el reclutador. Si el CV empieza con 'Curriculum Vitae', una foto o una barra lateral, el perfil puede quedar con un nombre incorrecto.

**Cómo corregirlo:** Haz que la primera línea del documento sea tu nombre completo (sin el título 'Curriculum Vitae').

Fuentes: OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV305 · correo-profesional — Correo profesional

*Peso 2*

Un correo como 'gatito_xd92@...' resta credibilidad inmediata. Lo ideal es nombre.apellido@ (Gmail u Outlook sirven perfectamente) o tu dominio propio. Correos institucionales antiguos (de un empleo anterior) también son mala idea.

**Cómo corregirlo:** Crea un correo con tu nombre y apellido, por ejemplo nombre.apellido@gmail.com.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; Guías de Laborum, Computrabajo y Adecco Chile.

### CV306 · secciones-estandar — Secciones estándar

*Peso 5*

Los ATS clasifican el texto según los títulos de sección. Con títulos estándar ('Experiencia Laboral', 'Educación', 'Habilidades') cada bloque llega al campo correcto; sin ellos, el texto cae en un campo 'misceláneo' que no se indexa para las búsquedas del reclutador.

**Cómo corregirlo:** Usa títulos simples: Perfil, Experiencia Laboral, Educación, Habilidades, Proyectos, Certificaciones, Idiomas.

Fuentes: OpenResume — algoritmo del parser (github.com/xitanggg/open-resume); Consenso de r/resumes, r/recruitinghell y r/humanresources; Guías de Laborum, Computrabajo y Adecco Chile.

### CV307 · titulos-creativos — Títulos de sección no estándar

*Peso 3*

Títulos como 'Mi trayectoria', 'Dónde he estado' o 'Toolkit' confunden al clasificador de secciones. El contenido termina sin clasificar y no aparece cuando el reclutador filtra por experiencia o habilidades.

**Cómo corregirlo:** Renombra el título con su equivalente estándar (ej. 'Mi trayectoria' → 'Experiencia Laboral').

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV308 · formato-fechas — Formato de fechas consistente

*Peso 4*

Mezclar formatos ('Ene 2021', '2022-03', '05/23') hace que la calculadora de antigüedad del ATS lea mal tus años de experiencia: hay casos documentados de 8 años leídos como 2-3 en los filtros del reclutador. Elige un formato y úsalo en todo el CV, incluido el término para el cargo actual ('Presente').

**Cómo corregirlo:** Usa un único formato, por ejemplo 'Mar 2023 – Presente', en todos los cargos y estudios.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV309 · fechas-validas — Rangos de fechas válidos

*Peso 4*

Un rango cuyo fin es anterior a su inicio, o una fecha futura en un cargo ya terminado, rompe el cálculo de experiencia del ATS y es una señal de descuido para el reclutador.

**Cómo corregirlo:** Revisa que cada rango sea 'inicio – fin' y que no haya fechas futuras salvo 'Presente'.

Fuentes: ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV310 · orden-cronologico — Orden cronológico inverso

*Peso 3*

El formato esperado por ATS y reclutadores es cronológico inverso: el cargo más reciente primero. El parser asume que el primer cargo es el actual para llenar los campos 'Cargo actual' y 'Empresa actual'.

**Cómo corregirlo:** Ordena la experiencia del cargo más reciente al más antiguo.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; OpenResume — algoritmo del parser (github.com/xitanggg/open-resume).

### CV311 · estadias-y-brechas — Periodos cortos y brechas sin explicar

*Peso 2*

Un cargo de 3 meses sin contexto se lee como un despido o una renuncia rápida. Si fue un contrato, práctica o proyecto, indícalo junto al cargo ('Analista de Datos (Contrato)'). Las brechas de más de 12 meses no son descalificantes, pero conviene explicarlas brevemente (estudios, proyecto propio, cuidado familiar).

**Cómo corregirlo:** Agrega '(Contrato)', '(Práctica)' o '(Proyecto)' a los cargos cortos y una línea para brechas largas.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV312 · datos-sensibles — Datos personales innecesarios

*Peso 2*

Fecha de nacimiento, edad, estado civil, nacionalidad, religión, número de hijos, previsión o una foto no aportan al ATS y exponen a sesgos. En Chile es una práctica aún común, pero las guías actuales recomiendan omitirlos; la Ley 21.719 de datos personales refuerza el principio de minimización. Inclúyelos solo si la oferta los pide expresamente.

**Cómo corregirlo:** Elimina los datos personales que no sean nombre, contacto, ciudad y LinkedIn (y la foto, salvo que la pidan).

Fuentes: Ley 21.719 de protección de datos personales (Chile); Guías de Laborum, Computrabajo y Adecco Chile; Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV313 · texto-plantilla — Texto de plantilla sin reemplazar

*Peso 5*

'Lorem ipsum', '[Nombre de la empresa]' o 'correo@ejemplo.com' olvidados en el CV son un descarte inmediato: demuestran falta de revisión.

**Cómo corregirlo:** Busca y reemplaza todo el texto de ejemplo de la plantilla.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV314 · elementos-obsoletos — Elementos obsoletos

*Peso 1*

'Referencias disponibles a solicitud' se da por entendido; la sección 'Objetivo' fue reemplazada por un 'Perfil' de 2-3 líneas orientado al cargo; el título 'Curriculum Vitae' ocupa el lugar de tu nombre. Ocupan espacio sin aportar.

**Cómo corregirlo:** Elimina estas líneas y usa ese espacio para logros.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV315 · largo-perfil — Largo del perfil profesional

*Peso 1*

El perfil o resumen debe tener 2-4 líneas (40-80 palabras): cargo objetivo, años de experiencia, 2-3 fortalezas con evidencia. Un párrafo largo no se lee en el escaneo inicial.

**Cómo corregirlo:** Reduce el perfil a 2-4 líneas concretas, sin adjetivos genéricos.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV316 · lista-habilidades — Lista de habilidades

*Peso 2*

Listar 50 herramientas sin mostrar cómo las usaste no gana puntos en el ranking semántico (Workday/HiredScore, iCIMS) y no convence a un revisor técnico. Una sección con 10-30 habilidades relevantes, respaldadas en la experiencia, es más efectiva.

**Cómo corregirlo:** Deja 10-30 habilidades relevantes al cargo y menciona las principales dentro de tus logros.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

## Redacción

### CV401 · cuantificacion — Logros cuantificados

*Peso 4*

Los modelos de ranking semántico y los reclutadores buscan evidencia medible: 'Reduje la latencia p95 en 42% (380 → 220 ms) implementando caché' pesa mucho más que 'Encargado de optimizar sistemas'. La fórmula XYZ de Google: 'Logré [X], medido por [Y], haciendo [Z]'.

**Cómo corregirlo:** Agrega números a tus logros: %, montos ($, UF), tiempos, cantidades de personas, clientes o proyectos.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener); Resume-Matcher (github.com/srbhr/Resume-Matcher).

### CV402 · verbos-accion — Viñetas que empiezan con verbo de acción

*Peso 3*

Una viñeta que empieza con un verbo de acción en pasado ('Diseñé', 'Reduje', 'Implementé') comunica responsabilidad y resultado. Las que empiezan con sustantivos o con 'Responsable de...' describen funciones, no logros.

**Cómo corregirlo:** Empieza cada viñeta con un verbo de acción: Lideré, Diseñé, Implementé, Reduje, Aumenté, Automaticé.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV403 · frases-debiles — Frases pasivas o débiles

*Peso 3*

'Responsable de', 'Encargado de', 'Apoyo en' o 'Tareas varias' copian la descripción del cargo en lugar de mostrar resultados. Para el reclutador indican qué debías hacer, no qué lograste.

**Cómo corregirlo:** Reescribe: 'Responsable de inventario' → 'Reduje quiebres de stock en 30% rediseñando el control de inventario'.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV404 · cliches-ia — Clichés y señales de texto generado por IA

*Peso 3*

Con portales inundados de CVs generados por LLM, los reclutadores descartan rápido el texto con clichés ('spearheaded', 'leveraged', 'sinergia', 'apasionado por', 'orientado a resultados') y viñetas con la misma plantilla ('..., lo que resultó en...'). Datos de Simplify muestran un alza marcada de estos verbos desde 2023. Usar IA para pulir está bien; el problema es el texto genérico sin cifras ni hechos propios.

**Cómo corregirlo:** Reemplaza los clichés por hechos concretos: qué hiciste, con qué herramienta y qué resultado medible obtuviste.

Fuentes: Simplify — señales de CVs escritos con IA (simplify.jobs/blog); Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV405 · largo-vinetas — Largo de las viñetas

*Peso 2*

Las viñetas efectivas tienen 1-2 líneas (12-30 palabras). Más de 35 palabras es un párrafo que nadie lee en el escaneo inicial; menos de 5 palabras suele ser una tarea sin contexto ni resultado.

**Cómo corregirlo:** Divide las viñetas largas y complementa las muy cortas con el resultado obtenido.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV406 · pronombres — Pronombres en primera persona

*Peso 1*

La convención del CV es omitir el sujeto: 'Diseñé...' en lugar de 'Yo diseñé...' o 'I designed...'. Los pronombres alargan las viñetas sin aportar.

**Cómo corregirlo:** Elimina 'yo', 'I', 'my', 'me' al inicio de las viñetas.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV407 · palabras-repetidas — Palabras duplicadas ('de de')

*Peso 3*

Una palabra repetida por error ('de de', 'the the') es un error tipográfico que el reclutador detecta enseguida. Los errores tipográficos son, según los reclutadores, la causa número uno de descarte humano inmediato.

**Cómo corregirlo:** Corrige la repetición.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV408 · ortografia — Posibles errores ortográficos

*Peso 3*

Los errores de ortografía y de tildes son el descarte humano número uno según reclutadores (r/humanresources, r/recruitinghell): señalan falta de atención al detalle. Este chequeo usa diccionarios de español e inglés y solo marca palabras en minúscula con una corrección cercana; los nombres propios y términos técnicos se ignoran. Revisa cada sugerencia: puede haber falsos positivos.

**Cómo corregirlo:** Corrige las palabras marcadas y pasa el corrector de Word/Google Docs antes de exportar.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV409 · puntuacion — Puntuación y espacios

*Peso 1*

Espacios antes de comas o puntos, y viñetas que a veces terminan con punto y a veces no, son detalles que un revisor atento nota. Elige una regla (con o sin punto final) y aplícala en todas las viñetas.

**Cómo corregirlo:** Unifica el punto final de las viñetas y elimina espacios antes de signos de puntuación.

Fuentes: Adobe Acrobat — errores de formato en CVs (adobe.com/acrobat/resources).

### CV410 · verbos-repetidos — Verbos iniciales repetidos

*Peso 1*

Empezar cinco viñetas con 'Desarrollé' empobrece la lectura y hace parecer que todas las tareas fueron iguales. Varía los verbos según el tipo de logro.

**Cómo corregirlo:** Alterna verbos: Desarrollé, Diseñé, Implementé, Automaticé, Optimicé, Lideré.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV411 · mezcla-idiomas — Idioma consistente

*Peso 2*

Un CV que mezcla secciones en español e inglés confunde al clasificador de idioma del ATS y al reclutador. Escribe todo el CV en el idioma de la oferta; los nombres de tecnologías pueden quedar en inglés.

**Cómo corregirlo:** Unifica el idioma del CV según la oferta.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV412 · cifras-truncadas — Viñetas cortadas en una cifra

*Peso 3*

Una viñeta que termina en 'bajando los costos del 15' o 'creció un 30', sin el signo % ni el resto de la frase, quedó cortada. La causa más común es LaTeX: '%' inicia un comentario, así que '15% respecto al año anterior' sin escapar borra el signo y todo lo que sigue en esa línea del código fuente. El reclutador ve una frase incompleta y el ATS pierde la cifra y el contexto.

**Cómo corregirlo:** Revisa la frase completa en el archivo fuente; en LaTeX escribe '\%' en vez de '%'.

Fuentes: pdfTeX/LaTeX: ligaduras y paquete cmap/glyphtounicode; Consenso de r/resumes, r/recruitinghell y r/humanresources.

## Palabras clave

### CV501 · coincidencia-keywords — Coincidencia de palabras clave con la oferta

*Peso 5 · requiere la descripción del cargo (`--job`)*

Taleo y otros ATS hacen coincidencia literal: si la oferta dice 'gestión de proyectos' y tu CV dice 'administración de iniciativas', no hay coincidencia. Los ATS semánticos (Workday, iCIMS) son más flexibles, pero igual premian el vocabulario exacto. El rango recomendado es incluir de forma natural 25-35 términos de la oferta, con la sigla y su forma completa al menos una vez (ej. 'Control Estadístico de Procesos (SPC)').

**Cómo corregirlo:** Incorpora los términos faltantes que sí correspondan a tu experiencia, con el mismo vocabulario de la oferta.

Fuentes: ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener); Resume-Matcher (github.com/srbhr/Resume-Matcher); Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV502 · keywords-con-evidencia — Palabras clave respaldadas en la experiencia

*Peso 3 · requiere la descripción del cargo (`--job`)*

Los modelos de ranking actuales (HiredScore en Workday, el matcher de iCIMS) evalúan el contexto: una habilidad vale más cuando aparece en una viñeta con una acción y un resultado que cuando solo figura en la lista de habilidades.

**Cómo corregirlo:** Menciona las habilidades clave dentro de tus logros: 'Automaticé reportes con Python y SQL, ahorrando 6 h semanales'.

Fuentes: ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener); Consenso de r/resumes, r/recruitinghell y r/humanresources.

### CV503 · keyword-stuffing — Relleno de palabras clave

*Peso 4 · requiere la descripción del cargo (`--job`)*

Repetir un término decenas de veces o pegar trozos de la oferta en el CV es 'keyword stuffing'. Los ATS modernos lo detectan (y algunos lo marcan como spam) y el reclutador lo nota en segundos.

**Cómo corregirlo:** Menciona cada término de forma natural 1-3 veces y elimina fragmentos copiados de la oferta.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV504 · titulo-cargo — Título del cargo en el CV

*Peso 2 · requiere la descripción del cargo (`--job`)*

Los reclutadores buscan por título de cargo ('Ingeniero de Procesos', 'Analista de Datos'). Si tu titular o tu último cargo usan el mismo nombre que la oferta (cuando es veraz), apareces en más búsquedas.

**Cómo corregirlo:** Si corresponde, usa el título exacto de la oferta en tu titular o perfil.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV505 · requisitos-excluyentes — Requisitos excluyentes de la oferta

*Peso 3 · requiere la descripción del cargo (`--job`)*

El rechazo automático real suele venir de preguntas excluyentes (años de experiencia, licencias, idioma, ubicación), no del texto del CV. Aun así, conviene que tu CV refleje esos requisitos de forma explícita para pasar los filtros del reclutador.

**Cómo corregirlo:** Si cumples el requisito, hazlo explícito en el CV (ej. 'Inglés avanzado (C1)', 'Licencia clase B').

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources; ATS Screener — perfiles de 6 ATS (github.com/sunnypatell/ats-screener).

### CV506 · idioma-oferta — Idioma del CV y de la oferta

*Peso 3 · requiere la descripción del cargo (`--job`)*

Si la oferta está en inglés y tu CV en español (o al revés), la coincidencia de palabras clave cae drásticamente y el reclutador puede asumir que no dominas el idioma de trabajo.

**Cómo corregirlo:** Postula con un CV en el mismo idioma de la oferta.

Fuentes: Consenso de r/resumes, r/recruitinghell y r/humanresources.
