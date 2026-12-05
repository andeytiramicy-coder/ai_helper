import tkinter as tk


def setup_windows_hotkeys(root: tk.Misc) -> None:
    """Фикс Ctrl+C / Ctrl+V / Ctrl+X / Ctrl+A для русской раскладки на Windows."""
    root.bind_all("<Control-KeyPress>", lambda e: _on_ctrl_keypress(root, e), add="+")


def _on_ctrl_keypress(root: tk.Misc, event: tk.Event) -> str | None:
    if event.state & 0x20000:  # Игнорируем AltGr
        return None
    widget = root.focus_get()
    if not widget:
        return None

    # Физические keycode клавиш на Windows: A=65, C=67, V=86, X=88
    if event.keycode == 86:
        widget.event_generate("<<Paste>>")
        return "break"
    if event.keycode == 67:
        widget.event_generate("<<Copy>>")
        return "break"
    if event.keycode == 88:
        widget.event_generate("<<Cut>>")
        return "break"
    if event.keycode == 65:
        select_all(widget)
        return "break"
    return None


def select_all(widget: tk.Widget) -> None:
    if isinstance(widget, tk.Text):
        widget.tag_add("sel", "1.0", "end")
    elif isinstance(widget, tk.Entry):
        widget.select_range(0, "end")
        widget.icursor("end")


def attach_context_menu(ctk_widget) -> None:
    """Добавляет меню правой кнопки мыши (Вставить/Копировать/Вырезать) к виджету CTk."""
    inner = getattr(ctk_widget, "_textbox", None) or getattr(ctk_widget, "_entry", None) or ctk_widget

    menu = tk.Menu(
        inner,
        tearoff=0,
        bg="#1f232d",
        fg="white",
        activebackground="#3b82f6",
        activeforeground="white",
    )
    menu.add_command(label="📋 Вставить", command=lambda: inner.event_generate("<<Paste>>"))
    menu.add_command(label="📄 Копировать", command=lambda: inner.event_generate("<<Copy>>"))
    menu.add_command(label="✂️ Вырезать", command=lambda: inner.event_generate("<<Cut>>"))
    menu.add_separator()
    menu.add_command(label="🔘 Выделить всё", command=lambda: select_all(inner))

    def show_menu(event: tk.Event) -> None:
        inner.focus_set()
        menu.tk_popup(event.x_root, event.y_root)

    inner.bind("<Button-3>", show_menu)
