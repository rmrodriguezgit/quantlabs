const apiBase = '/harness-api/v1';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));

let workflows = [];
let components = [];
let lastSessionId = '';

async function api(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, {
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {'content-type': 'application/json', ...(options.headers || {})},
    ...options,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.detail || data.error || `HTTP ${response.status}`);
  return data;
}

function setRunState(text) {
  if ($('eccRunState')) $('eccRunState').textContent = text;
}

function renderCatalog() {
  const workflowSelect = $('eccWorkflow');
  if (workflowSelect) workflowSelect.innerHTML = workflows.map(item => (
    `<option value="${esc(item.id)}">${esc(item.title)} · ${esc(item.category)}</option>`
  )).join('');
  const componentSelect = $('eccComponent');
  if (componentSelect) componentSelect.innerHTML = components.map(item => (
    `<option value="${esc(item.id)}">${esc(item.title)}</option>`
  )).join('');
}

function selectedWorkflow() {
  const id = $('eccWorkflow')?.value;
  return workflows.find(item => item.id === id);
}

function selectedComponent() {
  const id = $('eccComponent')?.value;
  return components.find(item => item.id === id);
}

function renderResult(component, workflow, response, sessionId, metadata = {}) {
  const title = $('eccResultTitle');
  const meta = $('eccResultMeta');
  const output = $('eccResult');
  const link = $('eccHarnessLink');
  if (title) title.textContent = component && workflow ? `${component.title} · ${workflow.title}` : 'Resultado ECC';
  if (meta) {
    const agent = metadata.effective_agent ? ` · agente ${metadata.effective_agent}` : '';
    const guardrail = metadata.ecc_guardrail_sanitized ? ' · guardrail aplicado' : '';
    meta.textContent = component ? `Centro: Harness · Componente: ${component.title}${agent}${guardrail}` : 'Centro: Harness';
  }
  if (output) {
    output.classList.remove('empty');
    output.textContent = response || 'Sin respuesta generada.';
  }
  if (link && sessionId) {
    link.href = `/dashboard/harness/?session_id=${encodeURIComponent(sessionId)}`;
    link.classList.remove('hidden');
  }
}

async function loadCatalog() {
  const data = await api('/ecc/catalog');
  workflows = data.workflows || [];
  components = data.components || [];
  renderCatalog();
  preloadFromUrl();
}

async function runWorkflow(event) {
  event.preventDefault();
  const workflow = selectedWorkflow();
  const component = selectedComponent();
  if (!workflow) return;
  if (!component) return;
  const target = ($('eccTarget')?.value || '').trim();
  const context = ($('eccContext')?.value || '').trim();
  try {
    $('eccRunBtn').disabled = true;
    setRunState('Ejecutando');
    const data = await api('/ecc/run', {
      method: 'POST',
      body: JSON.stringify({
        workflow_id: workflow.id,
        component_id: component.id,
        target,
        context,
        session_id: lastSessionId || undefined,
      }),
    });
    const result = data.result || {};
    lastSessionId = result.session_id || lastSessionId;
    renderResult(data.component || component, data.workflow || workflow, result.response, lastSessionId, result.metadata || {});
    setRunState('Completado');
  } catch (error) {
    setRunState('Error');
    const output = $('eccResult');
    if (output) {
      output.classList.remove('empty');
      output.textContent = `Error: ${error.message}`;
    }
  } finally {
    $('eccRunBtn').disabled = false;
  }
}

function bind() {
  $('eccRunForm')?.addEventListener('submit', runWorkflow);
}

function preloadFromUrl() {
  const params = new URLSearchParams(window.location.search);
  const component = params.get('component');
  const workflow = params.get('workflow');
  const target = params.get('target');
  const context = params.get('context');
  if (component && $('eccComponent') && components.some(item => item.id === component)) $('eccComponent').value = component;
  if (workflow && $('eccWorkflow') && workflows.some(item => item.id === workflow)) $('eccWorkflow').value = workflow;
  if (target && $('eccTarget')) $('eccTarget').value = target;
  if (context && $('eccContext')) $('eccContext').value = context;
}

bind();
loadCatalog().catch(error => {
  setRunState('Sin catalogo');
  const output = $('eccResult');
  if (output) output.textContent = `No fue posible cargar ECC: ${error.message}`;
});
