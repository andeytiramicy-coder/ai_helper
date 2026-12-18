from typing import Any

MY_GITHUB = "https://github.com"

TOPIC_HOOKS = {
    "fastapi": "building fast async APIs with FastAPI",
    "llm-agent": "shipping autonomous LLM agent workflows",
    "ai-automation": "automating developer workflows with AI",
    "python-backend": "scaling Python backend services",
}


def generate_pitch(lead: dict[str, Any], my_github: str = MY_GITHUB) -> str:
    raw_name = (lead.get("lead_name") or "").strip()
    first_name = raw_name.split()[0] if raw_name else "there"
    company = (lead.get("company") or "your team").strip()
    repo = (lead.get("repo") or "").strip()
    topic = (lead.get("topic") or "").strip().lower()

    hook = TOPIC_HOOKS.get(topic, f"working on {topic}" if topic else "building modern Python tools")
    project_ref = f"{company} ({repo})" if repo and repo.lower() != company.lower() else (repo or company)

    subject = f"Python / AI Engineer — quick note on {repo or company}"
    body = (
        f"Subject: {subject}\n\n"
        f"Hi {first_name},\n\n"
        f"I came across {project_ref} on GitHub — really like how you're {hook}.\n\n"
        f"I'm a Python & AI Automation developer. Recently I built an AST-verified code generation "
        f"orchestrator and async data pipelines (code is on my GitHub: {my_github}).\n\n"
        f"Are you open to bringing on a remote contractor to help ship backend or AI features faster?\n\n"
        f"Best,\n"
        f"Andrey"
    )
    return body
