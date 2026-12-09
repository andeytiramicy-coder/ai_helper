import time

NUDGE = {"ts": 0.0, "count": 0, "task": None}


def track_reply(resp: dict, task: str | None) -> dict:
    if resp.get("action") == "reply":
        if NUDGE["task"] != task:
            NUDGE["task"] = task
            NUDGE["count"] = 0
        NUDGE["ts"] = time.time()
    return resp


def maybe_nudge(task: str | None, timeout: float = 12.0, max_nudges: int = 3) -> dict | None:
    if not task or NUDGE["ts"] <= 0:
        return None
    if time.time() - NUDGE["ts"] >= timeout and NUDGE["count"] < max_nudges:
        NUDGE["count"] += 1
        NUDGE["ts"] = time.time()
        return {
            "action": "reply",
            "text": (
                f"Продолжай! Выполни задачу: {task}\n"
                "Отвечай строго 1 командой в блоке ```python ... ``` и поставь === DONE === в конце."
            ),
        }
    return None
