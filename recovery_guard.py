import re
from nudge_guard import maybe_nudge, track_reply

BROKEN_CMD_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ)\b|```[a-zA-Z0-9_+-]*\n",
    re.IGNORECASE,
)


def note_sent(resp: dict, task: str | None) -> dict:
    return track_reply(resp, task)


def check_stalled_or_broken(
    source: str,
    state: dict,
    processed: set,
    max_retries: int,
    log_fn,
    fail_fn,
    is_duplicate: bool = False,
) -> dict | None:
    task = state.get("current_task")
    if not task:
        return None

    if not is_duplicate:
        tail = source[-1800:] if len(source) > 1800 else source
        if BROKEN_CMD_RE.search(tail):
            bad_sig = hash(("BROKEN", task, tail.strip()))
            if bad_sig not in processed:
                processed.add(bad_sig)
                state["retries"] += 1
                log_fn(f"⚠️ Кривая или оборванная команда ({state['retries']}/{max_retries})")
                if state["retries"] >= max_retries:
                    return fail_fn("неверный формат команды")
                msg = (
                    "⚠️ Команда не распознана или ответ оборвался до === END ===!\n"
                    f"Повтори строго 1 валидную команду для задачи: {task}\n"
                    "Формат строго:\n```python\n=== REPLACE_ALL: файл.ext ===\nкод\n=== END ===\n=== DONE ===\n```"
                )
                return track_reply({"action": "reply", "text": msg}, task)

    nudged = maybe_nudge(task, timeout=18.0, max_nudges=max_retries)
    if nudged:
        state["retries"] += 1
        kind = "после дубля" if is_duplicate else "при простое"
        log_fn(f"⏰ Авто-пинок {kind} ({state['retries']}/{max_retries})")
        if state["retries"] > max_retries:
            return fail_fn("таймаут ожидания ответа")
        return nudged

    return None
