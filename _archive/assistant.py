import os, json, shutil, ast
from pathlib import Path
from flask import Flask, request, jsonify, render_template_string
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()
app = Flask(__name__)

client = OpenAI(
    base_url="https://openrouter.ai",
    api_key=os.getenv("OPENROUTER_KEY"),
)

ALLOWED_EXT = {".py", ".gd", ".html", ".css", ".js", ".json"}
IGNORE_DIRS = {".git", ".godot", ".idea", "venv", ".venv", "__pycache__", ".backup"}

HTML_PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Локальный AI-редактор проектов</title>
<style>
  body { font-family: system-ui, sans-serif; background: #12141a; color: #e6e8ee; max-width: 760px; margin: 30px auto; padding: 0 16px; }
  input, textarea, button { width: 100%; box-sizing: border-box; margin-top: 8px; padding: 12px; border-radius: 8px; border: 1px solid #2d3240; background: #1b1e26; color: #fff; font-size: 15px; }
  button { background: #3b82f6; border: none; font-weight: bold; cursor: pointer; margin-top: 12px; }
  button:hover { background: #2563eb; }
  #recBtn { background: #ef4444; }
  #recBtn.recording { background: #10b981; }
  pre { background: #0d0f14; padding: 14px; border-radius: 8px; white-space: pre-wrap; border: 1px solid #262a36; }
</style>
</head>
<body>
  <h2>⚡ Локальный AI-редактор проектов (Claude)</h2>
  <label>Путь к папке проекта:</label>
  <input id="projPath" value="C:\\Projects\\chaosvale-3dddd">

  <label>Задача (напиши или надиктуй голосом):</label>
  <textarea id="prompt" rows="4" placeholder="Например: Увеличь скорость рывка игрока в 1.5 раза"></textarea>

  <button id="recBtn" onclick="toggleRec()">🎙 Включить микрофон (диктовка)</button>
  <button onclick="runTask()">🚀 Выполнить и заменить файлы</button>

  <h3>Результат:</h3>
  <pre id="log">Готов к работе...</pre>

<script>
const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
let recognition = null, isRec = false;

if (SpeechRec) {
  recognition = new SpeechRec();
  recognition.lang = 'ru-RU';
  recognition.continuous = true;
  recognition.interimResults = true;
  recognition.onresult = (e) => {
    let text = '';
    for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript;
    document.getElementById('prompt').value = text;
  };
  recognition.onerror = (e) => {
    document.getElementById('log').innerText = "⚠️ Ошибка микрофона: " + e.error;
  };
}

function toggleRec() {
  if (!recognition) {
    alert("Ваш браузер не поддерживает голосовой ввод. Используйте Google Chrome.");
    return;
  }
  const btn = document.getElementById('recBtn');
  if (!isRec) {
    recognition.start();
    isRec = true;
    btn.innerText = "⏹ Остановить диктовку";
    btn.classList.add('recording');
    document.getElementById('log').innerText = "🎙 Говорите задачу в микрофон...";
  } else {
    recognition.stop();
    isRec = false;
    btn.innerText = "🎙 Включить микрофон (диктовка)";
    btn.classList.remove('recording');
    document.getElementById('log').innerText = "✅ Текст записан. Проверь и нажми «Выполнить»!";
  }
}

async function runTask() {
  const log = document.getElementById('log');
  log.innerText = "🧠 Отправляю файлы в Claude и применяю правки...";
  const res = await fetch('/edit', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      project_dir: document.getElementById('projPath').value,
      task: document.getElementById('prompt').value
    })
  });
  const data = await res.json();
  log.innerText = data.status;
}
</script>
</body>
</html>
"""

def collect_files(root_dir: Path) -> dict:
    files = {}
    for p in root_dir.rglob("*"):
        if any(part in IGNORE_DIRS for part in p.parts):
            continue
        if p.is_file() and p.suffix.lower() in ALLOWED_EXT:
            rel = p.relative_to(root_dir).as_posix()
            files[rel] = p.read_text(encoding="utf-8", errors="ignore")
    return files

@app.route("/")
def index():
    return render_template_string(HTML_PAGE)

@app.route("/edit", methods=["POST"])
def edit():
    data = request.json
    root = Path(data["project_dir"])
    task = data["task"].strip()
    if not root.exists():
        return jsonify({"status": "❌ Папка проекта не найдена!"})
    if not task:
        return jsonify({"status": "❌ Введите или надиктуйте задачу!"})

    files = collect_files(root)
    sys_prompt = (
        "Ты опытный разработчик. Тебе передан словарь файлов проекта и задача пользователя. "
        "Верни СТРОГО валидный JSON формата: "
        '{"summary": "кратко что сделано", "files": {"путь/к/файлу": "ПОЛНЫЙ обновленный код файла"}}. '
        "Включай в JSON ТОЛЬКО изменённые или новые файлы. Никаких сокращений и комментариев вида '...остальной код...'!"
    )

    try:
        resp = client.chat.completions.create(
            model="anthropic/claude-3.7-sonnet",
            messages=[
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": f"Задача: {task}\n\nФайлы проекта:\n{json.dumps(files, ensure_ascii=False)}"}
            ],
            response_format={"type": "json_object"}
        )
        result = json.loads(resp.choices[0].message.content)
    except Exception as e:
        return jsonify({"status": f"❌ Ошибка запроса к API: {e}"})

    # Проверка синтаксиса для Python-файлов перед записью
    for rel_path, new_code in result.get("files", {}).items():
        if rel_path.endswith(".py"):
            try:
                ast.parse(new_code)
            except SyntaxError as se:
                return jsonify({"status": f"❌ Claude выдал синтаксическую ошибку в {rel_path} (строка {se.lineno}): {se.msg}. Файлы не тронуты!"})

    backup_dir = root / ".backup"
    backup_dir.mkdir(exist_ok=True)

    changed = []
    for rel_path, new_code in result.get("files", {}).items():
        target = root / rel_path
        if target.exists():
            shutil.copy2(target, backup_dir / target.name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(new_code, encoding="utf-8")
        changed.append(rel_path)

    return jsonify({"status": f"✅ Готово! {result.get('summary', '')}\nОбновлены файлы: {', '.join(changed)}\n(Бэкапы сохранены в .backup)"})

if __name__ == "__main__":
    app.run(port=5050, debug=False)
