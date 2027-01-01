import re
import time
from nudge_guard import NUDGE, maybe_nudge, reset_nudge, track_reply

BROKEN_CMD_RE = re.compile(
    r"===\s*(CREATE|APPEND|UPDATE|PATCH|REPLACE_ALL|OVERWRITE|DELETE|READ)\b|```[a-zA-Z0-9_+-]*\n",
    re.IGNORECASE,
)

WAKE_DEDUP = {"task": None, "ts": 0.0}


def note_sent(resp: dict, task: str | None) -> dict:
    if task and WAKE_DEDUP.get("task") != task:
        WAKE_DEDUP["task"] = task
        WAKE_DEDUP["ts"] = time.time()
    return track_reply(resp, task)


def should_log_wake(task: str | None, cooldown: float = 20.0) -> bool:
    if not task:
        return False
    now = time.time()
    if WAKE_DEDUP.get("task") != task:
        WAKE_DEDUP["task"] = task
        WAKE_DEDUP["ts"] = now
        return True
    if (now - float(WAKE_DEDUP.get("ts") or 0.0)) >= cooldown:
        WAKE_DEDUP["ts"] = now
        return True
    return False


def clear_stale_dedup(task: str | None, processed: set, timeout: float = 20.0) -> bool:
    if not task:
        return False
    last_ts = float(NUDGE.get("ts") or 0.0)
    if NUDGE.get("task") == task and last_ts > 0.0 and (time.time() - last_ts) >= timeout:
        processed.clear()
        reset_nudge()
        WAKE_DEDUP["task"] = None
        WAKE_DEDUP["ts"] = 0.0
        return True
    return False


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

    if clear_stale_dedup(task, processed, timeout=20.0):
        log_fn("🔓 Сброс блока анти-дубля по таймауту 20с (нет ответа по задаче)")

    nudged = maybe_nudge(task, timeout=20.0, max_nudges=max_retries)
    if nudged:
        state["retries"] += 1
        kind = "после дубля" if is_duplicate else "при простое"
        log_fn(f"⏰ Авто-пинок {kind} ({state['retries']}/{max_retries})")
        if state["retries"] > max_retries:
            return fail_fn("таймаут ожидания ответа")
        return nudged

    return None
