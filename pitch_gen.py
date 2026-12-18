GITHUB_URL = "https://github.com/andeytiramicy-coder"


def generate_pitch(lead: dict) -> str:
    topic = (lead.get("topic") or "вашему проекту").strip()
    source = (lead.get("source") or "вакансии").strip()
    tags = lead.get("tags") or []
    tags_str = ", ".join(tags) if tags else "Python, Rust, AI/LLM, Godot"

    return (
        f"Привет!\n\n"
        f"Увидел ваш пост «{topic}» ({source}). "
        f"У меня релевантный опыт в разработке на {tags_str}: "
        f"проектирую асинхронные бэкенды, AI-агентов/LLM-инструменты, пайплайны парсинга и 3D-игры на Godot 4.\n\n"
        f"Примеры моих проектов и исходный код можно посмотреть на GitHub: {GITHUB_URL}\n\n"
        f"Буду рад обсудить задачи и формат сотрудничества!"
    )
