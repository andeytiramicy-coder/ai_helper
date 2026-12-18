DASHBOARD_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Radar — Стартапы</title>
<style>
*{box-sizing:border-box}
body{background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;height:100vh;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;padding:12px 18px;background:#020617;border-bottom:1px solid #1e293b;gap:10px;flex-wrap:wrap}
h1{margin:0;font-size:19px;color:#38bdf8}
.bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
input,button,textarea{background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:7px 11px;font-size:13px}
button{cursor:pointer;font-weight:600}
.btn-go{background:#16a34a;border-color:#22c55e}.btn-blue{background:#2563eb;border-color:#3b82f6}.btn-warn{background:#d97706;border-color:#f59e0b}
.btn-flt.active{background:#2563eb;border-color:#60a5fa}
.main{flex:1;display:flex;overflow:hidden}
.left{flex:1;overflow-y:auto;padding:12px}
.right{width:460px;background:#1e293b;border-left:1px solid #334155;display:flex;flex-direction:column;padding:14px;gap:10px}
table{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden;font-size:13px}
th,td{padding:9px 10px;border-bottom:1px solid #334155;text-align:left}
th{background:#020617;color:#94a3b8;position:sticky;top:0}
tr:hover{background:#263349;cursor:pointer}
tr.sel{background:#1e3a8a}
.badge{padding:2px 7px;border-radius:10px;font-size:11px;font-weight:700}
.st-NEW{background:#1e3a8a;color:#bfdbfe}.st-SENT{background:#14532d;color:#bbf7d0}.st-SKIP{background:#334155;color:#cbd5e1}
textarea{width:100%;height:220px;font-family:monospace;line-height:1.4;resize:vertical}
#toast{position:fixed;right:18px;bottom:18px;background:#16a34a;color:#fff;padding:10px 16px;border-radius:8px;font-weight:600;display:none;z-index:99}
</style></head><body>
<div class="top">
  <h1>📡 Lead Radar — Стартапы (Всё в 1 окне)</h1>
  <div class="bar">
    <span id="quotaBadge" style="background:#1e293b;border:1px solid #334155;padding:6px 10px;border-radius:8px;color:#38bdf8;font-weight:700">Лимит: 0 / 12</span>
    <button id="scanBtn" class="btn-go" onclick="runAllScan()">🚀 Собрать стартапы + Email</button>
    <button id="enrBtn" class="btn-warn" onclick="runEnrich()">🌐 Добить сайты</button>
  </div>
</div>
<div class="top" style="background:#0f172a;padding:8px 18px">
  <div class="bar">
    <button class="btn-flt active" onclick="setFilter('ALL',this)">Все (<span id="cAll">0</span>)</button>
    <button class="btn-flt" onclick="setFilter('EMAIL',this)">✉️ С почтой</button>
    <button class="btn-flt" onclick="setFilter('SENT',this)">✅ Отправлено</button>
    <span id="scanInfo" style="color:#94a3b8;font-size:12.5px;margin-left:8px"></span>
  </div>
</div>
<div class="main">
  <div class="left">
    <table><thead><tr><th>Стартап / Вакансия</th><th>Контакт</th><th>Почта</th><th>Статус</th></tr></thead><tbody id="tbody"></tbody></table>
  </div>
  <div class="right" id="sidePanel">
    <div style="font-weight:700;font-size:15px;color:#38bdf8" id="pCompany">Выбери стартап слева</div>
    <div style="font-size:12.5px;color:#cbd5e1" id="pMeta">—</div>
    <div class="bar" id="pLinks"></div>
    <div style="font-size:12px;color:#94a3b8;margin-top:4px">Готовое письмо (можно поправить перед копированием):</div>
    <textarea id="pPitch" placeholder="Нажми на любую строку слева..."></textarea>
    <div class="bar">
      <button class="btn-blue" onclick="copyCurrentPitch()">📋 Скопировать письмо</button>
      <button class="btn-go" onclick="markCurrent('SENT')">✅ Отправлено</button>
      <button onclick="markCurrent('SKIP')">⏭ Пропустить</button>
    </div>
  </div>
</div>
<div id="toast">Готово!</div>
<script>
let curFilter='ALL', leads=[], selId=null;
function toast(m){const t=document.getElementById('toast');t.textContent=m;t.style.display='block';setTimeout(()=>t.style.display='none',2200);}
function setFilter(f,b){curFilter=f;document.querySelectorAll('.btn-flt').forEach(x=>x.classList.remove('active'));b.classList.add('active');loadLeads();}
async function loadQuota(){
  const r=await fetch('/api/quota');const q=await r.json();
  const qb=document.getElementById('quotaBadge');
  qb.textContent=`Лимит сегодня: ${q.sent_today} / ${q.daily_limit}`;
  qb.style.color=q.sent_today>=q.daily_limit?'#f87171':'#38bdf8';
}
async function runAllScan(){
  const b=document.getElementById('scanBtn');b.disabled=true;b.textContent='⏳ Собираю стартапы...';
  try{
    const r=await fetch('/api/scan_all',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
    const d=await r.json();
    document.getElementById('scanInfo').textContent=`Новых стартапов: ${d.added}, добыто почт: ${d.enriched}`;
    toast(`Добавлено стартапов: ${d.added}`);
  }finally{b.disabled=false;b.textContent='🚀 Собрать стартапы + Email';loadLeads();}
}
async function runEnrich(){
  const b=document.getElementById('enrBtn');b.disabled=true;b.textContent='⏳ Парсю сайты...';
  try{
    const r=await fetch('/api/enrich',{method:'POST'});const d=await r.json();
    document.getElementById('scanInfo').textContent=`Проверено: ${d.checked}, добыто почт: ${d.enriched}`;
    toast(`Добыто почт: ${d.enriched}`);
  }finally{b.disabled=false;b.textContent='🌐 Добить сайты';loadLeads();}
}
async function loadLeads(){
  loadQuota();
  const r=await fetch('/api/leads?filter='+curFilter);
  leads=await r.json();
  document.getElementById('cAll').textContent=leads.length;
  renderTable();
  if(leads.length && !selId) selectLead(leads[0].id);
}
function renderTable(){
  const tb=document.getElementById('tbody');
  tb.innerHTML=leads.map(x=>`<tr class="${x.id===selId?'sel':''}" onclick="selectLead(${x.id})">
    <td><b>${x.company}</b><br><span style="color:#94a3b8;font-size:12px">${x.repo}</span></td>
    <td>${x.lead_name}</td>
    <td>${x.email?`<b style="color:#4ade80">${x.email}</b>`:'<span style="color:#64748b">нет</span>'}</td>
    <td><span class="badge st-${x.status}">${x.status}</span></td>
  </tr>`).join('');
}
async function selectLead(id){
  selId=id; renderTable();
  const x=leads.find(i=>i.id===id); if(!x) return;
  document.getElementById('pCompany').textContent=x.company;
  document.getElementById('pMeta').textContent=`${x.lead_name} · ${x.repo} (${x.topic})`;
  const links=[];
  if(x.website) links.push(`<a href="${x.website}" target="lead_ext" style="color:#38bdf8">🌐 Сайт стартапа</a>`);
  if(x.github && x.github!==x.website) links.push(`<a href="${x.github}" target="lead_ext" style="color:#38bdf8">🔗 Источник / GitHub</a>`);
  if(x.twitter) links.push(`<a href="${x.twitter}" target="lead_ext" style="color:#38bdf8">𝕏 Twitter</a>`);
  document.getElementById('pLinks').innerHTML=links.join(' · ') || 'Ссылок нет';
  const r=await fetch('/api/pitch/'+id);const d=await r.json();
  document.getElementById('pPitch').value=d.pitch;
}
async function copyCurrentPitch(){
  const txt=document.getElementById('pPitch').value;
  if(!txt) return;
  await navigator.clipboard.writeText(txt);
  toast('Письмо скопировано! Вставляй в Gmail.');
}
async function markCurrent(st){
  if(!selId) return;
  await fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:selId,status:st})});
  toast('Статус обновлен: '+st);
  selId=null;
  loadLeads();
}
loadLeads();
</script></body></html>"""
