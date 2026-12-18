DASHBOARD_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Lead Radar — Стартапы и инди-команды</title>
<style>
body{background:#0f172a;color:#e2e8f0;font-family:system-ui,sans-serif;margin:0;padding:18px;max-width:1280px;margin:auto}
.top{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:16px}
h1{margin:0;font-size:22px;color:#38bdf8}
.bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
button{background:#1e293b;color:#f8fafc;border:1px solid #334155;border-radius:8px;padding:8px 12px;font-size:13.5px;cursor:pointer;font-weight:600}
button:disabled{opacity:.6;cursor:not-allowed}
.btn-go{background:#16a34a;border-color:#22c55e}.btn-blue{background:#2563eb;border-color:#3b82f6}.btn-warn{background:#d97706;border-color:#f59e0b}
.btn-sm{padding:4px 8px;font-size:12px;margin-top:4px}
.btn-flt.active{background:#2563eb;border-color:#60a5fa}
.src-pill{background:#1e293b;border:1px solid #334155;border-radius:8px;padding:7px 11px;font-size:12.5px;color:#94a3b8}
table{width:100%;border-collapse:collapse;background:#1e293b;border-radius:10px;overflow:hidden;font-size:13.5px}
th,td{padding:10px 12px;border-bottom:1px solid #334155;text-align:left;vertical-align:top}
th{background:#020617;color:#94a3b8;font-weight:700}
a{color:#38bdf8;text-decoration:none}
.sum-box{margin-top:6px;padding:6px 8px;background:#0f172a;border-left:3px solid #38bdf8;border-radius:4px;font-size:12px;color:#cbd5e1;white-space:pre-line;max-width:440px}
.badge{padding:3px 8px;border-radius:12px;font-size:11.5px;font-weight:700}
.st-NEW{background:#1e3a8a;color:#bfdbfe}.st-SENT{background:#14532d;color:#bbf7d0}.st-SKIP{background:#334155;color:#cbd5e1}
.direct-tag{background:#14532d;color:#86efac;border:1px solid #22c55e;padding:2px 6px;border-radius:6px;font-size:11px;font-weight:700;display:inline-block;margin-bottom:4px}
#toast{position:fixed;right:18px;bottom:18px;background:#16a34a;color:#fff;padding:10px 16px;border-radius:8px;font-weight:600;display:none}
</style></head><body>
<div class="top">
  <h1>📡 Lead Radar — Стартапы и инди-вакансии</h1>
  <div class="bar">
    <span class="src-pill">HN · Remote OK · WWR · Work With Indies · Remotive · Arbeitnow</span>
    <button id="scanBtn" class="btn-go" onclick="runScan()">🚀 Собрать стартапы и инди</button>
    <button class="btn-warn" onclick="copyLogs()">📄 Лог сканера</button>
  </div>
</div>
<div class="bar" style="margin-bottom:12px">
  <button class="btn-flt active" data-f="ALL" onclick="setFilter('ALL',this)">Все (<span id="cAll">0</span>)</button>
  <button class="btn-flt" data-f="DIRECT" onclick="setFilter('DIRECT',this)">🎯 Прямой контакт</button>
  <button class="btn-flt" data-f="EMAIL" onclick="setFilter('EMAIL',this)">✉️ С почтой</button>
  <button class="btn-flt" data-f="SENT" onclick="setFilter('SENT',this)">✅ Отправлено</button>
  <span id="scanInfo" style="color:#38bdf8;font-size:13px;margin-left:8px;font-weight:600"></span>
</div>
<table><thead><tr>
  <th>Компания / Роль / Описание</th><th>Лид</th><th>Прямые контакты</th><th>Статус</th><th>Действия</th>
</tr></thead><tbody id="tbody"></tbody></table>
<div id="toast">Скопировано в буфер!</div>
<script>
let curFilter = 'ALL', pollTimer = null;
function esc(s){ return String(s||'').replace(/[&<>"]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function toast(msg){ const t=document.getElementById('toast'); t.textContent=msg; t.style.display='block'; setTimeout(()=>t.style.display='none',2400); }
function setFilter(f, btn){ curFilter=f; document.querySelectorAll('.btn-flt').forEach(b=>b.classList.remove('active')); btn.classList.add('active'); loadLeads(); }
function setBtnsDisabled(v){
  const b=document.getElementById('scanBtn');
  b.disabled=v;
  b.textContent=v?'⏳ Собираю вакансии...':'🚀 Собрать стартапы и инди';
}
async function copyText(txt, label){
  await navigator.clipboard.writeText(txt);
  toast(label || 'Скопировано!');
}
async function copyLogs(){
  const r=await fetch('/api/logs?lines=150');
  const txt=await r.text();
  await copyText(txt, 'Лог сканера скопирован!');
}
function startPolling(){
  if(pollTimer) return;
  pollTimer=setInterval(async ()=>{
    try{
      const r=await fetch('/api/scan_status'); const st=await r.json();
      const info=document.getElementById('scanInfo');
      info.textContent=st.stage||'';
      info.style.color=(st.stage||'').includes('Ошибка')?'#f87171':'#38bdf8';
      if(st.running){
        setBtnsDisabled(true);
      }else{
        clearInterval(pollTimer); pollTimer=null;
        setBtnsDisabled(false);
        loadLeads();
      }
    }catch(e){}
  }, 1200);
}
async function runScan(){
  setBtnsDisabled(true);
  await fetch('/api/scan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({only_github:false})});
  startPolling();
}
async function loadLeads(){
  const r=await fetch('/api/leads?filter='+curFilter);
  const rows=await r.json();
  document.getElementById('cAll').textContent=rows.length;
  const tb=document.getElementById('tbody');
  tb.innerHTML=rows.map(x=>{
    const isDirect = Boolean(x.email || x.twitter);
    const badgeDirect = isDirect ? `<div class="direct-tag">🎯 Прямой контакт</div>` : '';
    const emailHtml = x.email ? `<div>✉️ <b>${esc(x.email)}</b> <button class="btn-sm" onclick="copyText('${esc(x.email)}','Email скопирован!')">📋</button></div>` : '';
    const twHtml = x.twitter ? `<div><a href="${esc(x.twitter)}" target="_blank">X / Twitter</a> <button class="btn-sm" onclick="copyText('${esc(x.twitter)}','Ссылка X скопирована!')">📋</button></div>` : '';
    const links=[
      x.website?`<a href="${esc(x.website)}" target="_blank">Сайт / Вакансия</a>`:'',
      x.github && x.github!==x.website?`<a href="${esc(x.github)}" target="_blank">Пост</a>`:''
    ].filter(Boolean).join(' · ');
    const sumHtml=x.summary?`<div class="sum-box">${esc(x.summary)}</div>`:'';
    return `<tr>
      <td><b>${esc(x.company)}</b><br><span style="color:#94a3b8">${esc(x.repo)} · ${esc(x.topic)}</span>${sumHtml}</td>
      <td>${esc(x.lead_name)}</td>
      <td>${badgeDirect}${emailHtml}${twHtml}<div>${links||'—'}</div></td>
      <td><span class="badge st-${esc(x.status)}">${esc(x.status)}</span></td>
      <td>
        <button class="btn-blue" onclick="copyPitch(${x.id})">📋 Письмо</button>
        <button class="btn-go" onclick="setStatus(${x.id},'SENT')">✅ Отправил</button>
        <button onclick="setStatus(${x.id},'SKIP')">⏭</button>
      </td></tr>`;
  }).join('');
}
async function copyPitch(id){
  const r=await fetch('/api/pitch/'+id); const d=await r.json();
  await copyText(d.pitch, 'Письмо скопировано! Вставь и отправь вручную.');
}
async function setStatus(id, status){
  await fetch('/api/status',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id,status})});
  loadLeads();
}
loadLeads();
startPolling();
</script></body></html>"""
