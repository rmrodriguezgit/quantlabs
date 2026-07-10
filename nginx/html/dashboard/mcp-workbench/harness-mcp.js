const config=window.MCP_HARNESS_CLIENT||{};
const apiBase=config.apiBase;
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
let lastDetail={};
let uploadedFiles=[];
let lastTools=[];
let conversations=[];
let currentChatId='';
let editingChatId='';
const chatKey=()=>`mcp-client-chats:${config.id||config.title||location.pathname}`;
async function api(path,opts={}){const r=await fetch(`${apiBase}${path}`,{credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},...opts});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||`HTTP ${r.status}`);return d}
function setStatus(state,label,detail){const node=$('responseStatus');node.className=`response-status ${state}`;node.innerHTML=`<span></span><strong>${esc(label)}</strong><small>${esc(detail)}</small>`}
function metricLine(metrics={}){const tok=Number(metrics.tokens||0).toLocaleString('es-MX');const sec=metrics.elapsed_ms!==undefined?Math.round(Number(metrics.elapsed_ms||0)/100)/10:0;return `${tok} tokens · ${sec}s · ${metrics.model||config.modelLabel||'mcp'}`}
function normalizeMarkdown(text=''){
  let s=String(text||'').replace(/\r\n/g,'\n').trim();
  s=s.replace(/\s+(Unidades y temas:)/gi,'\n\n**$1**\n');
  s=s.replace(/\s+(Fines de aprendizaje:)/gi,'\n\n**$1** ');
  s=s.replace(/\s+(Programa:)/gi,'\n\n**$1** ');
  s=s.replace(/\s+(Semestre:)/gi,'\n**$1** ');
  s=s.replace(/\s+(•\s*[IVXLCDM]+\s+)/g,'\n$1');
  s=s.replace(/\s+-\s+(\d+(?:\.\d+)+[:.]?\s+)/g,'\n  - $1');
  s=s.replace(/\s+-\s+(?=[A-ZÁÉÍÓÚÑ0-9])/g,'\n- ');
  s=s.replace(/\n{3,}/g,'\n\n');
  return s;
}
function inlineMd(text){return esc(text).replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>').replace(/`([^`]+)`/g,'<code>$1</code>')}
function isTableDivider(raw){return /^\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(raw)}
function parseTableRow(raw){let s=String(raw||'').trim();if(s.startsWith('|'))s=s.slice(1);if(s.endsWith('|'))s=s.slice(0,-1);return s.split('|').map(x=>x.trim())}
function tableHtml(rows){const headers=parseTableRow(rows[0]||'');const body=rows.slice(isTableDivider(rows[1])?2:1).map(parseTableRow);return `<div class="md-table-wrap"><table class="md-table"><thead><tr>${headers.map(h=>`<th>${inlineMd(h)}</th>`).join('')}</tr></thead><tbody>${body.map(r=>`<tr>${headers.map((_,i)=>`<td>${inlineMd(r[i]||'')}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`}
function md(text){
  const lines=normalizeMarkdown(text).split('\n');
  const out=[];let list=null;let table=[];let para=[];
  const flushPara=()=>{if(para.length){out.push(`<p>${inlineMd(para.join(' '))}</p>`);para=[]}};
  const flushList=()=>{if(list){out.push(`</${list}>`);list=null}};
  const flushTable=()=>{if(table.length){flushPara();flushList();out.push(tableHtml(table));table=[]}};
  for(const raw of lines){
    if(/^\s*\|.*\|\s*$/.test(raw)){table.push(raw);continue}
    flushTable();
    const line=raw.trim();
    if(!line){flushPara();flushList();continue}
    const h=line.match(/^(#{1,4})\s+(.+)$/);
    if(h){flushPara();flushList();out.push(`<h3 class="md-heading">${inlineMd(h[2])}</h3>`);continue}
    const bullet=line.match(/^[-*•]\s+(.+)$/);
    if(bullet){
      const value=bullet[1].trim();
      if(/^[IVXLCDM]+\s+[A-ZÁÉÍÓÚÑ]/.test(value)){flushPara();flushList();out.push(`<h4 class="md-subheading">${inlineMd(value)}</h4>`);continue}
      flushPara();if(list!=='ul'){flushList();list='ul';out.push('<ul class="md-list">')}out.push(`<li>${inlineMd(value)}</li>`);continue
    }
    if(/^[IVXLCDM]+\s+[A-ZÁÉÍÓÚÑ]/.test(line)){flushPara();flushList();out.push(`<h4 class="md-subheading">${inlineMd(line)}</h4>`);continue}
    const num=line.match(/^(\d+(?:\.\d+)*[.)]?)\s+(.+)$/);
    if(num){flushPara();if(list!=='ol'){flushList();list='ol';out.push('<ol class="md-list">')}out.push(`<li><strong>${inlineMd(num[1])}</strong> ${inlineMd(num[2])}</li>`);continue}
    para.push(line);
  }
  flushTable();flushPara();flushList();
  return out.join('\n');
}
function currentChat(){return conversations.find(c=>c.id===currentChatId)||conversations[0]}
function saveChats(){localStorage.setItem(chatKey(),JSON.stringify({currentChatId,conversations}))}
function loadChats(){try{const raw=JSON.parse(localStorage.getItem(chatKey())||'{}');conversations=Array.isArray(raw.conversations)?raw.conversations:[];currentChatId=raw.currentChatId||''}catch{conversations=[];currentChatId=''}if(!conversations.length){const id=`chat-${Date.now()}`;conversations=[{id,title:'Nuevo chat',created_at:Date.now(),messages:[]}];currentChatId=id}if(!conversations.some(c=>c.id===currentChatId))currentChatId=conversations[0].id;saveChats()}
function createChat(title='Nuevo chat'){const id=`chat-${Date.now()}`;conversations.unshift({id,title,created_at:Date.now(),messages:[]});currentChatId=id;saveChats();renderConversation();renderSidebar()}
function startRenameChat(id){editingChatId=id;renderSidebar()}function saveRenameChat(id){const input=document.querySelector(`[data-rename-input="${CSS.escape(id)}"]`);const chat=conversations.find(c=>c.id===id);if(!chat||!input)return;chat.title=(input.value||'Nuevo chat').trim()||'Nuevo chat';editingChatId='';saveChats();renderConversation();renderSidebar()}function cancelRenameChat(){editingChatId='';renderSidebar()}
function deleteChat(id){if(conversations.length<=1){const chat=conversations[0];chat.title='Nuevo chat';chat.messages=[];currentChatId=chat.id;editingChatId='';saveChats();renderConversation();renderSidebar();return}conversations=conversations.filter(c=>c.id!==id);if(currentChatId===id)currentChatId=conversations[0].id;if(editingChatId===id)editingChatId='';saveChats();renderConversation();renderSidebar()}
function addMessage(role,body,meta={}){const item=document.createElement('div');item.className=role==='user'?'msg msg-user':`msg msg-agent ${config.agentClass||'agent-planner'}`;const top=document.createElement('div');top.className='msg-top';top.innerHTML=`<span class="msg-label">${esc(role==='user'?'Usuario':config.title||'MCP')}</span><span class="msg-actions-inline">${meta.metric?`<span class="panel-mini">${esc(meta.metric)}</span>`:''}${role==='user'?'':`<button class="msg-copy" type="button" title="Copiar respuesta" data-copy-message>⧉</button>`}</span>`;const content=document.createElement('div');content.className='msg-body';content.innerHTML=role==='user'?esc(body):md(body);item.dataset.raw=String(body||'');item.append(top,content);$('messages').appendChild(item);$('messages').scrollTop=$('messages').scrollHeight;if(!meta.skipSave){const chat=currentChat();if(chat){chat.messages.push({role,body,metric:meta.metric||'',created_at:Date.now()});if(role==='user'&&(chat.title==='Nuevo chat'||!chat.title)){chat.title=String(body).slice(0,42)}saveChats();renderSidebar()}}return item}
function renderConversation(){const chat=currentChat();$('messages').innerHTML='';$('activeConversationTitle').textContent=chat?.title||'Nuevo chat';if(!chat?.messages?.length){addMessage('assistant',`${config.title} listo. Core MCP activo; RAG privado: ${config.privateRag}.`,{skipSave:true});return}for(const msg of chat.messages){addMessage(msg.role,msg.body,{metric:msg.metric,skipSave:true})}}
const TOOL_HELP={
  consultar_escola_fast:'Consulta rapida del RAG curricular ESCOLA.',
  consultar_escola_rag:'Consulta profunda con evidencia curricular.',
  buscar_evidencia_curricular:'Busca fragmentos y fuentes curriculares.',
  estadisticas_escola:'Muestra estado de documentos, chunks y BD.',
  reglas_escola:'Politicas de evidencia y seguridad.',
  importar_bd_escola:'Carga BD academica desde ruta del servidor.',
  reindexar_chroma_escola:'Reconstruye indice Chroma de ESCOLA.',
  ocean_chat:'Conversa con el router cognitivo OCEAN.',
  ocean_route:'Elige el agente cognitivo apropiado.',
  ocean_health:'Estado de agentes y proveedor local.',
  harness_status:'Estado operativo de Harness.',
  harness_catalog:'Catalogo de agentes y herramientas.',
  harness_chat:'Conversa con Harness usando LLM local.',
  buho_query:'Consulta el RAG legal privado.',
  buho_verify_citations:'Verifica citas contra el corpus legal.',
  buho_stats:'Estado del indice legal privado.',
  buho_rules:'Reglas de evidencia legal.',
  buho_ingest_path:'Ingesta documentos legales del servidor.',
  ibero_query:'Consulta el RAG institucional IBERO.',
  ibero_search:'Busca evidencia privada IBERO.',
  ibero_stats:'Estado de documentos IBERO.',
  ibero_rules:'Reglas de privacidad y evidencia IBERO.',
  ibero_ingest_path:'Ingesta documentos IBERO del servidor.'
};
function toolName(t){return typeof t==='string'?t:(t.name||'tool')}
function toolDesc(t){return typeof t==='string'?(TOOL_HELP[t]||'Herramienta MCP disponible para este modulo.'):(t.description||TOOL_HELP[t.name]||'Herramienta MCP disponible para este modulo.')}
function toolLabel(name){return String(name||'tool').replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase())}
function renderSidebar(){const tools=lastTools.map(t=>{const name=toolName(t);return `<div class="chat-row tool-row"><span class="tool-name">${esc(toolLabel(name))}</span><small>${esc(toolDesc(t))}</small></div>`}).join('')||'<div class="chat-row tool-row"><span class="tool-name">Sin tools</span><small>No hay herramientas reportadas.</small></div>';const term=($('chatSearch')?.value||'').toLowerCase();const chats=conversations.filter(c=>!term||String(c.title||'').toLowerCase().includes(term)).map(c=>editingChatId===c.id?`<div class="chat-row mcp-chat-row editing ${c.id===currentChatId?'active':''}"><input class="chat-rename-input" data-rename-input="${esc(c.id)}" value="${esc(c.title||'Nuevo chat')}"><span class="chat-actions"><button class="icon-btn" type="button" data-save-rename="${esc(c.id)}" title="Guardar">save</button><button class="icon-btn" type="button" data-cancel-rename title="Cancelar">cancel</button></span></div>`:`<div class="chat-row mcp-chat-row ${c.id===currentChatId?'active':''}" data-open-chat="${esc(c.id)}"><span class="chat-title">${esc(c.title||'Nuevo chat')}</span><span class="chat-actions"><button class="icon-btn" type="button" data-rename-chat="${esc(c.id)}" title="Cambiar nombre">edit</button><button class="icon-btn" type="button" data-delete-chat="${esc(c.id)}" title="Borrar">del</button></span></div>`).join('')||'<div class="chat-row"><span class="chat-title">Sin chats</span></div>';$('chatList').innerHTML=`<div class="mcp-list-section"><div class="section-label">Chats</div>${chats}</div><div class="mcp-list-section"><div class="section-label">Tools</div>${tools}</div>`}
function renderDiagnostic(health={},tools={}){const stats=health.uploaded_rag||health.stats||health.result||health.rag||{};const toolCount=Array.isArray(tools.tools)?tools.tools.length:0;const rag=health.private_rag||tools.private_rag||tools.rag||config.privateRag;const chunks=stats.chunks ?? stats.canonical_chunks ?? stats.document_count ?? '--';$('diagnosticPanel').innerHTML=[`<div><small>Estado</small><strong class="${health.ok===false?'diag-error':'diag-ok'}">${health.ok===false?'Revisar':'Operativo'}</strong></div>`,`<div><small>RAG privado</small><strong>${esc(rag||'privado')}</strong></div>`,`<div><small>Chunks/docs</small><strong>${esc(chunks)}</strong></div>`,`<div><small>Tools MCP</small><strong>${esc(toolCount)}</strong></div>`,`<div><small>Puerto</small><strong>${esc(health.mcp_port||'API')}</strong></div>`].join('');$('contextStats').hidden=false;$('contextStats').innerHTML=`<div class="context-kpi"><small>Core</small><strong>MCP</strong></div><div class="context-kpi"><small>RAG</small><strong>${esc(rag||config.privateRag)}</strong></div><div class="context-kpi"><small>LLM</small><strong>Local</strong></div>`}
function renderUploads(){const node=document.getElementById('attachments');if(!node)return;node.innerHTML=uploadedFiles.map(f=>`<div class="attachment-chip"><span>${esc(f.name)}</span><small>${esc(f.chunks||0)} chunks</small></div>`).join('')}
function ensureFileInput(){let input=document.getElementById('fileInput');if(!input){input=document.createElement('input');input.id='fileInput';input.type='file';input.hidden=true;input.multiple=true;document.body.appendChild(input)}return input}
async function uploadFiles(files){if(!files||!files.length)return;setStatus('request','Request','Subiendo archivos al RAG privado');const fd=new FormData();for(const file of files)fd.append('file',file);const r=await fetch(`${apiBase}/rag/upload`,{method:'POST',credentials:'same-origin',body:fd});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||`HTTP ${r.status}`);const saved=(d.result?.files||[]).map(x=>({name:x.name,path:x.path,chunks:x.chunks}));uploadedFiles=[...saved,...uploadedFiles];renderUploads();await loadStatus();setStatus('response','Response','Archivos agregados al RAG privado');addMessage('assistant',`Archivos agregados al RAG privado: ${saved.map(x=>`${x.name} (${x.chunks} chunks)`).join(', ')||'sin chunks extraídos'}.`);lastDetail.upload=d.result}
function renderTools(tools={}){lastTools=Array.isArray(tools.tools)?tools.tools:[];renderSidebar()}
async function loadStatus(){setStatus('request','Request','Consultando salud MCP');const [health,tools]=await Promise.all([api('/health'),api('/tools')]);lastDetail={health,tools};renderDiagnostic(health,tools);renderTools(tools);$('modelStatusPill').innerHTML=`<span>${esc(config.privateRag)} · ${esc(health.service||config.id)}</span>`;setStatus('response','Response','MCP listo');return {health,tools}}
async function runQuery(evt){evt?.preventDefault();const prompt=$('prompt').value.trim();if(!prompt)return;addMessage('user',prompt);$('prompt').value='';$('runBtn').disabled=true;setStatus('request','Request','Procesando por MCP');try{const mode=$('agent').value||config.defaultMode||'auto';const started=Date.now();const r=await api('/query',{method:'POST',body:JSON.stringify({question:prompt,message:prompt,query:prompt,mode,agent:mode,top_k:Number($('topK')?.value||6),deep:$('deepMode')?.checked||false})});lastDetail=r;const answer=r.answer||r.response||r.result?.answer?.response||r.result?.response||'Sin respuesta.';const metric=metricLine(r.metrics||{elapsed_ms:Date.now()-started});addMessage('assistant',answer,{metric});$('tokenUsage').textContent=metric;$('sidePanelBody').innerHTML=`<pre class="system-json">${esc(JSON.stringify(r.result||r,null,2))}</pre>`;setStatus('response','Response','Respuesta MCP completada')}catch(e){addMessage('assistant',`Error: ${e.message}`);setStatus('error','Error',e.message)}finally{$('runBtn').disabled=false}}
function openPanel(title,kicker,body){$('sidePanelTitle').textContent=title;$('sidePanelKicker').textContent=kicker;$('sidePanelBody').innerHTML=body;$('sidePanel').classList.add('open');$('sidePanel').setAttribute('aria-hidden','false');$('panelBackdrop').classList.add('open')}
function closePanel(){$('sidePanel').classList.remove('open');$('sidePanel').setAttribute('aria-hidden','true');$('panelBackdrop').classList.remove('open')}
function hydrate(){document.title=`${config.title} · QuantLabs`;document.body.classList.add('ql-harness-template','ql-workbench-ready','ql-shell-v2','ql-wb-harness');$('brandSubtitle').textContent=config.shortTitle||config.title;$('workspaceTitle').innerHTML=`${esc(config.titlePrefix||'MCP')} <span>${esc(config.titleSuffix||config.shortTitle||'Client')}</span>`;$('modeHint').textContent=config.hint||'Cliente MCP con RAG privado y LLM local.';$('prompt').placeholder=config.placeholder||'Pide una tarea al MCP...';$('prompt').value='';$('attachBtn').textContent='+';$('attachBtn').title='Agregar archivos al RAG privado';$('runBtn').textContent='→';$('runBtn').title='Enviar';$('runBtn').setAttribute('aria-label','Enviar consulta');$('agent').innerHTML=(config.modes||['auto']).map(m=>`<option value="${esc(m)}">${esc(m)}</option>`).join('');$('quickActions').innerHTML=[`<button type="button" data-panel="tools">Tools</button>`,`<button type="button" data-panel="rag">RAG</button>`,`<button type="button" data-panel="detail">Detalle</button>`,...(config.actions||[]).map(a=>`<button type="button" data-prompt="${esc(a.prompt)}">${esc(a.label)}</button>`)].join('');loadChats();renderConversation();renderSidebar()}
document.addEventListener('click',async e=>{const copy=e.target.closest('[data-copy-message]');if(copy){const msg=copy.closest('.msg');await navigator.clipboard?.writeText(msg?.dataset.raw||msg?.innerText||'');copy.textContent='✓';setTimeout(()=>copy.textContent='⧉',900);return}const q=e.target.closest('[data-prompt]');if(q){$('prompt').value=q.dataset.prompt;$('prompt').focus()}const saveRename=e.target.closest('[data-save-rename]');if(saveRename){e.preventDefault();e.stopPropagation();saveRenameChat(saveRename.dataset.saveRename);return}if(e.target.closest('[data-cancel-rename]')){e.preventDefault();e.stopPropagation();cancelRenameChat();return}const rename=e.target.closest('[data-rename-chat]');if(rename){e.preventDefault();e.stopPropagation();startRenameChat(rename.dataset.renameChat);return}const del=e.target.closest('[data-delete-chat]');if(del){e.preventDefault();e.stopPropagation();deleteChat(del.dataset.deleteChat);return}const open=e.target.closest('[data-open-chat]');if(open){currentChatId=open.dataset.openChat;saveChats();renderConversation();renderSidebar();return}const panel=e.target.closest('[data-panel]')?.dataset.panel;if(panel==='tools')openPanel('Tools MCP','Complementos',`<pre class="system-json">${esc(JSON.stringify(lastDetail.tools||{},null,2))}</pre>`);if(panel==='rag')openPanel('RAG privado','Proyecto de conocimiento',`<pre class="system-json">${esc(JSON.stringify(lastDetail.health||{},null,2))}</pre>`);if(panel==='detail')openPanel('Detalle MCP','Artefactos',`<pre class="system-json">${esc(JSON.stringify(lastDetail,null,2))}</pre>`);if(e.target.closest('#pluginsNav'))openPanel('Tools MCP','Complementos',`<pre class="system-json">${esc(JSON.stringify(lastDetail.tools||{},null,2))}</pre>`);if(e.target.closest('#projectNav'))openPanel('RAG privado','Proyecto de conocimiento',`<pre class="system-json">${esc(JSON.stringify(lastDetail.health||{},null,2))}</pre>`);if(e.target.closest('#artifactsNav'))openPanel('Detalle MCP','Artefactos',`<pre class="system-json">${esc(JSON.stringify(lastDetail,null,2))}</pre>`);if(e.target.closest('#searchNav')){$('chatSearch').focus()}if(e.target.closest('#newConversation')){createChat('Nuevo chat')}});
const fileInput=ensureFileInput();$('attachBtn').addEventListener('click',()=>fileInput.click());fileInput.addEventListener('change',async()=>{try{await uploadFiles([...fileInput.files])}catch(e){setStatus('error','Error',e.message);addMessage('assistant',`No pude subir archivos al RAG privado: ${e.message}`)}finally{fileInput.value=''}});$('chatForm').addEventListener('submit',runQuery);$('closeSidePanel').addEventListener('click',closePanel);$('panelBackdrop').addEventListener('click',closePanel);$('chatSearch')?.addEventListener('input',renderSidebar);document.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('[data-rename-input]'))saveRenameChat(e.target.dataset.renameInput);if(e.key==='Escape'&&e.target.matches('[data-rename-input]'))cancelRenameChat()});
hydrate();loadStatus().catch(e=>{setStatus('error','Error',e.message);addMessage('assistant',`No pude consultar salud MCP: ${e.message}`)});
