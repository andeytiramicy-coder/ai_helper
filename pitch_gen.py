from typing import Any

MY_GITHUB = "https://github.com"


def generate_pitch(lead: dict[str, Any], my_github: str = MY_GITHUB) -> str:
    raw_name = (lead.get("lead_name") or "").strip()
    first_name = raw_name.split()[0] if raw_name and raw_name.lower() not in ("founder", "team", "hiring") else "there"
    company = (lead.get("company") or "your team").strip()
    role = (lead.get("repo") or "").strip()
    source = (lead.get("topic") or "").strip()
    summary = (lead.get("summary") or "").lower()

    stack_bits = []
    if any(k in f"{role} {summary}".lower() for k in ("godot", "game", "3d", "indie")):
        stack_bits.append("3D game systems & combat prototypes in Godot 4")
    if any(k in f"{role} {summary}".lower() for k in ("ai", "llm", "agent", "automation")):
        stack_bits.append("autonomous LLM/AI agent pipelines and developer tooling")
    if any(k in f"{role} {summary}".lower() for k in ("rust", "python", "fastapi", "backend")):
        stack_bits.append("async Python/Rust backends and high-throughput data scrapers")
    if not stack_bits:
        stack_bits.append("async Python/Rust backends, AI/LLM automation, and Godot 4 systems")

    focus_line = ", ".join(stack_bits)
    where_note = f" on {source}" if source else ""
    role_note = f" ({role})" if role and role.lower() != company.lower() else ""

    subject = f"Remote Engineer ({role or 'Python / AI / Godot'}) — {company}"
    return (
        f"Subject: {subject}\n\n"
        f"Hi {first_name},\n\n"
        f"Saw your post for {company}{role_note}{where_note} — straight to the point, "
        f"your stack and product direction match what I build daily.\n\n"
        f"I'm Andrey, a Software Engineer specializing in {focus_line}. "
        f"You can check my production code and recent builds directly on GitHub: {my_github}\n\n"
        f"I'm open to remote contract or full-time roles and can jump into shipping features right away. "
        f"Would you be open to a quick chat?\n\n"
        f"Best,\n"
        f"Andrey"
    )
