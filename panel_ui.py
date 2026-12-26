import json
from i18n import get_lang, t

_PANEL_TEMPLATE = """<!doctype html>
<html lang="__LANG__"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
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
<h2>🏭 __PANEL_TITLE__</h2>
<div class="card">
  <div class="row">
    <select id="projSelect" onchange="switchProj()"></select>
    <input id="newProjName" placeholder="__NEW_PROJ_PH__" style="flex:1;min-width:120px">
    <button class="btn-blue" onclick="createProj()">+ __BTN_CREATE__</button>
  </div>
  <div class="row">
    <span id="statusBadge" class="badge">...</span>
    <button class="btn-go" onclick="api('resume')">▶️ __BTN_START__</button>
    <button class="btn-stop" onclick="api('pause')">⏸ __BTN_PAUSE__</button>
    <button class="btn-warn" onclick="api('reset_task')">🔄 __BTN_RESET__</button>
    <button onclick="api('git_undo')">↩️ __BTN_UNDO__</button>
    <button onclick="api('restart')">⚡ __BTN_RESTART__</button>
    <button onclick="api('reset_device')" title="__RESET_DEV_TITLE__">🔓 __BTN_RESET_DEV__</button>
  </div>
  <div class="row">
    <input id="gitRemote" placeholder="__GIT_REMOTE_PH__" style="flex:2;min-width:160px">
    <button class="btn-blue" onclick="gitPush()">☁️ Git Push</button>
    <button class="btn-warn" onclick="api('git_push_all')">🚀 __BTN_COMMIT_ALL__</button>
    <a id="zipLink" href="/api/zip" style="text-decoration:none"><button type="button" class="btn-go">📦 __BTN_ZIP__</button></a>
  </div>
  <div id="curTask" style="font-size:12.5px;color:#ffa657;margin-top:4px"></div>
  <div id="workersBar" class="row" style="margin-top:8px;font-size:12px"></div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">💬 __MANAGER_HDR__</div>
  <textarea id="clientMsg" rows="3" placeholder="__CLIENT_MSG_PH__"></textarea>
  <div class="row" style="margin-top:6px">
    <button class="btn-blue" onclick="askManager()">✨ __BTN_ASK_MGR__</button>
    <button onclick="copyManager()">📋 __BTN_COPY_ANS__</button>
  </div>
  <textarea id="managerOut" rows="5" placeholder="__MGR_OUT_PH__" style="margin-top:6px;color:#a5d6ff"></textarea>
</div>

<div id="tasksCard" class="card">
  <div style="margin-bottom:6px;font-weight:600">📋 __TASKS_HDR__</div>
  <textarea id="tasksBox" rows="5" placeholder="__TASKS_PH__"></textarea>
  <div class="row" style="margin-top:8px">
    <button id="saveTasksBtn" class="btn-go" onclick="saveTasks()">💾 __BTN_SAVE_QUEUE__</button>
    <button class="btn-blue" onclick="loadState()">🔃 __BTN_REFRESH__</button>
  </div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">♻️ __OPT_HDR__</div>
  <div class="row">
    <select id="fileSelect" style="flex:1;min-width:150px"></select>
    <button class="btn-blue" onclick="openFile()">👁 __BTN_CODE__</button>
    <input id="improveNote" placeholder="__OPT_PH__" style="flex:2;min-width:150px">
    <button class="btn-warn" onclick="queueImprove()">♻️ __BTN_REWRITE__</button>
  </div>
  <div id="editorWrap" style="display:none;margin-top:8px">
    <textarea id="fileEditor" rows="9"></textarea>
    <div class="row" style="margin-top:6px">
      <button class="btn-go" onclick="saveFile()">💾 __BTN_SAVE_FILE__</button>
      <button onclick="document.getElementById('editorWrap').style.display='none'">✖ __BTN_CLOSE__</button>
    </div>
  </div>
</div>

<div class="card">
  <div style="margin-bottom:6px;font-weight:600">📟 __LOGS_HDR__</div>
  <div id="logsBox" class="logs"></div>
</div>

<script>
const P_I18N = __JS_I18N__;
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
  sb.textContent = d.paused ? P_I18N.paused : (d.current_task ? P_I18N.working : P_I18N.ready);
  sb.style.background = d.paused ? '#da3633' : (d.current_task ? '#1f6feb' : '#238636');
  document.getElementById('curTask').textContent = d.current_task ? (P_I18N.in_progress + ': ' + d.current_task) : P_I18N.queue_free;
  const wb = document.getElementById('workersBar');
  const ws = d.workers || [];
  wb.innerHTML = ws.length
    ? ws.map(w => {
        const ico = w.status === 'busy' ? '⚡' : (w.status === 'cooldown' ? '⏳' : '🟢');
        return `<span class="badge" style="background:#21262d;border:1px solid #30363d">${ico} ${w.provider} (${w.status})</span>`;
      }).join('')
    : `<span style="color:#8b949e">${P_I18N.no_workers}</span>`;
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
  const note = document.getElementById('improveNote').value.trim() || P_I18N.default_opt;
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

def render_panel_html() -> str:
    html = _PANEL_TEMPLATE
    js_i18n = {
        "paused": t("panel.js_paused", "⏸ PAUSED"),
        "working": t("panel.js_working", "⚡ WORKING"),
        "ready": t("panel.js_ready", "🟢 READY"),
        "in_progress": t("panel.js_in_progress", "In progress"),
        "queue_free": t("panel.js_queue_free", "Queue is empty"),
        "no_workers": t("panel.js_no_workers", "No browser workers connected"),
        "default_opt": t("panel.js_default_opt", "optimize code, remove duplication, speed up execution, and make it cleaner"),
    }
    repl = {
        "__LANG__": get_lang().lower(),
        "__PANEL_TITLE__": t("panel.title", "AI Code Factory v20 — Mobile Studio"),
        "__NEW_PROJ_PH__": t("panel.new_proj_ph", "New project..."),
        "__BTN_CREATE__": t("panel.btn_create", "Create"),
        "__BTN_START__": t("panel.btn_start", "Start"),
        "__BTN_PAUSE__": t("panel.btn_pause", "Pause"),
        "__BTN_RESET__": t("panel.btn_reset", "Reset"),
        "__BTN_UNDO__": t("panel.btn_undo", "Undo"),
        "__BTN_RESTART__": t("panel.btn_restart", "Restart"),
        "__RESET_DEV_TITLE__": t("panel.reset_dev_title", "Reset iPhone device binding"),
        "__BTN_RESET_DEV__": t("panel.btn_reset_dev", "Reset iPhone"),
        "__GIT_REMOTE_PH__": t("panel.git_remote_ph", "GitHub URL (once for a new repo)..."),
        "__BTN_COMMIT_ALL__": t("panel.btn_commit_all", "Commit ALL"),
        "__BTN_ZIP__": t("panel.btn_zip", "Client ZIP"),
        "__MANAGER_HDR__": t("panel.manager_hdr", "AI Client Manager (replies + task plan):"),
        "__CLIENT_MSG_PH__": t("panel.client_msg_ph", "Paste client message or spec here..."),
        "__BTN_ASK_MGR__": t("panel.btn_ask_mgr", "Generate reply & plan"),
        "__BTN_COPY_ANS__": t("panel.btn_copy_ans", "Copy reply"),
        "__JS_I18N__": json.dumps(js_i18n, ensure_ascii=False),
    }
    for k, v in repl.items():
        html = html.replace(k, str(v))
    return html

PANEL_HTML = render_panel_html()
