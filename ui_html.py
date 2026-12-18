DASHBOARD_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Radar — Поиск тимлидов</title>
<style>
body{background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;padding:18px;max-width:1280px;margin:auto}
.top{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:16px}
h1{margin:0;font-size:22px;color:#38bdf8}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
input,button{background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:8px 12px;font-size:13.5px}
button{cursor:pointer;font-weight:600}
.btn-go{background:#16a34a;border-color:#22c55e}.btn-blue{background:#2563eb;border-color:#3b82f6}.btn-warn{background:#d97706;border-color:#f59e0b}
.btn-flt.active{background:#2563eb;border-color:#60a5fa}
table{width:100%;border-collapse:collapse;background:#1e293b;border-radius:10px;overflow:hidden;font-size:13.5px}
th,td{padding:10px 12px;border-bottom:1px solid #334155;text-align:left;vertical-align:top}
th{background:#020617;color:#94a3b8;font-weight:700}
a{color:#38bdf8;text-decoration:none}
.badge{padding:3px 8px;border-radius:12px;font-size:11.5px;font-weight:700}
.st-NEW{background:#1e3a8a;color:#bfdbfe}.st-SENT{background:#14532d;color:#bbf7d0}.st-SKIP{background:#334155;color:#cbd5e1}
#toast{position:fixed;right:18px;bottom:18px;background:#16a34a;color:#fff;padding:10px 16px;border-radius:8px;font-weight:600;display:none}
</style></head><body>
<div class="top">
  <h1>📡 Lead Radar — Прямой выход на тимлидов</h1>
  <div class="bar">
    <input id="topics" value="fastapi, llm-agent, ai-automation, python-backend" style="width:290px" placeholder="Темы через запятую">
    <button id="scanBtn" class="btn-go" onclick="runScan()">🚀 Запустить поиск лидов</button>
  </div>
</div>
<div class="bar" style="margin-bottom:12px">
  <button class="btn-flt active" data-f="ALL" onclick="setFilter('ALL',this)">Все (<span id="cAll">0</span>)</button>
  <button class="btn-flt" data-f="EMAIL" onclick="setFilter('EMAIL',this)">✉️ С почтой</button>
  <button class="btn-flt" data-f="SENT" onclick="setFilter('SENT',this)">✅ Отправлено</button>
  <span id="scanInfo" style="color:#94a3b8;font-size:13px;margin-left:8px"></span>
</div>
<table><thead><tr>
  <th>Компания / Репо</th><th>Тимлид</th><th>Контакты</th><th>Статус</th><th>Действия</th>
</tr></thead><tbody id="tbody"></tbody></table>
<div id="toast">Скопировано в буфер!</div>
<script>
let curFilter = 'ALL', leadsCache = {};
function toast(msg){ const t=document.getElementById('toast'); t.textContent=msg; t.style.display='block'; setTimeout(()=>t.style.display='none',2200); }
function setFilter(f, btn){ curFilter=f; document.querySelectorAll('.btn-flt').forEach(b=>b.classList.remove('active')); btn.classList.add('active'); loadLeads(); }
async function runScan(){
  const btn=document.getElementById('scanBtn'); btn.disabled=true; btn.textContent='⏳ Сканирую GitHub...';
  const topics=document.getElementById('topics').value;
  try{
    const r=await fetch('/api/scan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topics})});
    const d=await r.json();
    document.getElementById('scanInfo').textContent=`Добавлено: ${d.added}, обновлено: ${d.updated}`;
    toast(`Найдено новых: ${d.added}`);
  }finally{ btn.disabled=false; btn.textContent='🚀 Запустить поиск лидов'; loadLeads(); }
}
async function loadLeads(){
  const r=await fetch('/api/leads?filter='+curFilter);
  const rows=await r.json();
  document.getElementById('cAll').textContent=rows.length;
  leadsCache={};
  const tb=document.getElementById('tbody');
  tb.innerHTML=rows.map(x=>{
    leadsCache[x.id]=x;
    const links=[
      x.email?`<div>✉️ <b>${x.email}</b></div>`:'',
      x.twitter?`<a href="${x.twitter}" target="_blank">X/Twitter</a>`:'',
      x.website?`<a href="${x.website}" target="_blank">Сайт</a>`:'',
      x.github?`<a href="${x.github}" target="_blank">GitHub</a>`:''
    ].filter(Boolean).join(' · ');
    return `<tr>
      <td><b>${x.company}</b><br><span style="color:#94a3b8">${x.repo} · #${x.topic}</span></td>
      <td>${x.lead_name}</td>
      <td>${links||'—'}</td>
      <td><span class="badge st-${x.status}">${x.status}</span></td>
      <td>
        <button class="btn-blue" onclick="copyPitch(${x.id})">📋 Скопировать письмо</button>
        <button class="btn-go" onclick="setStatus(${x.id},'SENT')">✅ Отправлено</button>
        <button onclick="setStatus(${x.id},'SKIP')">⏭</button>
      </td></tr>`;
  }).join('');
}
async function copyPitch(id){
  const r=await fetch('/api/pitch/'+id); const d=await r.json();
  await navigator.clipboard.writeText(d.pitch);
  toast('Письмо скопировано! Вставь в почту и отправь.');
}
async function setStatus(id, status){
  await fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,status})});
  loadLeads();
}
loadLeads();
</script></body></html>"""
