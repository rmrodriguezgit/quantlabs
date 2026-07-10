const config=window.MCP_WORKBENCH||{};
const apiBase=config.apiBase;
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
const pick=(obj,keys)=>{for(const key of keys){const value=key.split('.').reduce((a,k)=>a&&a[k],obj);if(value!==undefined&&value!==null&&value!=='')return value}return null};
let lastHealth=null,lastTools=null;
function pretty(data){return JSON.stringify(data,null,2)}
function md(text){return esc(text).replace(/^### (.*)$/gm,'<h3>$1</h3>').replace(/^## (.*)$/gm,'<h3>$1</h3>').replace(/^# (.*)$/gm,'<h2>$1</h2>').replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>').replace(/^- (.*)$/gm,'<span class="bullet">$1</span>')}
async function api(path,opts={}){const r=await fetch(`${apiBase}${path}`,{credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},...opts});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||`HTTP ${r.status}`);return d}
function setIdentity(){
  document.title=`${config.title||'MCP Workbench'} · QuantLabs`;
  $('brandName').textContent=config.title||'MCP';
  $('eyebrow').textContent=config.eyebrow||'MCP CLIENT + LOCAL LLM';
  $('title').textContent=config.title||'MCP Workbench';
  $('subtitle').textContent=config.subtitle||'Cliente operativo para herramientas MCP y RAG privado.';
  $('question').value=config.defaultQuestion||'Consulta el estado del modulo y responde con el siguiente paso verificable.';
  $('mode').value=config.defaultMode||'auto';
  $('topK').value=String(config.topK||6);
  $('ragName').textContent=config.ragLabel||config.privateRag||'RAG privado';
  $('ragDescription').textContent=config.ragDescription||'Contexto privado aislado para este MCP.';
}
function setStatus(text,kind='idle'){$('status').textContent=text;$('status').dataset.kind=kind}
function renderRag(data={}){
  const stats=pick(data,['stats','result','rag','database'])||{};
  const rag=pick(data,['private_rag','rag','chroma_collection','result.chroma_collection'])||config.privateRag||config.ragLabel||'private_rag';
  $('ragName').textContent=typeof rag==='string'?rag:config.privateRag||config.ragLabel||'RAG privado';
  const details=[
    pick(data,['rag_status','retriever','transport','llm','model','service']),
    pick(stats,['chunks','document_count','documents','canonical_chunks','active','chroma_runtime']),
  ].filter(v=>v!==null&&v!==undefined&&v!=='').join(' · ');
  $('ragDescription').textContent=details||config.ragDescription||'Indice privado listo para consultas del modulo.';
}
function renderTools(data){
  const tools=Array.isArray(data.tools)?data.tools:[];
  $('toolList').innerHTML=tools.map(t=>`<span>${esc(typeof t==='string'?t:t.name||'tool')}</span>`).join('')||'<span>Sin tools reportadas</span>';
  renderRag(data);
  $('detail').textContent=pretty(data);
}
async function loadHealth(){
  setStatus('revisando salud','busy');
  lastHealth=await api('/health');
  renderRag(lastHealth);
  $('detail').textContent=pretty(lastHealth);
  setStatus(lastHealth.ok===false?'requiere atencion':'operativo',lastHealth.ok===false?'warn':'ok');
}
async function loadTools(){
  lastTools=await api('/tools');
  renderTools(lastTools);
}
function metricLine(metrics={}){
  const tokens=Number(metrics.tokens||0).toLocaleString('es-MX');
  const elapsed=metrics.elapsed_ms!==undefined?`${Math.round(Number(metrics.elapsed_ms||0)/100)/10}s`:(metrics.elapsed_seconds?`${metrics.elapsed_seconds}s`:'0s');
  return `${tokens} tokens · ${elapsed} · ${metrics.model||'mcp'}`;
}
async function run(){
  const btn=$('runBtn');btn.disabled=true;btn.textContent='Ejecutando...';setStatus('consultando MCP','busy');
  $('answer').textContent='Consultando MCP, RAG privado y LLM local...';
  const payload={question:$('question').value,message:$('question').value,query:$('question').value,mode:$('mode').value,agent:$('mode').value,top_k:Number($('topK').value||6),deep:$('deepMode').checked};
  try{
    const r=await api('/query',{method:'POST',body:JSON.stringify(payload)});
    const answer=r.answer||r.response||pick(r,['result.answer.response','result.response','result.message'])||'Sin respuesta.';
    $('answer').innerHTML=`${md(answer)}<div class="metric">${esc(metricLine(r.metrics||{}))}</div>`;
    $('detail').textContent=pretty(r.result||r);
    setStatus('respuesta lista','ok');
  }catch(e){
    $('answer').textContent=`Error: ${e.message}`;
    setStatus('error','warn');
  }finally{
    btn.disabled=false;btn.textContent='Ejecutar';
  }
}
async function boot(){
  setIdentity();
  $('healthBtn').addEventListener('click',()=>loadHealth().catch(e=>{setStatus(e.message,'warn');$('detail').textContent=e.message}));
  $('toolsBtn').addEventListener('click',()=>loadTools().catch(e=>{$('detail').textContent=e.message}));
  $('runBtn').addEventListener('click',run);
  $('copyBtn').addEventListener('click',async()=>{await navigator.clipboard?.writeText($('answer').innerText||'');setStatus('copiado','ok')});
  await Promise.allSettled([loadHealth(),loadTools()]);
}
boot().catch(e=>{setStatus(e.message,'warn');});
