from pydantic import BaseModel
import ollama


class FileEdit(BaseModel):
    file_path: str
    search_block: str
    replace_block: str
    explanation: str


class AIResponse(BaseModel):
    summary: str
    edits: list[FileEdit]


def ask_ai(model_name: str, project_code: str, user_task: str) -> AIResponse:
    model = model_name.strip() or "qwen2.5-coder:7b"

    system_prompt = (
        "Ты опытный разработчик. Тебе передан код проекта. "
        "Предложи точечные правки под задачу пользователя. "
        "Укажи точный file_path (из заголовка === FILE: ... ===), "
        "точный существующий фрагмент search_block (символ в символ) и новый replace_block. "
        "Для нового файла оставь search_block пустым."
    )

    response = ollama.chat(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"ЗАДАЧА:\n{user_task}\n\nКОД ПРОЕКТА:\n{project_code}"},
        ],
        format=AIResponse.model_json_schema(),
        options={"temperature": 0.2, "num_ctx": 16384},
    )

    return AIResponse.model_validate_json(response.message.content)
