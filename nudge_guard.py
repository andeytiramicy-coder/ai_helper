import time

NUDGE = {"ts": 0.0, "count": 0, "task": None}


def track_reply(resp: dict, task: str | None) -> dict:
    if resp.get("action") == "reply":
        if NUDGE["task"] != task:
            NUDGE["task"] = task
            NUDGE["count"] = 0
        NUDGE["ts"] = time.time()
    return resp


def reset_nudge() -> None:
    NUDGE["ts"] = 0.0
    NUDGE["count"] = 0
    NUDGE["task"] = None


def maybe_nudge(task: str | None, timeout: float = 18.0, max_nudges: int = 3) -> dict | None:
    if not task:
        return None
    now = time.time()
    if NUDGE["task"] != task:
        NUDGE["task"] = task
        NUDGE["count"] = 0
        NUDGE["ts"] = now
        return None
    if NUDGE["ts"] <= 0:
        NUDGE["ts"] = now
        return None
    elapsed = now - NUDGE["ts"]
    if elapsed > 180.0:
        NUDGE["ts"] = now
        return None
    if elapsed >= timeout and NUDGE["count"] < max_nudges:
        NUDGE["count"] += 1
        NUDGE["ts"] = now
        return {
            "action": "reply",
            "text": (
                f"Продолжай! Выполни задачу: {task}\n"
                "Отвечай строго 1 командой в блоке ```python ... ``` и поставь === DONE === ВНУТРИ блока после === END ===."
            ),
        }
    return None
