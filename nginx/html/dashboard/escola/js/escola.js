const apiBase = '/harness-api/v1';
const $ = id => document.getElementById(id);
const esc = value => String(value ?? '').replace(/[&<>"']/g, m => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const setText = (id, text) => {
  const node = $(id);
  if (node) node.textContent = text;
};
const setHtml = (id, html) => {
  const node = $(id);
  if (node) node.innerHTML = html;
};
const on = (id, event, handler) => {
  const node = $(id);
  if (node) node.addEventListener(event, handler);
};
const short = (value, n = 90) => {
  const text = String(value ?? '');
  return text.length > n ? `${text.slice(0, n - 1)}...` : text;
};

let selectedFile = null;
let lastEvidence = [];
let responseCopies = [];
let conversations = [];
let currentSessionId = 'default';
let lastMemory = {};

async function jsonFetch(path, options = {}) {
  const response = await fetch(`${apiBase}${path}`, {
    credentials: 'same-origin',
    cache: 'no-store',
    headers: {'content-type': 'application/json', ...(options.headers || {})},
    ...options
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

async function uploadFile(file) {
  const body = new FormData();
  body.append('file', file);
  body.append('scope', 'escola');
  const response = await fetch(`${apiBase}/files`, {
    method: 'POST',
    credentials: 'same-origin',
    body
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data.file;
}

async function api(path, options = {}) {
  return jsonFetch(path, options);
}

function setStatus(text) {
  setText('topStatus', text);
}

function currentQuestion() {
  return ($('questionInput')?.value || '').trim() || 'Analiza una materia y genera integración curricular con evidencia documental e inferencia pedagogica separadas.';
}

function openHarness(mode, prompt) {
  window.open(`/dashboard/harness/?mode=${encodeURIComponent(mode)}&prompt=${encodeURIComponent(prompt)}`, '_blank', 'noopener');
}

function openEcc(component, workflow, target, context) {
  window.open(`/dashboard/ecc/?component=${encodeURIComponent(component)}&workflow=${encodeURIComponent(workflow)}&target=${encodeURIComponent(target)}&context=${encodeURIComponent(context)}`, '_blank', 'noopener');
}

function bindComponentBridge() {
  document.querySelectorAll('[data-escola-bridge]').forEach(button => {
    button.addEventListener('click', () => {
      const action = button.dataset.escolaBridge;
      const question = currentQuestion();
      if (action === 'ocean') {
        window.open(`/dashboard/ocean/?prompt=${encodeURIComponent(`Usa OCEAN como capa cognitiva para profundizar esta consulta ESCOLA: ${question}`)}`, '_blank', 'noopener');
      } else if (action === 'ecc') {
        openEcc('escola', 'agentic-engineering', 'ESCOLA curricular con integración de semestre', question);
      } else if (action === 'harness') {
        openHarness('academic', `Trabaja en dominio ESCOLA. Separa evidencia documental de inferencia pedagogica. Solicitud: ${question}`);
      }
    });
  });
}

function parseTags() {
  return ($('tagsInput')?.value || '').split(',').map(x => x.trim()).filter(Boolean);
}

function renderStats(stats = {}) {
  setText('docsMetric', stats.documents ?? '--');
  setText('chunksMetric', stats.chunks ?? '--');
  if (stats.database) renderDatabase(stats.database);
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

function renderDocuments(payload) {
  const output = payload.output || payload;
  const docs = output.documents || [];
  renderStats(output.stats || {});
  setHtml('documentsList', docs.length ? docs.slice(0, 10).map(doc => `
    <div class="doc-item">
      <small>${esc(doc.extension || 'doc')}</small>
      <strong title="${esc(doc.filename)}">${esc(doc.filename)}</strong>
      <p>${esc(doc.chunks)} chunks · ${esc((doc.tags || []).join(', ') || 'sin tags')}</p>
    </div>
  `).join('') : '<div class="empty">Sin documentos indexados.</div>');
}

function renderDatabase(payload = {}) {
  const stats = payload.stats || {};
  setText('dbStatus', payload.active ? `${stats.nombre || 'BD activa'}` : 'Sin BD activa');
  setHtml('dbStats', payload.active ? `
    <div class="answer-card"><small>Programas</small><strong>${esc(stats.programas ?? 0)}</strong></div>
    <div class="answer-card"><small>Materias</small><strong>${esc(stats.materias ?? 0)}</strong></div>
    <div class="answer-card"><small>Optativas</small><strong>${esc(stats.optativas ?? 0)}</strong></div>
  ` : '<div class="empty">Importa la BD NoSQL para consultas estructuradas.</div>');
}

async function refreshDatabase() {
  const data = await jsonFetch('/escola/database');
  renderDatabase(data.output || data);
}

async function importDatabase() {
  try {
    const button = $('importDbBtn');
    if (button) button.disabled = true;
    setStatus('Importando BD NoSQL');
    const result = await jsonFetch('/escola/database/import', {
      method: 'POST',
      body: JSON.stringify({path: ($('dbPathInput')?.value || '').trim(), name: 'facultad_negocios'})
    });
    renderDatabase({active: true, stats: result.output?.stats || {}});
    setStatus('BD NoSQL integrada');
  } catch (error) {
    setStatus(`BD: ${error.message}`);
  } finally {
    const button = $('importDbBtn');
    if (button) button.disabled = false;
  }
}

function addMessage(role, content) {
  const article = document.createElement('article');
  article.className = `message ${role}`;
  article.innerHTML = `
    <div class="avatar">${role === 'user' ? 'T' : 'E'}</div>
    <div class="message-body">${content}</div>
  `;
  const stream = $('chatStream');
  if (!stream) return;
  stream.appendChild(article);
  stream.scrollTop = stream.scrollHeight;
}

function welcomeMessage() {
  return `
    <article class="message assistant welcome-message">
      <div class="avatar">E</div>
      <div class="message-body">
        <div class="markdown-view">
          <h2>ESCOLA</h2>
          <p>Haz una consulta sobre los documentos indexados. La respuesta se mostrara en formato visual, con tablas renderizadas y evidencia disponible en modal.</p>
        </div>
      </div>
    </article>
  `;
}

function renderConversationList() {
  const term = ($('chatSearch')?.value || '').toLowerCase().trim();
  const visible = term ? conversations.filter(item => String(item.title || '').toLowerCase().includes(term)) : conversations;
  setHtml('chatList', visible.map(item => {
    const count = typeof item.messages === 'number' ? `${item.messages} mensaje${item.messages === 1 ? '' : 's'}` : 'Conversacion';
    const initial = String(item.title || 'E').trim().charAt(0).toUpperCase() || 'E';
    return `
      <div class="chat-row ${item.id === currentSessionId ? 'active' : ''}" data-id="${esc(item.id)}">
        <span class="chat-dot">${esc(initial)}</span>
        <div class="chat-copy">
          <div class="chat-title" title="${esc(item.title || 'Nueva conversación')}">${esc(item.title || 'Nueva conversación')}</div>
          <small>${esc(count)}</small>
        </div>
        <div class="chat-actions">
          <button class="icon-btn rename-chat" type="button" title="Renombrar" aria-label="Renombrar">Edit</button>
          <button class="icon-btn delete-chat" type="button" title="Borrar" aria-label="Borrar">Del</button>
        </div>
      </div>
    `;
  }).join('') || '<div class="empty chat-empty">Sin conversaciones.</div>');
}

async function loadConversations(preferredId) {
  const data = await api('/escola/conversations');
  let items = data.conversations || [];
  if (!items.length) {
    const created = await api('/escola/conversations', {
      method: 'POST',
      body: JSON.stringify({title: 'Nueva conversación ESCOLA'})
    });
    items = [created.conversation];
  }
  conversations = items;
  currentSessionId = preferredId && items.some(item => item.id === preferredId) ? preferredId : (currentSessionId && items.some(item => item.id === currentSessionId) ? currentSessionId : items[0].id);
  renderConversationList();
}

async function loadSession(sessionId = currentSessionId) {
  currentSessionId = sessionId;
  renderConversationList();
  const memory = await api(`/escola/memory?session_id=${encodeURIComponent(currentSessionId)}`);
  lastMemory = memory;
  responseCopies = [];
  lastEvidence = [];
  const messages = memory.messages || [];
  setHtml('chatStream', messages.length ? '' : welcomeMessage());
  let lastQuestion = '';
  messages.forEach(message => {
    const role = message.role === 'user' ? 'user' : 'assistant';
    if (role === 'user') {
      lastQuestion = message.content || '';
      addMessage('user', `<div class="user-text">${esc(message.content || '')}</div>`);
      return;
    }
    const metadata = message.metadata || {};
    const evidence = metadata.evidence || [];
    const answer = {
      response: message.content || '',
      summary: metadata.summary || 'Respuesta guardada en la conversación.',
      confidence: metadata.confidence || '--',
      pending: metadata.pending || [],
      source: metadata.source || 'memory',
    };
    const result = {
      question: lastQuestion,
      copy_ready: metadata.copy_ready || message.content || '',
      evidence,
    };
    const copyId = responseCopies.push(result.copy_ready || answer.response || '') - 1;
    lastEvidence = evidence;
    addMessage('assistant', renderAssistantMarkdown(result, answer, evidence, copyId));
  });
  const stream = $('chatStream');
  if (stream) stream.scrollTop = stream.scrollHeight;
  const current = conversations.find(item => item.id === currentSessionId);
  setStatus(current?.title ? `ESCOLA · ${current.title}` : 'ESCOLA listo');
}

async function createConversation() {
  const created = await api('/escola/conversations', {
    method: 'POST',
    body: JSON.stringify({title: 'Nueva conversación ESCOLA'})
  });
  await loadConversations(created.conversation.id);
  await loadSession(created.conversation.id);
}

async function renameConversation(sessionId) {
  const current = conversations.find(item => item.id === sessionId);
  const title = window.prompt('Nombre de la conversación', current?.title || '');
  if (!title) return;
  await api(`/escola/conversations/${encodeURIComponent(sessionId)}`, {
    method: 'PATCH',
    body: JSON.stringify({title})
  });
  await loadConversations(sessionId);
  renderConversationList();
}

async function deleteConversation(sessionId) {
  if (!window.confirm('¿Borrar esta conversación?')) return;
  await api(`/escola/conversations/${encodeURIComponent(sessionId)}`, {method: 'DELETE'});
  await loadConversations();
  await loadSession(currentSessionId);
}

function renderQuery(payload) {
  const result = payload.output || payload;
  const answer = result.answer || {};
  const evidence = result.evidence || [];
  const copyId = responseCopies.push(result.copy_ready || answer.response || '') - 1;
  lastEvidence = evidence;
  renderStats(result.stats || {});
  renderEvidence(evidence);
  addMessage('assistant', renderAssistantMarkdown(result, answer, evidence, copyId));
  setStatus('Respuesta lista');
}

function renderAssistantMarkdown(result, answer, evidence, copyId) {
  const pending = answer.pending?.length ? answer.pending.join(', ') : 'Ninguno';
  return `
    <div class="markdown-view">
      <button class="bubble-copy-action" type="button" data-copy-response="${copyId}" title="Copiar respuesta" aria-label="Copiar respuesta">⧉</button>
      <h2>ESCOLA</h2>
      <p>${esc(answer.summary || 'Respuesta generada con la base documental.')}</p>
      <div class="answer-meta">
        <div class="answer-meta-row"><span>Consulta</span><strong>${esc(result.question || '--')}</strong></div>
        <div class="answer-meta-row"><span>Confianza</span><strong>${esc(answer.confidence || '--')}</strong></div>
        <div class="answer-meta-row"><span>Pendientes</span><strong>${esc(pending)}</strong></div>
      </div>
      <h3>Respuesta</h3>
      <div class="answer-markdown">${renderMarkdown(answer.response || '--')}</div>
      <div class="inline-actions">
        <button class="small-action" type="button" data-open-evidence>Ver evidencia (${evidence.length})</button>
      </div>
    </div>
  `;
}

function renderMarkdown(value) {
  const lines = String(value || '').replace(/\r\n/g, '\n').split('\n');
  let html = '';
  let paragraph = [];
  let list = [];
  let ordered = false;
  const flushParagraph = () => {
    if (!paragraph.length) return;
    html += `<p>${renderInlineMarkdown(paragraph.join(' '))}</p>`;
    paragraph = [];
  };
  const flushList = () => {
    if (!list.length) return;
    const tag = ordered ? 'ol' : 'ul';
    html += `<${tag} class="response-list">${list.map(item => `<li>${renderInlineMarkdown(item)}</li>`).join('')}</${tag}>`;
    list = [];
    ordered = false;
  };
  for (let index = 0; index < lines.length; index += 1) {
    const raw = lines[index] || '';
    const line = raw.trim();
    if (!line) {
      flushParagraph();
      flushList();
      continue;
    }
    if (isMarkdownTableStart(lines, index)) {
      flushParagraph();
      flushList();
      const table = [];
      while (index < lines.length && lines[index].trim().startsWith('|')) {
        table.push(lines[index]);
        index += 1;
      }
      index -= 1;
      html += renderMarkdownTable(table);
      continue;
    }
    const heading = line.match(/^(#{1,4})\s+(.+)$/);
    if (heading) {
      flushParagraph();
      flushList();
      const level = Math.min(4, Math.max(3, heading[1].length + 1));
      html += `<h${level}>${renderInlineMarkdown(heading[2])}</h${level}>`;
      continue;
    }
    const bullet = line.match(/^[-*]\s+(.+)$/);
    if (bullet) {
      flushParagraph();
      if (ordered) flushList();
      list.push(bullet[1]);
      continue;
    }
    const numbered = line.match(/^\d+\.\s+(.+)$/);
    if (numbered) {
      flushParagraph();
      if (list.length && !ordered) flushList();
      ordered = true;
      list.push(numbered[1]);
      continue;
    }
    flushList();
    paragraph.push(line);
  }
  flushParagraph();
  flushList();
  return html || esc(value || '--');
}

function renderInlineMarkdown(value) {
  return esc(value)
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
}

function isMarkdownTableStart(lines, index) {
  return Boolean(
    lines[index]?.trim().startsWith('|') &&
    lines[index + 1]?.trim().startsWith('|') &&
    /^(\|\s*:?-{3,}:?\s*)+\|?$/.test(lines[index + 1].trim())
  );
}

function renderMarkdownTable(rows = []) {
  const parsed = rows.map(row => row.trim().replace(/^\|/, '').replace(/\|$/, '').split('|').map(cell => cell.trim()));
  const headers = parsed[0] || [];
  const body = parsed.slice(2);
  if (!headers.length) return '';
  return `
    <div class="md-table-wrap">
      <table class="md-table">
        <thead><tr>${headers.map(header => `<th>${renderInlineMarkdown(header)}</th>`).join('')}</tr></thead>
        <tbody>${body.map(row => `<tr>${headers.map((_, index) => `<td>${renderInlineMarkdown(row[index] || '')}</td>`).join('')}</tr>`).join('')}</tbody>
      </table>
    </div>
  `;
}

function renderEvidence(evidence) {
  const items = Array.isArray(evidence) ? evidence : [];
  setText('evidenceState', `${items.length} fragmentos`);
  setHtml('evidenceList', items.length ? items.map(item => `
    <div class="evidence-item">
      <small>${esc(item.filename || item.document_id)} · score ${esc(item.score)}</small>
      <p>${esc(short(item.preview, 520))}</p>
    </div>
  `).join('') : '<div class="empty">Sin evidencia.</div>');
}

async function refreshDocuments() {
  const data = await jsonFetch('/escola/documents');
  renderDocuments(data);
}

async function handleIngest() {
  try {
    if (!selectedFile) throw new Error('Selecciona un archivo');
    const button = $('ingestBtn');
    if (button) button.disabled = true;
    setText('ingestState', 'SUBIENDO');
    setStatus('Subiendo archivo');
    const meta = await uploadFile(selectedFile);
    setText('ingestState', 'INDEXANDO');
    setStatus('Indexando en ESCOLA');
    const result = await jsonFetch('/escola/ingest', {
      method: 'POST',
      body: JSON.stringify({file_id: meta.id, tags: parseTags()})
    });
    setText('ingestState', result.output?.already_indexed ? 'YA INDEXADO' : 'LISTO');
    setStatus('ESCOLA actualizado');
    await refreshDocuments();
  } catch (error) {
    setText('ingestState', 'ERROR');
    setStatus(`Error: ${error.message}`);
  } finally {
    const button = $('ingestBtn');
    if (button) button.disabled = false;
  }
}

async function handleQuery(event) {
  event.preventDefault();
  try {
    const input = $('questionInput');
    const question = (input?.value || '').trim();
    if (!question) throw new Error('Escribe una consulta');
    addMessage('user', `<div class="user-text">${esc(question)}</div>`);
    if (input) input.value = '';
    autosizeQuestion();
    const button = $('queryBtn');
    if (button) button.disabled = true;
    setStatus('Consultando ESCOLA');
    const result = await jsonFetch('/escola/query', {
      method: 'POST',
      body: JSON.stringify({question, top_k: Number($('topK')?.value || 6), session_id: currentSessionId})
    });
    renderQuery(result);
    await loadConversations(currentSessionId);
  } catch (error) {
    setStatus(`Error: ${error.message}`);
    addMessage('assistant', `<div class="markdown-view"><h2>Error</h2><p>${esc(error.message)}</p></div>`);
  } finally {
    const button = $('queryBtn');
    if (button) button.disabled = false;
  }
}

async function copyResponse(index) {
  const text = responseCopies[Number(index)];
  if (!text) return;
  await navigator.clipboard.writeText(text);
  setStatus('Respuesta copiada');
}

function autosizeQuestion() {
  const input = $('questionInput');
  if (!input) return;
  input.style.height = 'auto';
  input.style.height = `${Math.min(input.scrollHeight, 170)}px`;
}

function bind() {
  bindComponentBridge();
  on('escolaFile', 'change', event => {
    selectedFile = event.target.files?.[0] || null;
    if (!selectedFile) return;
    setText('fileName', selectedFile.name);
    setText('fileMeta', `${selectedFile.type || 'archivo'} · ${selectedFile.size} bytes`);
    document.querySelector('.drop-zone')?.classList.add('ready');
  });
  on('ingestBtn', 'click', handleIngest);
  on('refreshDbBtn', 'click', refreshDatabase);
  on('importDbBtn', 'click', importDatabase);
  on('queryForm', 'submit', handleQuery);
  on('newConversation', 'click', createConversation);
  on('chatSearch', 'input', renderConversationList);
  on('chatList', 'click', async event => {
    const row = event.target.closest('.chat-row');
    if (!row) return;
    const sessionId = row.dataset.id;
    if (event.target.closest('.rename-chat')) {
      await renameConversation(sessionId);
      return;
    }
    if (event.target.closest('.delete-chat')) {
      await deleteConversation(sessionId);
      return;
    }
    await loadSession(sessionId);
  });
  on('openAdminBtn', 'click', () => openModal('adminModal'));
  on('openEvidenceBtn', 'click', () => {
    renderEvidence(lastEvidence);
    openModal('evidenceModal');
  });
  on('questionInput', 'input', autosizeQuestion);
  on('questionInput', 'keydown', event => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      $('queryForm')?.requestSubmit();
    }
  });
  document.addEventListener('click', event => {
    if (event.target.matches('[data-close-modal]')) closeModals();
    const copyButton = event.target.closest('[data-copy-response]');
    if (copyButton) copyResponse(copyButton.dataset.copyResponse);
    if (event.target.matches('[data-open-evidence]')) openModal('evidenceModal');
  });
  document.addEventListener('keydown', event => {
    if (event.key === 'Escape') closeModals();
  });
  refreshDocuments().catch(error => {
    setStatus(`ESCOLA: ${error.message}`);
  });
  refreshDatabase().catch(() => {});
  loadConversations().then(() => loadSession(currentSessionId)).catch(error => {
    setStatus(`Chats: ${error.message}`);
  });
}

bind();
