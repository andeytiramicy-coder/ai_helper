def render_page() -> str:
    return """<!DOCTYPE html>
<html lang="ru">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Lead Radar — Startups & Indie Jobs</title>
  <style>
    body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: #0f172a; color: #e2e8f0; margin: 0; padding: 20px; }
    .container { max-width: 1100px; margin: 0 auto; }
    h1 { margin: 0 0 8px; font-size: 24px; color: #38bdf8; }
    .subtitle { color: #94a3b8; margin-bottom: 18px; font-size: 14px; }
    .controls { display: flex; flex-wrap: wrap; gap: 10px; margin-bottom: 18px; }
    button { background: #0284c7; color: #fff; border: none; padding: 10px 16px; border-radius: 8px; cursor: pointer; font-weight: 600; }
    button.secondary { background: #334155; }
    button:disabled { opacity: 0.6; cursor: wait; }
    .card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; margin-bottom: 12px; }
    .card-header { display: flex; justify-content: space-between; align-items: center; gap: 10px; margin-bottom: 6px; }
    .badge { background: #0f172a; color: #38bdf8; border: 1px solid #0284c7; padding: 2px 8px; border-radius: 6px; font-size: 12px; }
    .topic { font-weight: 700; font-size: 16px; color: #f8fafc; }
    .summary { font-size: 14px; color: #cbd5e1; line-height: 1.45; margin: 8px 0; }
    .actions { display: flex; gap: 10px; align-items: center; margin-top: 8px; }
    a { color: #38bdf8; text-decoration: none; font-size: 13px; }
    .pitch-box { margin-top: 10px; background: #0f172a; padding: 10px; border-radius: 6px; white-space: pre-wrap; font-size: 13px; border: 1px solid #475569; display: none; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Lead Radar — Стартапы и инди-вакансии</h1>
    <div class="subtitle">Источники: HN Who is hiring (Algolia), Work With Indies, Remotive API, Arbeitnow API (стек: Rust, Python, AI, LLM, Agent, Godot)</div>
    <div class="controls">
      <button id="btn-startups" onclick="runScan('startups')">Сканировать стартапы и инди-вакансии</button>
      <button id="btn-github" class="secondary" onclick="runScan('github')">Точечный поиск GitHub (stars 5..400)</button>
    </div>
    <div id="status" class="subtitle">Готово к запуску.</div>
    <div id="list"></div>
  </div>
  <script>
    async function loadLeads() {
      const res = await fetch('/api/leads');
      const data = await res.json();
      renderLeads(data.leads || []);
    }
    async function runScan(mode) {
      const b1 = document.getElementById('btn-startups');
      const b2 = document.getElementById('btn-github');
      const status = document.getElementById('status');
      b1.disabled = b2.disabled = true;
      status.textContent = mode === 'github'
        ? 'Идёт точечный поиск по GitHub...'
        : 'Идёт сбор из HN Who is hiring, Work With Indies, Remotive и Arbeitnow...';
      try {
        const res = await fetch('/api/scan?mode=' + encodeURIComponent(mode));
        const data = await res.json();
        status.textContent = 'Найдено лидов: ' + (data.count || 0);
        renderLeads(data.leads || []);
      } catch (e) {
        status.textContent = 'Ошибка сканирования: ' + e;
      } finally {
        b1.disabled = b2.disabled = false;
      }
    }
    function renderLeads(leads) {
      const list = document.getElementById('list');
      list.innerHTML = '';
      leads.forEach((item, idx) => {
        const div = document.createElement('div');
        div.className = 'card';
        div.innerHTML = `
          <div class="card-header">
            <span class="topic">${escapeHtml(item.topic || '')}</span>
            <span class="badge">${escapeHtml(item.source || '')}</span>
          </div>
          <div class="summary">${escapeHtml(item.summary || '')}</div>
          <div class="actions">
            <a href="${escapeAttr(item.url || '#')}" target="_blank" rel="noopener">Открыть источник ↗</a>
            <button class="secondary" onclick="makePitch(${idx})">Сгенерировать отклик</button>
          </div>
          <div id="pitch-${idx}" class="pitch-box"></div>
        `;
        div._lead = item;
        list.appendChild(div);
      });
    }
    async function makePitch(idx) {
      const cards = document.querySelectorAll('.card');
      const card = cards[idx];
      const box = document.getElementById('pitch-' + idx);
      box.style.display = 'block';
      box.textContent = 'Генерация...';
      const res = await fetch('/api/pitch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(card._lead)
      });
      const data = await res.json();
      box.textContent = data.pitch || '';
    }
    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }
    function escapeAttr(s) { return escapeHtml(s); }
    loadLeads();
  </script>
</body>
</html>"""
