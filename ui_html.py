DASHBOARD_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Radar v2 — Коммерческие стартапы</title>
<style>
*{box-sizing:border-box}
body{background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;height:100vh;display:flex;flex-direction:column}
.top{display:flex;justify-content:space-between;align-items:center;padding:10px 16px;background:#020617;border-bottom:1px solid #1e293b;gap:8px;flex-wrap:wrap}
h1{margin:0;font-size:18px;color:#38bdf8}
.bar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
button,textarea{background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:7px 11px;font-size:13px}
button{cursor:pointer;font-weight:600}
.btn-go{background:#16a34a;border-color:#22c55e}.btn-blue{background:#2563eb;border-color:#3b82f6}.btn-warn{background:#d97706;border-color:#f59e0b}
.btn-flt.active{background:#2563eb;border-color:#60a5fa}
.main{flex:1;display:flex;overflow:hidden}
.left{flex:1;overflow-y:auto;padding:10px}
.right{width:490px;background:#1e293b;border-left:1px solid #334155;display:flex;flex-direction:column;padding:12px;gap:8px;overflow-y:auto}
table{width:100%;border-collapse:collapse;background:#1e293b;border-radius:8px;overflow:hidden;font-size:13px}
th,td{padding:8px 10px;border-bottom:1px solid #334155;text-align:left}
th{background:#020617;color:#94a3b8;position:sticky;top:0}
tr:hover{background:#263349;cursor:pointer}
tr.sel{background:#1e3a8a}
.badge{padding:2px 7px;border-radius:10px;font-size:11px;font-weight:700}
.st-NEW{background:#1e3a8a;color:#bfdbfe}.st-SENT{background:#14532d;color:#bbf7d0}.st-SKIP{background:#334155;color:#cbd5e1}
textarea{width:100%;height:190px;font-family:monospace;line-height:1.4;resize:vertical}
#toast{position:fixed;right:18px;bottom:18px;background:#16a34a;color:#fff;padding:10px 16px;border-radius:8px;font-weight:600;display:none;z-index:99}
</style></head><body>
<div class="top">
  <h1>📡 Lead Radar v2 — Коммерческие стартапы (с переводом)</h1>
  <div class="bar">
    <span id="quotaBadge" style="background:#1e293b;border:1px solid #334155;padding:6px 10px;border-radius:8px;color:#38bdf8;font-weight:700">Лимит: 0 / 12</span>
    <button id="scanBtn" class="btn-go" onclick="runAllScan()">🚀 Собрать стартапы + Email</button>
    <button id="enrBtn" class="btn-warn" onclick="runEnrich()">🌐 Добить сайты</button>
  </div>
</div>
<div class="top" style="background:#0f172a;padding:7px 16px">
  <div class="bar">
    <button class="btn-flt active" onclick="setFilter('ALL',this)">Все (<span id="cAll">0</span>)</button>
    <button class="btn-flt" onclick="setFilter('EMAIL',this)">✉️ С почтой</button>
    <button class="btn-flt" onclick="setFilter('SENT',this)">✅ Отправлено</button>
    <span id="scanInfo" style="color:#4ade80;font-size:13px;font-weight:600;margin-left:8px">Готов к поиску</span>
  </div>
</div>
<div class="main">
  <div class="left">
    <table><thead><tr><th>Стартап / Роль</th><th>Контакт</th><th>Почта</th><th>Статус</th></tr></thead><tbody id="tbody"></tbody></table>
  </div>
  <div class="right">
    <div style="font-weight:700;font-size:16px;color:#38bdf8" id="pCompany">Выбери стартап слева</div>
    <div style="font-size:12.5px;color:#cbd5e1" id="pMeta">—</div>
    <div id="pSummary" style="background:#0f172a;border:1px solid #334155;border-radius:8px;padding:10px;font-size:13px;line-height:1.45;color:#f1f5f9;max-height:220px;overflow-y:auto;white-space:pre-wrap">Здесь появится русский перевод описания стартапа...</div>
    <div style="font-size:12px;color:#94a3b8">Готовое письмо (можно поправить перед копированием):</div>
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
let curFilter='ALL', leads=[], selId=null, pollTimer=null;
function toast(m){const t=document.getElementById('toast');t.textContent=m;t.style.display='block';setTimeout(()=>t.style.display='none',2400);}
function setFilter(f,b){curFilter=f;document.querySelectorAll('.btn-flt').forEach(x=>x.classList.remove('active'));b.classList.add('active');loadLeads();}
async function loadQuota(){
  const r=await fetch('/api/quota');const q=await r.json();
  document.getElementById('quotaBadge').textContent=`Лимит: ${q.sent_today} / ${q.daily_limit}`;
}
async function pollStatus(){
  const r=await fetch('/api/scan_status');const s=await r.json();
  const inf=document.getElementById('scanInfo'), b=document.getElementById('scanBtn');
  inf.textContent=s.stage;
  if(s.running){b.disabled=true;b.textContent='⏳ Собираю и перевожу (Live)...';await loadLeads();}
  else{b.disabled=false;b.textContent='🚀 Собрать стартапы + Email';if(pollTimer){clearInterval(pollTimer);pollTimer=null;await loadLeads();toast(s.stage);}}
}
async function runAllScan(){
  await fetch('/api/scan_all',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({})});
  if(!pollTimer) pollTimer=setInterval(pollStatus,1500);
  pollStatus();
}
async function runEnrich(){
  const b=document.getElementById('enrBtn');b.disabled=true;b.textContent='⏳ Парсю сайты...';
  try{const r=await fetch('/api/enrich',{method:'POST'});const d=await r.json();toast(`Добыто почт: ${d.enriched}`);}
  finally{b.disabled=false;b.textContent='🌐 Добить сайты';loadLeads();}
}
async function loadLeads(){
  loadQuota();
  const r=await fetch('/api/leads?filter='+curFilter);leads=await r.json();
  document.getElementById('cAll').textContent=leads.length;
  renderTable();
  if(leads.length && !selId) selectLead(leads[0].id);
}
function renderTable(){
  document.getElementById('tbody').innerHTML=leads.map(x=>`<tr class="${x.id===selId?'sel':''}" onclick="selectLead(${x.id})">
    <td><b>${x.company}</b><br><span style="color:#94a3b8;font-size:12px">${x.repo}</span></td>
    <td>${x.lead_name}</td>
    <td>${x.email?`<b style="color:#4ade80">${x.email}</b>`:'<span style="color:#64748b">нет</span>'}</td>
    <td><span class="badge st-${x.status}">${x.status}</span></td>
  </tr>`).join('');
}
async function selectLead(id){
  selId=id;renderTable();
  const x=leads.find(i=>i.id===id);if(!x)return;
  document.getElementById('pCompany').textContent=x.company;
  document.getElementById('pMeta').textContent=`${x.lead_name} · ${x.repo} (${x.topic})`;
  document.getElementById('pSummary').textContent=x.summary||x.repo||'Описание загружается...';
  const r=await fetch('/api/pitch/'+id);const d=await r.json();
  document.getElementById('pPitch').value=d.pitch;
}
async function copyCurrentPitch(){
  const t=document.getElementById('pPitch').value;if(!t)return;
  await navigator.clipboard.writeText(t);toast('Письмо скопировано!');
}
async function markCurrent(st){
  if(!selId)return;
  await fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:selId,status:st})});
  selId=null;loadLeads();
}
loadLeads();
</script></body></html>"""
