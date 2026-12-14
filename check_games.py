from pathlib import Path
import json
import re

ROOT = Path(r"C:\Projects")

def inspect_projects() -> dict:
    games: list[dict] = []
    twilight: list[dict] = []

    if not ROOT.exists():
        print(f"Папка {ROOT} не найдена")
        return {"games": [], "twilight": []}

    for d in sorted(ROOT.iterdir()):
        if not d.is_dir() or d.name.startswith("."):
            continue
        pg = d / "project.godot"
        if pg.exists():
            txt = pg.read_text(encoding="utf-8", errors="ignore")
            m_name = re.search(r'config/name="([^"]+)"', txt)
            m_main = re.search(r'run/main_scene="([^"]+)"', txt)
            is_3d = ("Node3D" in txt or "3d/" in txt or len(list(d.rglob("*.glb"))) > 0 or len(list(d.rglob("*.obj"))) > 0)
            if not is_3d:
                for tscn in list(d.rglob("*.tscn"))[:15]:
                    t_body = tscn.read_text(encoding="utf-8", errors="ignore")
                    if "Node3D" in t_body or "Camera3D" in t_body or "CharacterBody3D" in t_body:
                        is_3d = True
                        break
            games.append({
                "folder": d.name,
                "title": m_name.group(1) if m_name else d.name,
                "type": "3D" if is_3d else "2D",
                "main_scene": m_main.group(1) if m_main else "",
                "scripts": len(list(d.rglob("*.gd"))),
                "scenes": len(list(d.rglob("*.tscn"))),
            })

        if d.name.startswith("Twilight"):
            jars = [j.name for j in d.rglob("*.jar") if "sources" not in j.name.lower()]
            twilight.append({
                "folder": d.name,
                "java_files": len(list(d.rglob("*.java"))),
                "jars": jars,
            })

    report = {"games": games, "twilight": twilight}
    out = Path(__file__).resolve().parent / "games_and_plugins_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("=== ИГРОВЫЕ ПРОЕКТЫ (GODOT) ===")
    for g in games:
        print(f"- {g['folder']} [{g['type']}] | Название: {g['title']} | Сцен: {g['scenes']}, Скриптов: {g['scripts']} | Главная сцена: {g['main_scene']}")
    print("\n=== ПЛАГИНЫ TWILIGHT ===")
    for t in twilight:
        print(f"- {t['folder']} | Java-файлов: {t['java_files']} | JAR: {', '.join(t['jars']) if t['jars'] else 'не собран'}")
    print(f"\nОтчёт сохранён в: {out}")
    return report

if __name__ == "__main__":
    inspect_projects()
