const apiBase='/harness-api/v1/mcp-chapters';
const $=id=>document.getElementById(id);
const esc=v=>String(v??'').replace(/[&<>"']/g,m=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]));
function md(text){
  return esc(text)
    .replace(/^### (.*)$/gm,'<h3>$1</h3>')
    .replace(/^## (.*)$/gm,'<h3>$1</h3>')
    .replace(/\*\*(.*?)\*\*/g,'<strong>$1</strong>')
    .replace(/^- (.*)$/gm,'• $1');
}
async function api(path,opts={}){
  const r=await fetch(`${apiBase}${path}`,{credentials:'same-origin',cache:'no-store',headers:{'content-type':'application/json'},...opts});
  const d=await r.json().catch(()=>({}));
  if(!r.ok)throw new Error(d.error||`HTTP ${r.status}`);
  return d;
}
function tickers(){
  return $('tickers').value.split(',').map(x=>x.trim()).filter(Boolean);
}
async function loadTools(){
  const t=await api('/tools');
  $('tools').textContent=JSON.stringify(t,null,2);
}
async function run(){
  const btn=$('runBtn');
  btn.textContent='Ejecutando...';
  btn.disabled=true;
  $('answer').textContent='Consultando tools MCP y sintetizando con LLM local...';
  try{
    const r=await api('/analyze',{method:'POST',body:JSON.stringify({question:$('question').value,mode:$('mode').value,tickers:tickers()})});
    const metric=`${r.metrics?.tokens||0} tok · ${Math.round((r.metrics?.elapsed_ms||0)/100)/10}s · ${r.metrics?.model||'local'}`;
    $('answer').innerHTML=`${md(r.answer)}<div class="metric">${esc(metric)}</div>`;
    $('tools').textContent=JSON.stringify(r.tools_used,null,2);
  }catch(e){
    $('answer').textContent=`Error: ${e.message}`;
  }finally{
    btn.textContent='Ejecutar';
    btn.disabled=false;
  }
}
$('runBtn').addEventListener('click',run);
$('healthBtn').addEventListener('click',async()=>{$('tools').textContent=JSON.stringify(await api('/health'),null,2)});
loadTools().catch(e=>$('tools').textContent=e.message);
