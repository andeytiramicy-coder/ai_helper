import importlib.util
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

HELPER_DIR = Path(__file__).resolve().parent
PLUGINS_DIR = HELPER_DIR / "plugins"
BOOT_LOG = HELPER_DIR / "boot_crash.log"


class FactoryKernel:
    """Нерушимое микроядро с изолированной загрузкой плагинов и шиной событий."""

    def __init__(self) -> None:
        self._listeners: dict[str, list[tuple[str, Callable[..., Any]]]] = {}
        self.loaded_plugins: dict[str, Any] = {}
        self.plugin_errors: dict[str, str] = {}

    def _log_error(self, source: str, err_text: str) -> None:
        self.plugin_errors[source] = err_text
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(BOOT_LOG, "a", encoding="utf-8") as f:
            f.write(f"\n[{stamp}] [KERNEL:{source}]\n{err_text.strip()}\n")

    def on(self, event: str, handler: Callable[..., Any], plugin_name: str = "core") -> None:
        self._listeners.setdefault(event, []).append((plugin_name, handler))

    def emit(self, event: str, *args: Any, **kwargs: Any) -> list[Any]:
        results: list[Any] = []
        for plugin_name, handler in list(self._listeners.get(event, [])):
            try:
                results.append(handler(*args, **kwargs))
            except Exception:
                self._log_error(f"{plugin_name}:{event}", traceback.format_exc())
        return results

    def load_plugins(self, app_context: Any = None) -> dict[str, Any]:
        PLUGINS_DIR.mkdir(parents=True, exist_ok=True)
        for py_file in sorted(PLUGINS_DIR.glob("*.py")):
            if py_file.name.startswith("_"):
                continue
            name = py_file.stem
            try:
                spec = importlib.util.spec_from_file_location(f"ai_plugin_{name}", str(py_file))
                if not spec or not spec.loader:
                    continue
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                if hasattr(mod, "register"):
                    mod.register(self, app_context)
                self.loaded_plugins[name] = mod
            except Exception:
                self._log_error(name, traceback.format_exc())
        return self.loaded_plugins


KERNEL = FactoryKernel()
