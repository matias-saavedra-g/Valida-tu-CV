// main.js - Client-side logic for Valida tu CV

document.addEventListener('DOMContentLoaded', () => {
    // DOM Elements
    const form = document.getElementById('analyze-form');
    const dropzone = document.getElementById('dropzone');
    const resumeInput = document.getElementById('resume-input');
    const fileInfo = document.getElementById('file-info');
    const fileNameSpan = document.getElementById('file-name');
    const removeFileBtn = document.getElementById('remove-file-btn');
    const dropzonePrompt = document.querySelector('.dropzone-prompt');
    
    const jobTextarea = document.getElementById('job-text');
    const charCountSpan = document.getElementById('char-count');
    
    const submitBtn = document.getElementById('submit-btn');
    const btnText = submitBtn.querySelector('.btn-text');
    const btnIcon = submitBtn.querySelector('i');
    const btnLoader = submitBtn.querySelector('.loader');

    // State panels
    const emptyState = document.getElementById('empty-state');
    const loadingState = document.getElementById('loading-state');
    const resultsState = document.getElementById('results-state');
    
    // Result details elements
    const scorePercentage = document.getElementById('score-percentage');
    const scoreCircleProgress = document.getElementById('score-circle-progress');
    const verdictText = document.getElementById('verdict-text');
    const verdictDesc = document.getElementById('verdict-desc');
    const summaryPassCount = document.getElementById('summary-pass-count');
    const summaryWarnCount = document.getElementById('summary-warn-count');
    const summaryFailCount = document.getElementById('summary-fail-count');
    
    // Filters & list
    const filterTabs = document.querySelectorAll('.filter-tab');
    const checksList = document.getElementById('checks-list');
    
    const countAllSpan = document.getElementById('count-all');
    const countFailSpan = document.getElementById('count-fail');
    const countWarnSpan = document.getElementById('count-warn');
    const countPassSpan = document.getElementById('count-pass');
    
    // Keywords elements
    const keywordCard = document.getElementById('keyword-card');
    const kwMatchedContainer = document.getElementById('kw-matched-container');
    const kwMissingContainer = document.getElementById('kw-missing-container');

    // Active checks data
    let checksData = [];
    let currentFilter = 'all';

    // Circle circumference (2 * PI * r) where r = 54
    const CIRCUMFERENCE = 339.29;
    scoreCircleProgress.style.strokeDasharray = CIRCUMFERENCE;
    scoreCircleProgress.style.strokeDashoffset = CIRCUMFERENCE;

    /* ==========================================================================
       1. File Upload and Drag & Drop Handlers
       ========================================================================== */

    // Dragover effect
    ['dragenter', 'dragover'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.add('dragover');
        }, false);
    });

    ['dragleave', 'drop'].forEach(eventName => {
        dropzone.addEventListener(eventName, (e) => {
            e.preventDefault();
            e.stopPropagation();
            dropzone.classList.remove('dragover');
        }, false);
    });

    // Drop file handler
    dropzone.addEventListener('drop', (e) => {
        const dt = e.dataTransfer;
        const files = dt.files;
        if (files.length > 0) {
            handleSelectedFile(files[0]);
        }
    });

    // File input change handler
    resumeInput.addEventListener('change', (e) => {
        if (e.target.files.length > 0) {
            handleSelectedFile(e.target.files[0]);
        }
    });

    // Process select file
    function handleSelectedFile(file) {
        if (file.type !== 'application/pdf' && !file.name.endsWith('.pdf')) {
            alert('Por favor, selecciona un archivo PDF válido.');
            resetFileInput();
            return;
        }

        fileNameSpan.textContent = file.name;
        dropzonePrompt.classList.add('hidden');
        fileInfo.classList.remove('hidden');
        
        // Put the file into input in case it was a drag-drop
        const container = new DataTransfer();
        container.items.add(file);
        resumeInput.files = container.files;
    }

    // Remove file handler
    removeFileBtn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        resetFileInput();
    });

    function resetFileInput() {
        resumeInput.value = '';
        fileInfo.classList.add('hidden');
        dropzonePrompt.classList.remove('hidden');
    }

    /* ==========================================================================
       2. Textarea Character Count
       ========================================================================== */
    jobTextarea.addEventListener('input', () => {
        charCountSpan.textContent = jobTextarea.value.length;
    });

    /* ==========================================================================
       3. Form Submission (API Call)
       ========================================================================== */
    form.addEventListener('submit', async (e) => {
        e.preventDefault();

        if (!resumeInput.files || resumeInput.files.length === 0) {
            alert('Por favor, sube tu currículum en PDF.');
            return;
        }

        const formData = new FormData(form);
        
        // Show Loading State
        toggleUIState('loading');

        try {
            const response = await fetch('/api/analyze', {
                method: 'POST',
                body: formData
            });

            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.error || 'Ocurrió un error al procesar el archivo.');
            }

            const data = await response.json();
            
            // Store and render results
            checksData = data.checks || [];
            renderResults(data);
            toggleUIState('results');

        } catch (error) {
            console.error('Error durante el análisis:', error);
            alert(error.message);
            toggleUIState('empty');
        }
    });

    // Helper to toggle between panels
    function toggleUIState(state) {
        emptyState.classList.add('hidden');
        loadingState.classList.add('hidden');
        resultsState.classList.add('hidden');
        
        // Enable/disable form fields during load
        const inputs = form.querySelectorAll('input, textarea, button');
        
        if (state === 'empty') {
            emptyState.classList.remove('hidden');
            inputs.forEach(el => el.removeAttribute('disabled'));
            setButtonLoading(false);
        } else if (state === 'loading') {
            loadingState.classList.remove('hidden');
            inputs.forEach(el => el.setAttribute('disabled', 'true'));
            setButtonLoading(true);
            
            // Cycle loading messages for a premium feel
            animateLoadingText();
        } else if (state === 'results') {
            resultsState.classList.remove('hidden');
            inputs.forEach(el => el.removeAttribute('disabled'));
            setButtonLoading(false);
        }
    }

    function setButtonLoading(isLoading) {
        if (isLoading) {
            btnText.textContent = 'Analizando...';
            btnIcon.classList.add('hidden');
            btnLoader.classList.remove('hidden');
            submitBtn.setAttribute('disabled', 'true');
        } else {
            btnText.textContent = 'Iniciar Diagnóstico';
            btnIcon.classList.remove('hidden');
            btnLoader.classList.add('hidden');
            submitBtn.removeAttribute('disabled');
        }
    }

    // Cycle descriptive messages
    let loadMsgInterval;
    function animateLoadingText() {
        const messages = [
            "Extrayendo texto de la estructura del PDF...",
            "Comprobando Notepad Test (extraibilidad completa)...",
            "Analizando la geometría en búsqueda de columnas paralelas...",
            "Verificando el posicionamiento de los datos de contacto...",
            "Analizando títulos de sección estándar y verbos de acción...",
            "Buscando indicadores numéricos de logros y métricas...",
            "Ejecutando matching de palabras clave contra la oferta..."
        ];
        
        const loadingText = document.getElementById('loading-text');
        let index = 0;
        loadingText.textContent = messages[0];
        
        clearInterval(loadMsgInterval);
        loadMsgInterval = setInterval(() => {
            index = (index + 1) % messages.length;
            loadingText.style.opacity = '0.3';
            setTimeout(() => {
                loadingText.textContent = messages[index];
                loadingText.style.opacity = '1';
            }, 300);
        }, 2200);
    }

    /* ==========================================================================
       4. Render Results
       ========================================================================== */
    function renderResults(data) {
        clearInterval(loadMsgInterval);
        
        // Extract stats
        const [earned, total] = data.score;
        const percentage = Math.round((earned / total) * 100);
        
        // 1. Animate circular progress
        animateScoreCircle(percentage);
        
        // 2. Verdict text and background accents
        updateVerdict(percentage);
        
        // 3. Count categories
        let countPass = 0;
        let countWarn = 0;
        let countFail = 0;
        
        checksData.forEach(c => {
            if (c.status === 'PASS') countPass++;
            else if (c.status === 'WARN') countWarn++;
            else if (c.status === 'FAIL') countFail++;
        });
        
        summaryPassCount.textContent = countPass;
        summaryWarnCount.textContent = countWarn;
        summaryFailCount.textContent = countFail;
        
        countAllSpan.textContent = checksData.length;
        countPassSpan.textContent = countPass;
        countWarnSpan.textContent = countWarn;
        countFailSpan.textContent = countFail;
        
        // 4. Render lists
        filterAndRenderChecks();
        
        // 5. Keyword analysis
        if (data.keywords) {
            keywordCard.classList.remove('hidden');
            renderKeywords(data.keywords);
        } else {
            keywordCard.classList.add('hidden');
        }
    }

    function animateScoreCircle(percentage) {
        scorePercentage.textContent = '0%';
        scoreCircleProgress.className.baseVal = 'circle-progress'; // reset colors
        
        // Add color class
        if (percentage >= 85) {
            scoreCircleProgress.classList.add('pass-color');
        } else if (percentage >= 60) {
            scoreCircleProgress.classList.add('warn-color');
        } else {
            scoreCircleProgress.classList.add('fail-color');
        }

        // Animate stroke offset
        const offset = CIRCUMFERENCE - (percentage / 100 * CIRCUMFERENCE);
        
        // Trigger reflow to restart animation
        scoreCircleProgress.style.strokeDashoffset = CIRCUMFERENCE;
        
        setTimeout(() => {
            scoreCircleProgress.style.strokeDashoffset = offset;
            
            // Count up number animation
            let current = 0;
            const duration = 1000; // 1s
            const interval = 20; // 20ms steps
            const step = (percentage / (duration / interval));
            
            const timer = setInterval(() => {
                current += step;
                if (current >= percentage) {
                    scorePercentage.textContent = `${percentage}%`;
                    clearInterval(timer);
                } else {
                    scorePercentage.textContent = `${Math.round(current)}%`;
                }
            }, interval);
        }, 100);
    }

    function updateVerdict(percentage) {
        if (percentage >= 85) {
            verdictText.textContent = "Buen nivel de compatibilidad";
            verdictDesc.textContent = "¡Excelente! Tu currículum tiene una estructura limpia y optimizada para la lectura de cualquier ATS en el mercado chileno.";
        } else if (percentage >= 60) {
            verdictText.textContent = "Compatibilidad parcial";
            verdictDesc.textContent = "Se detectaron algunas alertas importantes. Te recomendamos corregir los elementos marcados como Críticos y Advertencias para evitar desórdenes de lectura.";
        } else {
            verdictText.textContent = "Alto riesgo de descarte automático";
            verdictDesc.textContent = "Tu CV presenta problemas críticos de estructuración. Los ATS chilenos podrían ver tu documento vacío, ilegible o desordenado. Corrige los elementos críticos antes de postular.";
        }
    }

    /* ==========================================================================
       5. Filters and Check Accordions
       ========================================================================== */
    filterTabs.forEach(tab => {
        tab.addEventListener('click', () => {
            filterTabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            
            currentFilter = tab.getAttribute('data-filter');
            filterAndRenderChecks();
        });
    });

    function filterAndRenderChecks() {
        checksList.innerHTML = '';
        
        const filteredChecks = checksData.filter(c => {
            if (currentFilter === 'all') return true;
            return c.status === currentFilter;
        });

        if (filteredChecks.length === 0) {
            checksList.innerHTML = `
                <div class="card" style="text-align: center; padding: 20px; color: var(--color-text-muted);">
                    No hay comprobaciones en esta categoría.
                </div>
            `;
            return;
        }

        filteredChecks.forEach(check => {
            const card = document.createElement('div');
            card.className = `check-card status-${check.status.toLowerCase()}`;
            
            // Define icon and status label
            let statusIconHtml = '';
            let statusLabel = '';
            let recommendationIcon = '<i class="fa-solid fa-circle-info recommendation-icon"></i>';
            
            if (check.status === 'PASS') {
                statusIconHtml = '<i class="fa-solid fa-circle-check check-status-icon"></i>';
                statusLabel = 'Aprobado';
                recommendationIcon = '<i class="fa-solid fa-square-check recommendation-icon"></i>';
            } else if (check.status === 'WARN') {
                statusIconHtml = '<i class="fa-solid fa-circle-exclamation check-status-icon"></i>';
                statusLabel = 'Advertencia';
                recommendationIcon = '<i class="fa-solid fa-triangle-exclamation recommendation-icon"></i>';
            } else if (check.status === 'FAIL') {
                statusIconHtml = '<i class="fa-solid fa-circle-xmark check-status-icon"></i>';
                statusLabel = 'Crítico';
                recommendationIcon = '<i class="fa-solid fa-circle-xmark recommendation-icon"></i>';
            }
            
            // Build card html structure
            card.innerHTML = `
                <div class="check-header">
                    <div class="check-header-left">
                        ${statusIconHtml}
                        <div class="check-title-group">
                            <span class="check-name">${escapeHtml(check.name)}</span>
                            <span class="check-badge">${statusLabel}</span>
                        </div>
                    </div>
                    <i class="fa-solid fa-chevron-down check-chevron"></i>
                </div>
                <div class="check-body">
                    <div class="check-content">
                        <p class="check-detail-text">${escapeHtml(check.detail)}</p>
                        <div class="check-recommendation">
                            ${recommendationIcon}
                            <div>
                                <strong>Recomendación técnica:</strong> 
                                <span>${getRecommendationText(check.name, check.status)}</span>
                            </div>
                        </div>
                    </div>
                </div>
            `;

            // Accordion click event
            const header = card.querySelector('.check-header');
            const body = card.querySelector('.check-body');
            
            header.addEventListener('click', () => {
                const isExpanded = card.classList.contains('expanded');
                
                // Collapse all other expanded check cards for cleaner look
                document.querySelectorAll('.check-card.expanded').forEach(otherCard => {
                    if (otherCard !== card) {
                        otherCard.classList.remove('expanded');
                        otherCard.querySelector('.check-body').style.maxHeight = '0px';
                    }
                });
                
                if (isExpanded) {
                    card.classList.remove('expanded');
                    body.style.maxHeight = '0px';
                } else {
                    card.classList.add('expanded');
                    body.style.maxHeight = body.scrollHeight + 'px';
                }
            });

            checksList.appendChild(card);
        });
    }

    // Map recommendation text to enhance the analysis detail
    function getRecommendationText(checkName, status) {
        if (status === 'PASS') {
            return "Este aspecto cumple plenamente con los estándares. No es necesario realizar cambios.";
        }
        
        const recommendations = {
            "Extraibilidad de texto (Notepad/Highlight Test)": 
                "Exporta tu CV directamente desde Microsoft Word o Google Docs utilizando 'Guardar como PDF' o 'Exportar'. NUNCA uses Canva si exportas como imagen, ni escanees tu currículum físico.",
            "Diseño en columnas / tablas": 
                "Reestructura tu CV en un diseño de una sola columna fluida. Evita tablas, cajas de texto flotantes, gráficos y paneles laterales dobles.",
            "Riesgo de encabezado/pie de página": 
                "Mueve tus datos de contacto principales (email, teléfono, LinkedIn) al inicio del cuerpo del CV. Los ATS de reclutamiento (Buk) pueden ignorar por completo las áreas superiores o inferiores reservadas para headers/footers.",
            "Datos de contacto": 
                "Asegúrate de colocar tu correo, teléfono celular con formato +56 9 XXXX XXXX, y el enlace limpio de tu perfil de LinkedIn. Si postulas a empresas tradicionales, agregar tu RUT facilita su búsqueda interna.",
            "Títulos de sección estándar": 
                "Usa nombres simples en español como 'Experiencia Laboral', 'Formación Académica' o 'Educación', y 'Habilidades' o 'Herramientas'. Evita títulos creativos como 'Mi viaje' o 'Mis fortalezas'.",
            "Cuantificación de logros": 
                "Añade números, porcentajes o montos a tus logros. Transforma 'Desarrollo de proyectos' en 'Lideré 3 proyectos de ingeniería de climatización, reduciendo costos de material en un 15%'.",
            "Verbos de acción": 
                "Reemplaza expresiones pasivas como 'Responsable de' o 'Encargado de' por verbos de acción fuertes en primera persona singular o infinitivo (por ejemplo: 'Diseñé', 'Automaticé', 'Optimicé').",
            "Nombre y formato de archivo": 
                "Renombra tu archivo usando el formato estandarizado 'Nombre_Apellido_CV.pdf' (ej: Matias_Saavedra_CV.pdf). Evita agregar palabras como 'final', 'borrador', 'v3' o caracteres especiales.",
            "Extensión del CV": 
                "Para la mayoría de postulaciones en Chile, mantén tu currículum en un rango de 1 a 2 páginas. Si tienes menos de 5 años de experiencia, 1 página es el óptimo.",
            "Coincidencia de palabras clave vs. oferta": 
                "Revisa las palabras clave marcadas como faltantes. Incorpora los conceptos y tecnologías relevantes de manera natural en las descripciones de tu experiencia y sección de habilidades."
        };

        return recommendations[checkName] || "Revisa la redacción de este apartado y adáptalo a una estructura clásica y limpia de texto plano.";
    }

    // Render keyword tags
    function renderKeywords(keywords) {
        kwMatchedContainer.innerHTML = '';
        kwMissingContainer.innerHTML = '';
        
        if (keywords.matched && keywords.matched.length > 0) {
            keywords.matched.forEach(kw => {
                const tag = document.createElement('span');
                tag.className = 'kw-tag matched';
                tag.textContent = kw;
                kwMatchedContainer.appendChild(tag);
            });
        } else {
            kwMatchedContainer.innerHTML = '<span style="font-size:12px; color:var(--color-text-muted);">Ninguna coincidencia detectada.</span>';
        }
        
        if (keywords.missing && keywords.missing.length > 0) {
            keywords.missing.forEach(kw => {
                const tag = document.createElement('span');
                tag.className = 'kw-tag missing';
                tag.textContent = kw;
                kwMissingContainer.appendChild(tag);
            });
        } else {
            kwMissingContainer.innerHTML = '<span style="font-size:12px; color:var(--color-text-muted);">¡Excelente! Tienes todas las palabras clave relevantes.</span>';
        }
    }

    // Helper to escape HTML tags to prevent XSS and breaks
    function escapeHtml(text) {
        if (!text) return '';
        return text
            .toString()
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }
});
