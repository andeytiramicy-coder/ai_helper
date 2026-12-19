PANEL_HTML = """<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#0f1115"><meta name="apple-mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.json"><title>AI Code Factory</title>
<style>
body{background:#0f1115;color:#e6edf3;font-family:system-ui,sans-serif;margin:0;padding:12px;max-width:960px;margin:auto}
h2{margin:0 0 10px;color:#58a6ff;font-size:18px}
.row{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;align-items:center}
select,input,textarea,button{background:#161b22;color:#e6edf3;border:1px solid #30363d;border-radius:8px;padding:8px 11px;font-size:13.5px}
textarea{width:100%;box-sizing:border-box;font-family:monospace;line-height:1.4}
button{cursor:pointer;font-weight:600}
.btn-go{background:#238636;border-color:#2ea043}.btn-stop{background:#da3633;border-color:#f85149}
.btn-blue{background:#1f6feb;border-color:#388bfd}.btn-warn{background:#9e6a03;border-color:#d29922}
.card{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:11px;margin-bottom:10px}
.logs{background:#090b0e;border:1px solid #21262d;border-radius:8px;padding:10px;height:190px;overflow-y:auto;font-family:monospace;font-size:12px;white-space:pre-wrap;color:#7ee787}
.badge{padding:4px 10px;border-radius:20px;font-size:12px;font-weight:700}
</style></head><body>
<h2>🏭 AI Code Factory v20 — Мобильная студия</h2>
<div class="card">
  <div class="row">
    <select id="projSelect" onchange="switchProj()"></select>
    <input id="newProjName" placeholder="Новый проект..." style="flex:1;min-width:120px">
    <button class="btn-blue" onclick="createProj()">+ Создать</button>
  </div>
  <div class="row">
    <span id="statusBadge" class="badge">...</span>
    <button class="btn-go" onclick="api('resume')">▶️ Старт</button>
    <button class="btn-stop" onclick="api('pause')">⏸ Пауза</button>
    <button class="btn-warn" onclick="api('reset_task')">🔄 Сброс</button>
    <button onclick="api('git_undo')">↩️ Откат</button>
    <button onclick="api('restart')">⚡ Рестарт</button>
    <button onclick="api('reset_device')" title="Сбросить привязку iPhone">🔓 Сброс iPhone</button>
  </div>
  <div class="row">
    <input id="gitRemote" placeholder="GitHub URL (один раз для нового репо)..." style="flex:2;min-width:160px">
    <button class="btn-blue" onclick="gitPush()">☁️ Git Push</button>
    <button class="btn-warn" onclick="api('git_push_all')">🚀 Закоммитить ВСЁ</button>
    <a id="zipLink" href="/api/zip" style="text-decoration:none"><button type="button" class="btn-go">📦 ZIP клиенту</button></a>
  </div>
  <div id="curTask" style="font-size:12.5px;color:#ffa657;margin-top:4px"></div>
  <div id="workersBar" class="row" style="margin-top:8px;font-size:12px"></div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">💬 ИИ-Менеджер клиентов (ответы + план задач):</div>
  <textarea id="clientMsg" rows="3" placeholder="Вставь сюда сообщение или ТЗ от клиента..."></textarea>
  <div class="row" style="margin-top:6px">
    <button class="btn-blue" onclick="askManager()">✨ Сгенерировать ответ и план</button>
    <button onclick="copyManager()">📋 Скопировать ответ</button>
  </div>
  <textarea id="managerOut" rows="5" placeholder="Здесь появится готовый ответ клиенту и список задач..." style="margin-top:6px;color:#a5d6ff"></textarea>
</div>

<div id="tasksCard" class="card">
  <div style="margin-bottom:6px;font-weight:600">📋 Очередь задач (только для ai_helper):</div>
  <textarea id="tasksBox" rows="5" placeholder="Впиши задачи..."></textarea>
  <div class="row" style="margin-top:8px">
    <button id="saveTasksBtn" class="btn-go" onclick="saveTasks()">💾 Сохранить очередь</button>
    <button class="btn-blue" onclick="loadState()">🔃 Обновить</button>
  </div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">♻️ Оптимизация / Ручная правка файла:</div>
  <div class="row">
    <select id="fileSelect" style="flex:1;min-width:150px"></select>
    <button class="btn-blue" onclick="openFile()">👁 Код</button>
    <input id="improveNote" placeholder="Что оптимизировать..." style="flex:2;min-width:150px">
    <button class="btn-warn" onclick="queueImprove()">♻️ Переписать ИИ</button>
  </div>
  <div id="editorWrap" style="display:none;margin-top:8px">
    <textarea id="fileEditor" rows="9"></textarea>
    <div class="row" style="margin-top:6px">
      <button class="btn-go" onclick="saveFile()">💾 Сохранить файл</button>
      <button onclick="document.getElementById('editorWrap').style.display='none'">✖ Закрыть</button>
    </div>
  </div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">📟 Логи выполнения:</div>
  <div id="logsBox" class="logs"></div>
</div>

<script>
const _p = new URLSearchParams(location.search);
const _urlPin = _p.get('pin') || _p.get('dev');
if (_urlPin) localStorage.setItem('auth_pin', _urlPin);
const DEV = _urlPin || localStorage.getItem('auth_pin') || '';
if (DEV) {
  document.getElementById('zipLink').href = '/api/zip?dev=' + encodeURIComponent(DEV);
  document.querySelectorAll('a[href="/screen"]').forEach(a => a.href = '/screen?dev=' + encodeURIComponent(DEV));
}
function hdrs(){ return {'Content-Type':'application/json', 'X-Dev-Token': DEV}; }
async function api(act, body={}) {
  const r = await fetch('/api/' + act, {method:'POST', headers:hdrs(), body:JSON.stringify(body)});
  loadState(); return r.json();
}
async function loadState() {
  const r = await fetch('/api/state', {headers:{'X-Dev-Token': DEV}}); if(!r.ok) return;
  const d = await r.json();
  const ps = document.getElementById('projSelect');
  ps.innerHTML = d.projects.map(p => `<option value="${p}" ${p===d.active?'selected':''}>📂 ${p}</option>`).join('');
  const fs = document.getElementById('fileSelect'); const curF = fs.value;
  fs.innerHTML = d.files.map(f => `<option value="${f}" ${f===curF?'selected':''}>${f}</option>`).join('');
  const isHelper = d.active === 'ai_helper';
  document.getElementById('tasksCard').style.display = isHelper ? 'block' : 'none';
  const tb = document.getElementById('tasksBox');
  if (document.activeElement !== tb) tb.value = d.tasks;
  const mo = document.getElementById('managerOut');
  if (d.manager_ans && document.activeElement !== mo) mo.value = d.manager_ans;
  const sb = document.getElementById('statusBadge');
  sb.textContent = d.paused ? '⏸ ПАУЗА' : (d.current_task ? '⚡ РАБОТАЕТ' : '🟢 ГОТОВ');
  sb.style.background = d.paused ? '#da3633' : (d.current_task ? '#1f6feb' : '#238636');
  document.getElementById('curTask').textContent = d.current_task ? 'В работе: ' + d.current_task : 'Очередь свободна';
  const wb = document.getElementById('workersBar');
  const ws = d.workers || [];
  wb.innerHTML = ws.length
    ? ws.map(w => {
        const ico = w.status === 'busy' ? '⚡' : (w.status === 'cooldown' ? '⏳' : '🟢');
        return `<span class="badge" style="background:#21262d;border:1px solid #30363d">${ico} ${w.provider} (${w.status})</span>`;
      }).join('')
    : '<span style="color:#8b949e">Браузерные воркеры не подключены</span>';
  const lb = document.getElementById('logsBox');
  lb.textContent = d.logs.join('\\n'); lb.scrollTop = lb.scrollHeight;
}
function switchProj(){ api('switch_proj', {name: document.getElementById('projSelect').value}); }
function createProj(){ const n = document.getElementById('newProjName').value.trim(); if(n){ api('create_proj', {name: n}); document.getElementById('newProjName').value=''; } }
function saveTasks(){ api('save_tasks', {tasks: document.getElementById('tasksBox').value}); }
function gitPush(){ api('git_push', {remote: document.getElementById('gitRemote').value}); }
function askManager(){ const t = document.getElementById('clientMsg').value.trim(); if(t){ api('ask_manager', {text: t}); } }
function copyManager(){ navigator.clipboard.writeText(document.getElementById('managerOut').value); }
function queueImprove(){
  const f = document.getElementById('fileSelect').value;
  const note = document.getElementById('improveNote').value.trim() || 'оптимизируй код, убери дублирование, ускорь работу и сделай чище';
  if(f){ api('improve_file', {file: f, note: note}); document.getElementById('improveNote').value=''; }
}
async function openFile(){
  const f = document.getElementById('fileSelect').value; if(!f) return;
  const d = await api('read_file', {file: f});
  if(d.content !== undefined){ document.getElementById('fileEditor').value = d.content; document.getElementById('editorWrap').style.display='block'; }
}
async function saveFile(){ await api('write_file', {file: document.getElementById('fileSelect').value, content: document.getElementById('fileEditor').value}); }
loadState(); setInterval(loadState, 2000);
</script></body></html>"""
