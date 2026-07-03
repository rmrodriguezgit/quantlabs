(function(){
  const $ = (id) => document.getElementById(id);
  const page = detectPage();
  const main = document.querySelector('main');
  if (!main || main.dataset.qlWorkbench === '2') return;
  main.dataset.qlWorkbench = '2';

  const config = pageConfig(page.key);
  const storageKey = `ql:shell:${page.key}`;
  const saved = readState();
  document.body.classList.add('ql-workbench-ready', 'ql-shell-v2', `ql-wb-${page.key}`);
  if (saved.leftCollapsed) document.body.classList.add('ql-left-collapsed');
  if (saved.rightPinned) document.body.classList.add('ql-right-pinned');
  if (saved.focusMode) document.body.classList.add('ql-focus-mode');

  const shell = document.createElement('section');
  shell.className = 'ql-command-shell';
  shell.innerHTML = `
    <div class="ql-command-main">
      <button class="ql-app-badge" type="button" data-ql-action="focus" title="Enfocar prompt">
        <span>${config.icon}</span>
        <strong>${config.shortTitle}</strong>
      </button>
      <div class="ql-status-bubbles" aria-label="Estado de cabina">
        ${config.bubbles.map(([label, value, tone]) => `<span class="ql-bubble ${tone || ''}" data-ql-bubble="${label}"><i></i>${label}: <strong>${value}</strong></span>`).join('')}
      </div>
    </div>
    <div class="ql-command-actions">
      <button class="ql-icon-command" type="button" data-ql-action="left" title="Ocultar o mostrar panel izquierdo">Panel izq.</button>
      <button class="ql-icon-command" type="button" data-ql-action="right" title="Abrir panel derecho">Panel der.</button>
      <button class="ql-icon-command" type="button" data-ql-action="templates" title="Plantillas y acciones">Comandos</button>
      <button class="ql-icon-command primary" type="button" data-ql-action="focus">Prompt</button>
    </div>
  `;
  main.insertBefore(shell, main.firstElementChild);

  const drawer = document.createElement('aside');
  drawer.className = 'ql-right-drawer';
  drawer.setAttribute('aria-hidden', 'true');
  drawer.innerHTML = `
    <div class="ql-drawer-head">
      <div>
        <p>Panel derecho</p>
        <h2>${config.title}</h2>
      </div>
      <button type="button" class="ql-round-btn" data-ql-action="right-close">x</button>
    </div>
    <div class="ql-drawer-section">
      <h3>Estado</h3>
      <div class="ql-drawer-bubbles">
        ${config.bubbles.map(([label, value, tone]) => `<span class="ql-bubble ${tone || ''}"><i></i>${label}: <strong>${value}</strong></span>`).join('')}
      </div>
    </div>
    <div class="ql-drawer-section">
      <h3>Atajos</h3>
      <div class="ql-drawer-actions">
        <button type="button" data-ql-action="templates">Plantillas</button>
        <button type="button" data-ql-action="copy">Copiar ultimo</button>
        <button type="button" data-ql-action="export">Exportar</button>
        <button type="button" data-ql-action="retry">Reintentar</button>
        <button type="button" data-ql-action="focus-mode">Modo foco</button>
      </div>
    </div>
    <div class="ql-drawer-section">
      <h3>Template maestro</h3>
      <p>${config.subtitle}</p>
    </div>
  `;
  document.body.appendChild(drawer);

  const modal = document.createElement('div');
  modal.className = 'ql-command-modal';
  modal.setAttribute('aria-hidden', 'true');
  modal.innerHTML = `
    <div class="ql-modal-backdrop" data-ql-action="modal-close"></div>
    <section class="ql-modal-card" role="dialog" aria-modal="true" aria-label="Comandos ${config.title}">
      <div class="ql-modal-head">
        <div>
          <p>Comandos</p>
          <h2>${config.title}</h2>
        </div>
        <button type="button" class="ql-round-btn" data-ql-action="modal-close">x</button>
      </div>
      <div class="ql-modal-body">
        <label class="ql-template-field">
          <small>Plantilla</small>
          <select id="qlPromptTemplate">
            ${config.templates.map((tpl, idx) => `<option value="${idx}">${tpl.label}</option>`).join('')}
          </select>
        </label>
        <div class="ql-template-preview" id="qlTemplatePreview"></div>
        <div class="ql-modal-actions">
          <button type="button" class="primary" data-ql-action="insert">Insertar plantilla</button>
          <button type="button" data-ql-action="copy">Copiar ultimo</button>
          <button type="button" data-ql-action="export">Exportar</button>
          <button type="button" data-ql-action="retry">Reintentar</button>
          <button type="button" data-ql-action="focus">Nuevo prompt</button>
        </div>
      </div>
    </section>
  `;
  document.body.appendChild(modal);

  document.addEventListener('click', handleAction);
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      closeModal();
      closeDrawer();
    }
    if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === 'k') {
      event.preventDefault();
      openModal();
    }
  });
  $('qlPromptTemplate')?.addEventListener('change', updateTemplatePreview);

  updateTemplatePreview();
  enhanceNativeControls();
  statusProbe(config);

  function detectPage(){
    const path = location.pathname;
    if (path.includes('/dashboard/harness/')) return { key: 'harness' };
    if (path.includes('/dashboard/ocean/')) return { key: 'ocean' };
    if (path.includes('/dashboard/documents/')) return { key: 'documents' };
    if (path.includes('/dashboard/escola/')) return { key: 'escola' };
    if (path.includes('/llm/')) return { key: 'llm' };
    return { key: 'model' };
  }

  function pageConfig(key){
    const baseTemplates = [
      { label: 'Diagnostico ejecutivo', text: 'Actua como auditor QuantLabs. Resume objetivo, datos disponibles, riesgos, supuestos, siguiente accion y evidencia necesaria.' },
      { label: 'Plan de accion', text: 'Convierte este caso en un plan operativo: pasos, responsables, endpoints/herramientas, criterios de exito, riesgos y rollback.' },
      { label: 'Respuesta con evidencia', text: 'Responde con: conclusion breve, evidencia usada, limites de confianza, acciones recomendadas y formato JSON de auditoria.' }
    ];
    const configs = {
      harness: {
        icon: 'AH',
        shortTitle: 'Harness',
        title: 'Agent Harness',
        subtitle: 'Conversaciones, agentes, RAG, artefactos, proyectos, retry/edit/copy y trazabilidad como template reusable.',
        status: ['/harness-api/v1/agents/status', '/harness-api/v1/agents/conversations'],
        bubbles: [['Agentes', 'Router', 'ok'], ['Memoria', 'RAG', 'info'], ['Artefactos', 'Panel', 'info']],
        templates: [
          { label: 'Finance agent', text: 'finance: analiza este caso como decision financiera. Incluye datos, riesgo, edge, sensibilidad, recomendaciones y JSON de auditoria.' },
          { label: 'Dexter research', text: 'dexter: investiga y sintetiza este problema. Devuelve hipotesis, evidencia, objeciones, fuentes internas necesarias y plan.' },
          { label: 'Validation', text: 'validation: revisa esta decision. Busca fallas, supuestos debiles, controles, pruebas y condiciones para aprobar o rechazar.' },
          ...baseTemplates
        ]
      },
      ocean: {
        icon: 'OC',
        shortTitle: 'OCEAN',
        title: 'OCEAN',
        subtitle: 'Cabina cognitiva con router y telemetria en modales, continuacion y timeout preventivo.',
        status: ['/harness-api/v1/ocean/health', '/harness-api/v1/ocean/models'],
        bubbles: [['Router', 'Auto', 'ok'], ['Agente', 'Cognitivo', 'info'], ['Salida', 'Continua', 'warn']],
        templates: [
          { label: 'Socratico', text: 'Usa el agente Socratico. Hazme preguntas progresivas para entender este problema antes de concluir: ' },
          { label: 'Critico', text: 'Usa el agente Critico. Refuta esta idea con evidencia, riesgos y contraejemplos: ' },
          { label: 'Investigador', text: 'Usa el agente Investigador. Estructura metodo, fuentes, hallazgos y sintesis accionable sobre: ' },
          ...baseTemplates
        ]
      },
      documents: {
        icon: 'DC',
        shortTitle: 'Docs',
        title: 'Document Intelligence',
        subtitle: 'Ingesta documental con extraccion, verificacion, handoff y salida exportable.',
        status: ['/harness-api/v1/agents/status'],
        bubbles: [['Entrada', 'Archivo', 'info'], ['Extraccion', 'Campos', 'ok'], ['Auditoria', 'Evidencia', 'warn']],
        templates: [
          { label: 'Contrato', text: 'Extrae partes, obligaciones, fechas, montos, penalizaciones, riesgos, clausulas criticas y pendientes de validacion.' },
          { label: 'Factura', text: 'Extrae RFC, cliente, proveedor, folio, fecha, subtotal, IVA, total, vencimiento, discrepancias y riesgos.' },
          { label: 'Resumen ejecutivo', text: 'Genera resumen ejecutivo, puntos verificables, banderas rojas, preguntas abiertas y JSON de campos clave.' },
          ...baseTemplates
        ]
      },
      escola: {
        icon: 'ES',
        shortTitle: 'ESCOLA',
        title: 'ESCOLA',
        subtitle: 'Chat RAG documental con admin y evidencia ocultos hasta que se necesiten.',
        status: ['/harness-api/v1/escola/status', '/harness-api/v1/agents/status'],
        bubbles: [['RAG', 'NoSQL', 'ok'], ['Evidencia', 'Modal', 'info'], ['Admin', 'Oculto', 'warn']],
        templates: [
          { label: 'Consulta normativa', text: 'Responde con base en documentos indexados. Cita evidencia, articulo/regla si existe, excepciones y pasos.' },
          { label: 'Caso estudiante', text: 'Analiza este caso: requisitos, restricciones, documentos aplicables, decision sugerida y evidencia.' },
          { label: 'Comparativo', text: 'Compara opciones o reglas encontradas en la base. Devuelve tabla, conclusion y fuentes.' },
          ...baseTemplates
        ]
      },
      llm: {
        icon: 'LLM',
        shortTitle: 'LLM',
        title: 'LLM Local',
        subtitle: 'Modelo local con controles de runtime fuera del camino y comandos compartidos.',
        status: ['/admin/llm-model', '/llm-api/v1/models'],
        bubbles: [['Runtime', 'Local', 'ok'], ['GPU', 'Panel', 'info'], ['Acciones', 'Retry', 'warn']],
        templates: [
          { label: 'Codigo seguro', text: 'Revisa este codigo. Prioriza bugs, riesgos, pruebas faltantes, regresiones y parche minimo.' },
          { label: 'Analista financiero', text: 'Analiza este escenario financiero con supuestos, sensibilidad, riesgos, decision recomendada y JSON.' },
          { label: 'Sintesis ejecutiva', text: 'Resume en cinco puntos: decision, evidencia, riesgo, costo de error y siguiente accion.' },
          ...baseTemplates
        ]
      },
      model: {
        icon: 'QL',
        shortTitle: 'Model',
        title: 'QuantLabs Model',
        subtitle: 'Workbench comun para chat, evidencia y operaciones.',
        status: [],
        bubbles: [['Modo', 'Unificado', 'ok'], ['UI', 'Limpia', 'info'], ['Paneles', 'Ocultos', 'warn']],
        templates: baseTemplates
      }
    };
    return configs[key] || configs.model;
  }

  function handleAction(event){
    const trigger = event.target.closest('[data-ql-action]');
    if (!trigger) return;
    const action = trigger.dataset.qlAction;
    if (action === 'left') return toggleLeft();
    if (action === 'right') return toggleDrawer();
    if (action === 'right-close') return closeDrawer();
    if (action === 'templates') return openModal();
    if (action === 'modal-close') return closeModal();
    if (action === 'insert') return insertTemplate(config);
    if (action === 'copy') return copyLatest();
    if (action === 'export') return exportTranscript(config.title);
    if (action === 'retry') return retryLast();
    if (action === 'focus') return focusPrompt(true);
    if (action === 'focus-mode') return toggleFocusMode();
  }

  function readState(){
    try { return JSON.parse(localStorage.getItem(storageKey) || '{}'); }
    catch (_err) { return {}; }
  }

  function saveState(patch){
    const next = { ...readState(), ...patch };
    localStorage.setItem(storageKey, JSON.stringify(next));
  }

  function toggleLeft(){
    const active = document.body.classList.toggle('ql-left-collapsed');
    saveState({ leftCollapsed: active });
  }

  function toggleDrawer(){
    const open = drawer.classList.toggle('open');
    drawer.setAttribute('aria-hidden', String(!open));
    document.body.classList.toggle('ql-right-open', open);
  }

  function closeDrawer(){
    drawer.classList.remove('open');
    drawer.setAttribute('aria-hidden', 'true');
    document.body.classList.remove('ql-right-open');
  }

  function toggleFocusMode(){
    const active = document.body.classList.toggle('ql-focus-mode');
    saveState({ focusMode: active });
    toast(active ? 'Modo foco activado.' : 'Modo foco desactivado.');
  }

  function openModal(){
    modal.classList.add('open');
    modal.setAttribute('aria-hidden', 'false');
    updateTemplatePreview();
  }

  function closeModal(){
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  }

  function updateTemplatePreview(){
    const select = $('qlPromptTemplate');
    const preview = $('qlTemplatePreview');
    if (!preview || !select) return;
    const tpl = config.templates[Number(select.value || 0)] || config.templates[0];
    preview.textContent = tpl.text;
  }

  function promptEl(){
    return $('prompt') || $('promptInput') || $('questionInput') || $('extractionPrompt') || document.querySelector('textarea');
  }

  function submitEl(){
    return $('chatForm') || $('promptForm') || $('queryForm') || document.querySelector('form');
  }

  function streamText(){
    const selectors = ['#messages', '#chatLog', '#messageStream', '#chatStream', '#summaryBox', '#structuredOutput', '#resultBox', '.chat-window'];
    return selectors.map((s) => document.querySelector(s)?.innerText || '').filter(Boolean).join('\n\n').trim();
  }

  function latestUserText(){
    const target = promptEl();
    const stored = sessionStorage.getItem(`ql:last-prompt:${page.key}`) || '';
    return target?.value?.trim() || stored;
  }

  function insertTemplate(config){
    const select = $('qlPromptTemplate');
    const tpl = config.templates[Number(select?.value || 0)] || config.templates[0];
    const target = promptEl();
    if (!target) return toast('No encontre el campo de prompt en esta pantalla.');
    const prefix = target.value.trim() ? `${target.value.trim()}\n\n` : '';
    target.value = `${prefix}${tpl.text}`;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    target.focus();
    closeModal();
    toast('Plantilla insertada.');
  }

  function focusPrompt(clear){
    const target = promptEl();
    if (!target) return toast('No encontre el campo de prompt.');
    if (clear && target.value && confirm('Limpiar el prompt actual?')) {
      target.value = '';
      target.dispatchEvent(new Event('input', { bubbles: true }));
    }
    target.focus();
  }

  async function copyLatest(){
    const text = streamText() || latestUserText();
    if (!text) return toast('No hay contenido para copiar.');
    await copy(text);
    toast('Contenido copiado.');
  }

  async function exportTranscript(title){
    const payload = [
      `# ${title}`,
      '',
      `URL: ${location.href}`,
      `Fecha: ${new Date().toISOString()}`,
      '',
      streamText() || '(sin transcript visible)'
    ].join('\n');
    await copy(payload);
    download(`${title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}-transcript.md`, payload, 'text/markdown');
    toast('Transcript exportado y copiado.');
  }

  function retryLast(){
    const nativeRetry = document.querySelector('.retry-message, #retryBtn, [data-action="retry"]');
    if (nativeRetry && !nativeRetry.disabled) {
      nativeRetry.click();
      return toast('Reintentando con control nativo.');
    }
    const text = latestUserText();
    const target = promptEl();
    if (!text || !target) return toast('No encontre ultimo prompt para reintentar.');
    target.value = text;
    target.dispatchEvent(new Event('input', { bubbles: true }));
    const form = submitEl();
    if (form && form.requestSubmit) form.requestSubmit();
    else form?.dispatchEvent(new Event('submit', { bubbles: true, cancelable: true }));
    toast('Prompt reenviado.');
  }

  function enhanceNativeControls(){
    document.addEventListener('submit', () => {
      const value = promptEl()?.value?.trim();
      if (value) sessionStorage.setItem(`ql:last-prompt:${page.key}`, value);
    }, true);
    document.addEventListener('click', (event) => {
      const button = event.target.closest('button, a');
      if (!button) return;
      const txt = (button.textContent || button.title || '').trim();
      if (/copiar|copy|⧉/i.test(txt)) setTimeout(() => toast('Copiado.'), 80);
    });
  }

  async function statusProbe(config){
    if (!config.status.length) return;
    const results = await Promise.all(config.status.map(async (url) => {
      try {
        const res = await fetch(url, { credentials: 'same-origin', cache: 'no-store' });
        return res.ok ? 'online' : `HTTP ${res.status}`;
      } catch (_err) {
        return 'sin acceso';
      }
    }));
    const value = results.includes('online') ? 'Online' : results.join(' / ');
    document.querySelectorAll('[data-ql-bubble="Artefactos"], [data-ql-bubble="Salida"], [data-ql-bubble="Auditoria"], [data-ql-bubble="Admin"], [data-ql-bubble="Acciones"], [data-ql-bubble="Paneles"]').forEach((node) => {
      const strong = node.querySelector('strong');
      if (strong) strong.textContent = value;
      node.classList.toggle('ok', value === 'Online');
      node.classList.toggle('warn', value !== 'Online');
    });
  }

  async function copy(text){
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text);
      return;
    }
    const area = document.createElement('textarea');
    area.value = text;
    area.style.position = 'fixed';
    area.style.opacity = '0';
    document.body.appendChild(area);
    area.select();
    document.execCommand('copy');
    area.remove();
  }

  function download(name, text, type){
    const blob = new Blob([text], { type });
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = name;
    document.body.appendChild(link);
    link.click();
    setTimeout(() => {
      URL.revokeObjectURL(link.href);
      link.remove();
    }, 500);
  }

  function toast(message){
    let node = document.querySelector('.ql-workbench-toast');
    if (!node) {
      node = document.createElement('div');
      node.className = 'ql-workbench-toast';
      document.body.appendChild(node);
    }
    node.textContent = message;
    node.classList.add('show');
    clearTimeout(node._timer);
    node._timer = setTimeout(() => node.classList.remove('show'), 1800);
  }
})();
