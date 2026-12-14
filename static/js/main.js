// main.js — Valida tu CV (Industrias MT)
// Interfaz del linter: carga del PDF, llamada a /api/analyze y presentación
// de los diagnósticos con el estilo de un compilador.

(() => {
    'use strict';

    const $ = (sel) => document.querySelector(sel);
    const RING = 2 * Math.PI * 52;
    const SEV = {
        error: { icon: 'i-error', label: 'error' },
        warning: { icon: 'i-warn', label: 'advertencia' },
        note: { icon: 'i-note', label: 'nota' },
        pass: { icon: 'i-pass', label: 'ok' },
        skip: { icon: 'i-skip', label: 'omitido' },
    };
    const VERDICTS = {
        'listo': 'Listo para postular',
        'compatible-con-observaciones': 'Compatible, con observaciones',
        'alto-riesgo': 'Alto riesgo en el ranking',
        'requiere-correcciones': 'Requiere correcciones',
        'ilegible': 'PDF ilegible para un ATS',
    };
    const LOADING = [
        'Extrayendo la capa de texto del PDF…',
        'Revisando fuentes, ligaduras y codificación Unicode…',
        'Buscando texto oculto, columnas y tablas…',
        'Clasificando secciones y validando fechas…',
        'Evaluando logros, verbos de acción y clichés…',
        'Comparando palabras clave con la oferta…',
    ];

    const form = $('#analyze-form');
    const dropzone = $('#dropzone');
    const input = $('#resume-input');
    const fileInfo = $('#file-info');
    const fileName = $('#file-name');
    const prompt = dropzone.querySelector('.dropzone-prompt');
    const jobText = $('#job-text');
    const submitBtn = $('#submit-btn');
    const formError = $('#form-error');

    let report = null;
    let rules = {};
    let filter = 'issues';
    let loadingTimer = null;

    const icon = (id, cls = 'icon') =>
        `<svg class="${cls}" aria-hidden="true"><use href="#${id}"/></svg>`;
    const esc = (v) => String(v ?? '')
        .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;').replace(/'/g, '&#039;');

    // ------------------------------------------------------------------
    // Carga de archivo
    // ------------------------------------------------------------------
    ['dragenter', 'dragover'].forEach((ev) => dropzone.addEventListener(ev, (e) => {
        e.preventDefault();
        dropzone.classList.add('dragover');
    }));
    ['dragleave', 'drop'].forEach((ev) => dropzone.addEventListener(ev, (e) => {
        e.preventDefault();
        dropzone.classList.remove('dragover');
    }));
    dropzone.addEventListener('drop', (e) => {
        const f = e.dataTransfer?.files?.[0];
        if (f) setFile(f);
    });
    input.addEventListener('change', () => input.files[0] && setFile(input.files[0]));
    $('#remove-file-btn').addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        resetFile();
    });

    function setFile(file) {
        hideError();
        if (!/\.pdf$/i.test(file.name)) {
            showError('Selecciona un archivo PDF.');
            resetFile();
            return;
        }
        const dt = new DataTransfer();
        dt.items.add(file);
        input.files = dt.files;
        fileName.textContent = file.name;
        prompt.classList.add('hidden');
        fileInfo.classList.remove('hidden');
    }

    function resetFile() {
        input.value = '';
        fileInfo.classList.add('hidden');
        prompt.classList.remove('hidden');
    }

    jobText.addEventListener('input', () => {
        $('#char-count').textContent = jobText.value.length.toLocaleString('es-CL');
    });

    function showError(msg) {
        formError.textContent = msg;
        formError.classList.remove('hidden');
    }
    function hideError() { formError.classList.add('hidden'); }

    // ------------------------------------------------------------------
    // Envío
    // ------------------------------------------------------------------
    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        hideError();
        if (!input.files || !input.files.length) {
            showError('Sube tu CV en PDF para comenzar.');
            return;
        }
        setLoading(true);
        try {
            const res = await fetch('/api/analyze', { method: 'POST', body: new FormData(form) });
            const data = await res.json().catch(() => ({}));
            if (!res.ok) throw new Error(data.error || `Error ${res.status} al analizar el archivo.`);
            report = data;
            render(data);
            $('#results-state').classList.remove('hidden');
            $('#results-state').scrollIntoView({ behavior: 'smooth', block: 'start' });
        } catch (err) {
            showError(err.message || 'No se pudo analizar el archivo.');
        } finally {
            setLoading(false);
        }
    });

    function setLoading(on) {
        submitBtn.disabled = on;
        submitBtn.querySelector('.btn-text').textContent = on ? 'Analizando…' : 'Iniciar diagnóstico';
        submitBtn.querySelector('.spinner').classList.toggle('hidden', !on);
        $('#loading-state').classList.toggle('hidden', !on);
        if (on) {
            $('#results-state').classList.add('hidden');
            let i = 0;
            $('#loading-text').textContent = LOADING[0];
            clearInterval(loadingTimer);
            loadingTimer = setInterval(() => {
                i = (i + 1) % LOADING.length;
                $('#loading-text').textContent = LOADING[i];
            }, 1400);
        } else {
            clearInterval(loadingTimer);
        }
    }

    // ------------------------------------------------------------------
    // Presentación del reporte
    // ------------------------------------------------------------------
    function render(data) {
        const s = data.summary;
        $('#result-filename').textContent = data.file?.name || data.filename || '';
        $('#verdict-title').textContent = VERDICTS[s.verdict] || s.verdict;
        $('#verdict-text').textContent = s.verdict_text;
        $('#count-error').textContent = s.errors;
        $('#count-warning').textContent = s.warnings;
        $('#count-note').textContent = s.notes;
        $('#count-pass').textContent = s.passed;
        const pl = (n, one, many) => (n === 1 ? one : many);
        $('#label-error').textContent = pl(s.errors, 'error', 'errores');
        $('#label-warning').textContent = pl(s.warnings, 'advertencia', 'advertencias');
        $('#label-note').textContent = pl(s.notes, 'nota', 'notas');
        $('#label-pass').textContent = pl(s.passed, 'aprobada', 'aprobadas');
        animateScore(s.score, s.errors);
        renderCategories(s.categories);
        renderPlatforms(s.platforms);

        const ds = data.diagnostics || [];
        const n = (sev) => ds.filter((d) => d.severity === sev).length;
        $('#tab-error').textContent = n('error');
        $('#tab-warning').textContent = n('warning');
        $('#tab-note').textContent = n('note');
        $('#tab-pass').textContent = n('pass');
        $('#tab-issues').textContent = n('error') + n('warning') + n('note');
        $('#tab-all').textContent = ds.length;
        renderDiagnostics();
        renderKeywords(data.keywords);
        $('#plain-text').textContent = data.plain_text?.trim() || '(no se extrajo texto: así de vacío lo ve un ATS)';
        $('#raw-output').textContent = data.raw_output || '';
        renderStats(data.stats, data.file);
    }

    function scoreColor(score, errors) {
        if (errors > 0 || score < 65) return '#dc2626';
        if (score < 85) return '#d97706';
        return '#10b981';
    }

    function animateScore(score, errors) {
        const ring = $('#ring-progress');
        ring.style.strokeDasharray = RING;
        ring.style.strokeDashoffset = RING;
        ring.style.stroke = scoreColor(score, errors);
        $('#score-ring').setAttribute('aria-label', `Puntaje ${score} de 100`);
        requestAnimationFrame(() => {
            ring.style.strokeDashoffset = RING - (score / 100) * RING;
        });
        const el = $('#score-number');
        const t0 = performance.now();
        const step = (t) => {
            const p = Math.min((t - t0) / 900, 1);
            el.textContent = Math.round(score * (1 - Math.pow(1 - p, 3)));
            if (p < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
    }

    function renderCategories(cats) {
        $('#category-bars').innerHTML = cats.map((c) => {
            const na = c.score === null || c.score === undefined;
            const color = na ? '#d1d5db' : scoreColor(c.score, 0);
            return `<div class="bar-row ${na ? 'na' : ''}">
                <span>${esc(c.label)}</span>
                <div class="bar-track"><div class="bar-fill" data-w="${na ? 0 : c.score}" style="background:${color}"></div></div>
                <span class="bar-value">${na ? '—' : c.score}</span>
            </div>`;
        }).join('');
        requestAnimationFrame(() => document.querySelectorAll('.bar-fill').forEach((b) => {
            b.style.width = `${b.dataset.w}%`;
        }));
    }

    function renderPlatforms(list) {
        $('#platform-list').innerHTML = (list || []).map((p) =>
            `<div class="platform" title="${esc(p.focus)}"><span>${esc(p.name)}</span><b>${p.score}</b></div>`
        ).join('');
    }

    document.querySelectorAll('.filter-tab').forEach((tab) => tab.addEventListener('click', () => {
        document.querySelectorAll('.filter-tab').forEach((t) => {
            t.classList.toggle('active', t === tab);
            t.setAttribute('aria-selected', t === tab ? 'true' : 'false');
        });
        filter = tab.dataset.filter;
        renderDiagnostics();
    }));

    function renderDiagnostics() {
        const box = $('#diagnostics');
        const ds = (report?.diagnostics || []).filter((d) => {
            if (filter === 'all') return true;
            if (filter === 'issues') return ['error', 'warning', 'note'].includes(d.severity);
            return d.severity === filter;
        });
        if (!ds.length) {
            box.innerHTML = `<div class="empty-list">${filter === 'issues'
                ? '¡Sin problemas! Todas las reglas evaluadas fueron aprobadas.'
                : 'No hay diagnósticos en esta categoría.'}</div>`;
            return;
        }
        box.innerHTML = ds.map(diagHtml).join('');
        box.querySelectorAll('.diag-head').forEach((h) => h.addEventListener('click', () => {
            const card = h.closest('.diag');
            card.classList.toggle('open');
            h.setAttribute('aria-expanded', card.classList.contains('open'));
        }));
        box.querySelectorAll('.explain-toggle').forEach((b) => b.addEventListener('click', () => {
            const ex = b.nextElementSibling;
            ex.classList.toggle('hidden');
            b.textContent = ex.classList.contains('hidden') ? `Ver explicación de ${b.dataset.code}` : 'Ocultar explicación';
        }));
    }

    function diagHtml(d) {
        const sev = SEV[d.severity] || SEV.note;
        const issue = ['error', 'warning', 'note'].includes(d.severity);
        const spans = (d.spans || []).filter((s) => s.snippet);
        const code = spans.length ? `<div class="code-block">${spans.map((s) => {
            const loc = s.page ? `p${s.page}${s.line ? ':' + s.line : ''}` : '';
            return `<div class="code-line"><span class="code-gutter">${esc(loc)}</span><span>${esc(s.snippet)}</span></div>`;
        }).join('')}</div>` : '';
        const notes = (d.notes || []).map((n) => `<div class="diag-note"><b>= nota:</b><span>${esc(n)}</span></div>`).join('');
        const help = issue && d.help ? `<div class="diag-help"><b>ayuda:</b><span>${esc(d.help)}</span></div>` : '';
        const rule = rules[d.code];
        const explain = rule ? `<button type="button" class="explain-toggle" data-code="${esc(d.code)}">Ver explicación de ${esc(d.code)}</button>
            <div class="explain hidden">${esc(rule.explain)}${rule.sources?.length
                ? `<ul>${rule.sources.map((x) => `<li>${esc(x)}</li>`).join('')}</ul>` : ''}</div>` : '';
        const body = issue || d.severity === 'skip' ? (code + notes + help + explain) : (code + explain);
        return `<article class="diag sev-${esc(d.severity)}">
            <button type="button" class="diag-head" aria-expanded="false">
                ${icon(sev.icon, 'diag-icon')}
                <span class="diag-main">
                    <span class="diag-code">${esc(sev.label)}[${esc(d.code)}]</span><span class="diag-cat">${esc(d.category_label)} · ${esc(d.title)}</span>
                    <span class="diag-msg">${esc(capitalize(d.message))}</span>
                </span>
                ${icon('i-chevron', 'diag-chevron')}
            </button>
            <div class="diag-body">${body || '<p class="muted">Sin detalles adicionales.</p>'}</div>
        </article>`;
    }

    const capitalize = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

    function renderKeywords(kw) {
        const card = $('#keyword-card');
        if (!kw || !kw.terms?.length) {
            card.classList.add('hidden');
            return;
        }
        card.classList.remove('hidden');
        $('#kw-ratio').textContent = `${kw.matched.length} de ${kw.terms.length}`;
        $('#kw-matched').innerHTML = kw.matched.length
            ? kw.matched.map((k) => `<span class="chip chip-ok">${esc(k)}</span>`).join('')
            : '<span class="muted">Ninguna coincidencia.</span>';
        $('#kw-missing').innerHTML = kw.missing.length
            ? kw.missing.map((k) => `<span class="chip chip-miss">${esc(k)}</span>`).join('')
            : '<span class="muted">Tienes todos los términos principales.</span>';
    }

    function renderStats(st, file) {
        if (!st) return;
        const langs = { es: 'Español', en: 'Inglés', desconocido: '—' };
        const rows = [
            ['Páginas', st.pages],
            ['Palabras', st.words?.toLocaleString('es-CL')],
            ['Idioma', langs[st.language] || st.language],
            ['Tamaño', `${st.size_kb} KB`],
            ['Letra del cuerpo', st.body_font_size ? `${st.body_font_size} pt` : '—'],
            ['Tipografías', (st.fonts || []).join(', ') || '—'],
            ['Secciones', (st.sections || []).join(', ') || 'ninguna reconocida'],
            ['Viñetas', st.bullets],
            ['Experiencia con fechas', st.experience_years != null ? `~${st.experience_years} años` : '—'],
            ['Generado con', st.producer || '—'],
        ];
        $('#stats').innerHTML = rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v ?? '—')}</dd>`).join('');
    }

    // ------------------------------------------------------------------
    // Acciones
    // ------------------------------------------------------------------
    $('#download-json').addEventListener('click', () => {
        if (!report) return;
        const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `${(report.file?.name || 'cv').replace(/\.pdf$/i, '')}_reporte.json`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });

    async function copyText(text) {
        if (navigator.clipboard && window.isSecureContext) {
            await navigator.clipboard.writeText(text);
            return;
        }
        // Respaldo para contextos sin Clipboard API (p. ej. acceso por IP en la red local)
        const ta = document.createElement('textarea');
        ta.value = text;
        ta.setAttribute('readonly', '');
        ta.style.position = 'fixed';
        ta.style.opacity = '0';
        document.body.appendChild(ta);
        ta.select();
        const ok = document.execCommand('copy');
        ta.remove();
        if (!ok) throw new Error('copy failed');
    }

    document.querySelectorAll('[data-copy-target]').forEach((btn) => btn.addEventListener('click', async () => {
        const label = btn.querySelector('span');
        const original = label.textContent;
        try {
            await copyText(document.getElementById(btn.dataset.copyTarget).textContent);
            label.textContent = '¡Copiado!';
        } catch {
            label.textContent = 'No se pudo copiar';
        }
        setTimeout(() => { label.textContent = original; }, 1600);
    }));

    $('#download-raw').addEventListener('click', () => {
        if (!report) return;
        const blob = new Blob([report.raw_output || ''], { type: 'text/plain;charset=utf-8' });
        const a = document.createElement('a');
        a.href = URL.createObjectURL(blob);
        a.download = `${(report.file?.name || 'cv').replace(/\.pdf$/i, '')}_valida_tu_cv.txt`;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    });

    // ------------------------------------------------------------------
    // Catálogo de reglas
    // ------------------------------------------------------------------
    fetch('/api/rules').then((r) => r.json()).then((data) => {
        data.rules.forEach((r) => { rules[r.code] = r; });
        $('#rules-catalog').innerHTML = data.categories.map((cat) => {
            const items = data.rules.filter((r) => r.category === cat.id);
            return `<div class="card rule-group">
                <h3>${esc(cat.label)} <span class="badge-muted">${items.length}</span></h3>
                ${items.map((r) => `<details class="rule-item">
                    <summary><span class="diag-code">${esc(r.code)}</span><span>${esc(r.title)}${r.needs_job ? ' <span class="badge-muted">requiere oferta</span>' : ''}</span></summary>
                    <p>${esc(r.explain)}</p>
                    <p class="rule-help">Cómo corregirlo: ${esc(r.help)}</p>
                </details>`).join('')}
            </div>`;
        }).join('');
        if (report) renderDiagnostics();
    }).catch(() => {
        $('#rules-catalog').innerHTML = '<p class="muted">No se pudo cargar el catálogo de reglas.</p>';
    });
})();
