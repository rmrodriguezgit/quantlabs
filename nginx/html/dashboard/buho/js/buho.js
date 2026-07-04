const apiBase = '/harness-api/v1';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));

let lastEvidence = [];
let conversations = [];
let activeConversationId = 'buho-local';
let transcript = [];
let responseCopies = [];

async function jsonFetch(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, {
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {'content-type': 'application/json', ...(options.headers || {})},
    ...options
  });
  const text = await response.text();
  let data = {};
  try { data = text ? JSON.parse(text) : {}; } catch (error) { throw new Error('Respuesta no JSON del servidor'); }
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function setText(id, text) {
  const node = $(id);
  if (node) node.textContent = text;
}

function setHtml(id, html) {
  const node = $(id);
  if (node) node.innerHTML = html;
}

function setStatus(text) {
  setText('topStatus', text);
}

function currentQuestion() {
  return ($('questionInput')?.value || '').trim() || 'Investiga un issue legal con evidencia recuperada y verifica citas.';
}

function openModal(id) {
  const modal = $(id);
  if (!modal) return;
  modal.classList.add('open');
  modal.setAttribute('aria-hidden', 'false');
}

function closeModals() {
  document.querySelectorAll('.modal.open').forEach(modal => {
    modal.classList.remove('open');
    modal.setAttribute('aria-hidden', 'true');
  });
}

function renderStats(stats = {}) {
  setText('docsMetric', stats.documents ?? '--');
  setText('chunksMetric', stats.chunks ?? '--');
  setText('chromaMetric', stats.chroma_count ?? '--');
  setText('ragStatus', `${stats.chroma_collection || 'buho_legal'} · ${stats.chroma_runtime ? 'Chroma activo' : 'JSONL fallback'}`);
  setHtml('ragStats', `
    <div class="metric"><span>Docs</span><strong>${esc(stats.documents ?? 0)}</strong></div>
    <div class="metric"><span>Chunks</span><strong>${esc(stats.chunks ?? 0)}</strong></div>
    <div class="metric"><span>Chroma</span><strong>${esc(stats.chroma_count ?? 0)}</strong></div>
  `);
}

async function refreshStats() {
  const data = await jsonFetch('/buho/stats');
  renderStats(data.output || data);
}

function addMessage(role, content) {
  const article = document.createElement('article');
  article.className = `message ${role}`;
  article.innerHTML = `
    <div class="avatar">${role === 'user' ? 'U' : 'B'}</div>
    <div class="message-body">${content}</div>
  `;
  const stream = $('chatStream');
  if (!stream) return;
  stream.appendChild(article);
  stream.scrollTop = stream.scrollHeight;
}

function renderConversationList() {
  const term = ($('chatSearch')?.value || '').toLowerCase().trim();
  const visible = term ? conversations.filter(item => String(item.title || '').toLowerCase().includes(term)) : conversations;
  setHtml('chatList', visible.map(item => `
    <div class="chat-row ${item.id === activeConversationId ? 'active' : ''}" data-id="${esc(item.id)}">
      <span class="chat-dot">B</span>
      <div class="chat-copy">
        <div class="chat-title" title="${esc(item.title)}">${esc(item.title)}</div>
        <small>${esc(item.messages)} mensaje${item.messages === 1 ? '' : 's'}</small>
      </div>
    </div>
  `).join('') || '<div class="empty">Sin casos todavía.</div>');
}

function newConversation() {
  activeConversationId = `buho-${Date.now()}`;
  transcript = [];
  conversations.unshift({id: activeConversationId, title: 'Nuevo caso BUHO', messages: 0});
  responseCopies = [];
  lastEvidence = [];
  setHtml('chatStream', `
    <article class="message assistant">
      <div class="avatar">B</div>
      <div class="message-body">
        <div class="markdown-view">
          <h2>BUHO Legal</h2>
          <p>Nuevo caso listo. Consulta el RAG legal privado, verifica citas o ejecuta un AI Loop.</p>
        </div>
      </div>
    </article>
  `);
  renderConversationList();
}

