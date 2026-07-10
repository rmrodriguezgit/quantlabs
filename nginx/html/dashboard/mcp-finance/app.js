const apiBase='/harness-api/v1/mcp-finance';
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
function md(text){return esc(text).replace(/^### (.*)$/gm,'<h3>$1</h3>').replace(/^## (.*)$/gm,'<h3>$1</h3>').replace(/^- (.*)$/gm,'• $1')}
async function api(path,opts={}){const r=await fetch(`${apiBase}${path}`,{credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},...opts});const d=await r.json().catch(()=>({}));if(!r.ok)throw new Error(d.error||`HTTP ${r.status}`);return d}
async function loadTools(){const t=await api('/tools');$('tools').textContent=JSON.stringify(t,null,2)}
async function run(){const btn=$('runBtn');btn.textContent='Analizando...';btn.disabled=true;$('answer').textContent='Consultando tools MCP y LLM local...';try{const r=await api('/analyze',{method:'POST',body:JSON.stringify({question:$('question').value,ticker:$('ticker').value,periodo:$('periodo').value})});$('answer').innerHTML=md(`${r.answer}\n\n${r.metrics?.tokens||0} tok · ${Math.round((r.metrics?.elapsed_ms||0)/100)/10}s · ${r.metrics?.model||'local'}`);$('tools').textContent=JSON.stringify(r.tools_used,null,2)}catch(e){$('answer').textContent=`Error: ${e.message}`}finally{btn.textContent='Analizar';btn.disabled=false}}
$('runBtn').addEventListener('click',run);$('healthBtn').addEventListener('click',async()=>{$('tools').textContent=JSON.stringify(await api('/health'),null,2)});loadTools().catch(e=>$('tools').textContent=e.message);