function remember(role, text) {
  transcript.push({role, text, created_at: new Date().toISOString()});
  let conv = conversations.find(item => item.id === activeConversationId);
  if (!conv) {
    conv = {id: activeConversationId, title: 'Caso BUHO', messages: 0};
    conversations.unshift(conv);
  }
  conv.messages = transcript.length;
  const firstUser = transcript.find(item => item.role === 'user')?.text;
  if (firstUser) conv.title = firstUser.length > 58 ? `${firstUser.slice(0, 57)}...` : firstUser;
  renderConversationList();
}

function markdownToHtml(markdown = '') {
  const lines = String(markdown || '').split('\n');
  let html = '', paragraph = [], list = [], ordered = false, table = [];
  const inline = text => esc(text)
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>');
  const flushParagraph = () => {
    if (!paragraph.length) return;
    html += `<p>${inline(paragraph.join(' '))}</p>`;
    paragraph = [];
  };
  const flushList = () => {
    if (!list.length) return;
    const tag = ordered ? 'ol' : 'ul';
    html += `<${tag}>${list.map(item => `<li>${inline(item)}</li>`).join('')}</${tag}>`;
    list = [];
    ordered = false;
  };
  const flushTable = () => {
    if (table.length < 2) { table = []; return; }
    const rows = table.filter(line => !/^\|\s*-+/.test(line));
    html += '<div class="md-table-wrap"><table class="md-table">';
    rows.forEach((line, index) => {
      const cells = line.replace(/^\||\|$/g, '').split('|').map(cell => cell.trim());
      html += `<tr>${cells.map(cell => index === 0 ? `<th>${inline(cell)}</th>` : `<td>${inline(cell)}</td>`).join('')}</tr>`;
    });
    html += '</table></div>';
    table = [];
  };
  lines.forEach(raw => {
    const line = raw.trim();
    if (line.startsWith('|')) { flushParagraph(); flushList(); table.push(line); return; }
    flushTable();
    if (!line) { flushParagraph(); flushList(); return; }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      flushParagraph(); flushList();
      const level = Math.min(4, heading[1].length + 1);
      html += `<h${level}>${inline(heading[2])}</h${level}>`;
      return;
    }
    const bullet = line.match(/^[-*]\s+(.+)$/);
    if (bullet) { flushParagraph(); if (ordered) flushList(); list.push(bullet[1]); return; }
    const number = line.match(/^\d+\.\s+(.+)$/);
    if (number) { flushParagraph(); if (list.length && !ordered) flushList(); ordered = true; list.push(number[1]); return; }
    paragraph.push(line);
  });
  flushTable(); flushParagraph(); flushList();
  return html || `<p>${esc(markdown)}</p>`;
}

function renderAssistant(result, answer, evidence) {
  const copyId = responseCopies.push(answer.response || '') - 1;
  return `
    <div class="markdown-view">
      <button class="bubble-copy-action" type="button" data-copy-response="${copyId}" title="Copiar respuesta">⧉</button>
      <h2>${esc(answer.summary || 'Respuesta BUHO')}</h2>
      <div class="answer-meta">
        <div class="evidence-count">Confianza: ${esc(answer.confidence || '--')}</div>
      </div>
      ${markdownToHtml(answer.response || '')}
      <div class="bridge-actions">
        <button type="button" data-open-evidence>Ver evidencia (${evidence.length})</button>
        <button type="button" data-open-citations>Verificar citas</button>
        <button type="button" data-start-loop-from-answer>AI Loop con esta consulta</button>
      </div>
    </div>
  `;
}

function renderEvidence(evidence = []) {
  setText('evidenceState', evidence.length ? `${evidence.length} fragmento(s) recuperado(s)` : 'Sin evidencia');
  setHtml('evidenceList', evidence.length ? evidence.map(item => `
    <article class="evidence-item">
      <small>${esc(item.citation || 'sin cita')} · score ${esc(item.score ?? '--')}</small>
      <strong>Autoridad ${esc(item.authority_level ?? 0)} · ${esc(item.status || 'n/d')}</strong>
      <p>${esc(item.preview || '')}</p>
    </article>
  `).join('') : '<div class="empty">Aún no hay evidencia de consulta.</div>');
}

async function askBuho(event) {
  event.preventDefault();
  const question = currentQuestion();
  const topK = Number($('topK')?.value || 8);
  const button = $('queryBtn');
  try {
    if (button) button.disabled = true;
    setStatus('Consultando RAG legal');
    addMessage('user', `<div class="user-text">${esc(question)}</div>`);
    remember('user', question);
    const data = await jsonFetch('/buho/query', {
      method: 'POST',
      body: JSON.stringify({question, top_k: topK})
    });
    const output = data.output || data;
    const answer = output.answer || {};
    lastEvidence = output.evidence || [];
    renderEvidence(lastEvidence);
    renderStats(output.stats || {});
    addMessage('assistant', renderAssistant(output, answer, lastEvidence));
    remember('assistant', answer.response || answer.summary || '');
    setStatus('Respuesta legal lista');
    if ($('questionInput')) $('questionInput').value = '';
  } catch (error) {
    setStatus(`Error: ${error.message}`);
    addMessage('assistant', `<div class="markdown-view"><h2>Error BUHO</h2><p>${esc(error.message)}</p></div>`);
  } finally {
    if (button) button.disabled = false;
  }
}

async function ingestPath() {
  const path = ($('ingestPathInput')?.value || '').trim();
  if (!path) return;
  try {
    setStatus('Ingestando documentos legales');
    const data = await jsonFetch('/buho/ingest', {
      method: 'POST',
      body: JSON.stringify({path, force: Boolean($('forceIngest')?.checked)})
    });
    const output = data.output || data;
    renderStats(output.stats || {});
    setHtml('ragStats', `
      <div class="metric"><span>Docs</span><strong>${esc(output.documents ?? 0)}</strong></div>
      <div class="metric"><span>Chunks</span><strong>${esc(output.chunks ?? 0)}</strong></div>
      <div class="metric"><span>Index</span><strong>${output.index?.ok ? 'OK' : 'JSONL'}</strong></div>
    `);
    setStatus('RAG BUHO actualizado');
  } catch (error) {
    setStatus(`Ingesta: ${error.message}`);
  }
}

async function verifyCitations() {
  const citations = ($('citationsInput')?.value || '').split('\n').map(line => line.trim()).filter(Boolean);
  try {
    const data = await jsonFetch('/buho/citations/verify', {
      method: 'POST',
      body: JSON.stringify({citations})
    });
    const output = data.output || data;
    setHtml('citationsResult', (output.results || []).map(row => `
      <article class="evidence-item">
        <small>${row.verified ? 'verificada' : 'no verificada'}</small>
        <strong>${esc(row.citation)}</strong>
        <p>Estado: ${esc(row.status || 'n/d')} · Autoridad: ${esc(row.authority_level ?? 0)}</p>
      </article>
    `).join('') || '<div class="empty">Sin citas para verificar.</div>');
  } catch (error) {
    setHtml('citationsResult', `<div class="empty">${esc(error.message)}</div>`);
  }
}

function defaultLoopGoal() {
  return `BUHO: analiza el siguiente asunto legal usando solo el RAG legal privado de BUHO. Verifica citas, separa issue, regla/evidencia, analisis, riesgos, limites y siguientes pasos. No sustituyas asesoria legal. Consulta: ${currentQuestion()}`;
}

async function startLoop() {
  const goal = ($('loopGoalInput')?.value || '').trim() || defaultLoopGoal();
  try {
    setHtml('loopState', '<div class="doc-item"><strong>Ejecutando loop BUHO...</strong><p>El job queda registrado en AI Loops.</p></div>');
    const data = await jsonFetch('/loops/runs', {
      method: 'POST',
      body: JSON.stringify({
        goal,
        agent: 'buho',
        workflow_id: 'security-review',
        component_id: 'buho',
        max_steps: Number($('loopStepsInput')?.value || 5),
        dry_run: Boolean($('loopDryRun')?.checked)
      })
    });
    const job = data.job || data.output || data;
    setHtml('loopState', `
      <div class="doc-item">
        <small>AI Loop iniciado</small>
        <strong>${esc(job.job_id || job.id || 'job')}</strong>
        <p>Abre el administrador completo para revisar evidencia y corridas.</p>
      </div>
      <a class="primary-action" href="/dashboard/harness/loops/" target="_blank" rel="noopener">Abrir AI Loops</a>
    `);
  } catch (error) {
    setHtml('loopState', `<div class="empty">${esc(error.message)}</div>`);
  }
}

function bindBridge() {
  document.querySelectorAll('[data-buho-bridge]').forEach(button => {
    button.addEventListener('click', () => {
      const action = button.dataset.buhoBridge;
      const question = currentQuestion();
      if (action === 'loop') {
        if ($('loopGoalInput')) $('loopGoalInput').value = defaultLoopGoal();
        openModal('loopsModal');
      } else if (action === 'ecc') {
        window.open(`/dashboard/ecc/?component=buho&workflow=security-review&target=${encodeURIComponent('BUHO Legal RAG')}&context=${encodeURIComponent(question)}`, '_blank', 'noopener');
      } else if (action === 'harness') {
        window.open(`/dashboard/harness/?agent=buho&mode=legal&prompt=${encodeURIComponent(`BUHO: ${question}`)}`, '_blank', 'noopener');
      }
    });
  });
}

function bindEvents() {
  $('queryForm')?.addEventListener('submit', askBuho);
  $('newConversation')?.addEventListener('click', newConversation);
  $('openEvidenceBtn')?.addEventListener('click', () => openModal('evidenceModal'));
  $('openAdminBtn')?.addEventListener('click', () => openModal('adminModal'));
  $('openCitationsBtn')?.addEventListener('click', () => openModal('citationsModal'));
  $('openLoopsBtn')?.addEventListener('click', () => { if ($('loopGoalInput')) $('loopGoalInput').value = defaultLoopGoal(); openModal('loopsModal'); });
  $('refreshStatsBtn')?.addEventListener('click', refreshStats);
  $('ingestPathBtn')?.addEventListener('click', ingestPath);
  $('verifyCitationsBtn')?.addEventListener('click', verifyCitations);
  $('startLoopBtn')?.addEventListener('click', startLoop);
  $('chatSearch')?.addEventListener('input', renderConversationList);
  document.addEventListener('click', event => {
    if (event.target.matches('[data-close-modal]')) closeModals();
    const copyBtn = event.target.closest('[data-copy-response]');
    if (copyBtn) navigator.clipboard?.writeText(responseCopies[Number(copyBtn.dataset.copyResponse)] || '');
    if (event.target.closest('[data-open-evidence]')) openModal('evidenceModal');
    if (event.target.closest('[data-open-citations]')) openModal('citationsModal');
    if (event.target.closest('[data-start-loop-from-answer]')) { if ($('loopGoalInput')) $('loopGoalInput').value = defaultLoopGoal(); openModal('loopsModal'); }
  });
  document.addEventListener('keydown', event => { if (event.key === 'Escape') closeModals(); });
  bindBridge();
}

(async function init() {
  conversations = [{id: activeConversationId, title: 'Caso BUHO', messages: 0}];
  renderConversationList();
  renderEvidence([]);
  bindEvents();
  try {
    await refreshStats();
    setStatus('RAG legal privado listo');
  } catch (error) {
    setStatus(`Stats: ${error.message}`);
  }
})();
