import threading
import tkinter as tk
from pathlib import Path
import customtkinter as ctk
from tkinter import filedialog, messagebox

from ai_helper._archive.scanner import collect_project_code, apply_edits_to_disk
from ai_helper._archive.ai_client import ask_ai, AIResponse
from ai_helper._archive.clipboard_utils import setup_windows_hotkeys, attach_context_menu
from ai_helper._archive.config_manager import load_config, save_config

ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")


class AICoderApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("AI Project Assistant (Ollama + Qwen)")
        self.geometry("1050x700")
        self.project_path: Path | None = None
        self.pending_edits = []

        setup_windows_hotkeys(self)
        self._build_ui()
        self._apply_saved_config()

    def _build_ui(self):
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Левая панель настроек
        left = ctk.CTkFrame(self, width=280)
        left.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        ctk.CTkLabel(left, text="1. Настройки", font=("Arial", 16, "bold")).pack(pady=(15, 10))
        ctk.CTkButton(left, text="Выбрать папку проекта", command=self.select_folder).pack(padx=15, pady=5, fill="x")

        self.lbl_folder = ctk.CTkLabel(left, text="Папка не выбрана", text_color="gray", wraplength=250)
        self.lbl_folder.pack(padx=15, pady=(0, 15))

        self.entry_model = self._make_labeled_entry(left, "Модель Ollama:")
        self.entry_ext = self._make_labeled_entry(left, "Расширения файлов:")
        self.entry_ignore = self._make_labeled_entry(left, "Игнорировать:")

        ctk.CTkButton(left, text="Проверить файлы", fg_color="gray30", command=self.preview_scan).pack(padx=15, pady=10, fill="x")
        self.lbl_stats = ctk.CTkLabel(left, text="Файлов: 0 | Символов: 0", text_color="lightblue")
        self.lbl_stats.pack(padx=15)

        # Правая панель работы с задачей
        right = ctk.CTkFrame(self)
        right.grid(row=0, column=1, padx=(0, 10), pady=10, sticky="nsew")
        right.grid_rowconfigure(3, weight=1)
        right.grid_columnconfigure(0, weight=1)

        header = ctk.CTkFrame(right, fg_color="transparent")
        header.grid(row=0, column=0, padx=15, pady=(15, 5), sticky="ew")
        ctk.CTkLabel(header, text="2. Задача для Qwen", font=("Arial", 16, "bold")).pack(side="left")
        ctk.CTkButton(header, text="📋 Вставить из буфера", width=160, height=28, fg_color="gray30", command=self._paste_to_prompt).pack(side="right")

        self.txt_prompt = ctk.CTkTextbox(right, height=110, font=("Consolas", 13))
        self.txt_prompt.grid(row=1, column=0, padx=15, pady=5, sticky="ew")
        attach_context_menu(self.txt_prompt)

        self.btn_send = ctk.CTkButton(right, text="Анализировать проект", height=40, command=self.start_analysis)
        self.btn_send.grid(row=2, column=0, padx=15, pady=10, sticky="ew")

        self.txt_output = ctk.CTkTextbox(right, font=("Consolas", 13))
        self.txt_output.grid(row=3, column=0, padx=15, pady=5, sticky="nsew")
        attach_context_menu(self.txt_output)

        self.btn_apply = ctk.CTkButton(
            right,
            text="✅ Применить правки (с .bak бэкапом)",
            height=40,
            fg_color="green",
            state="disabled",
            command=self.apply_changes,
        )
        self.btn_apply.grid(row=4, column=0, padx=15, pady=15, sticky="ew")

    def _make_labeled_entry(self, parent, label_text: str) -> ctk.CTkEntry:
        ctk.CTkLabel(parent, text=label_text).pack(anchor="w", padx=15)
        entry = ctk.CTkEntry(parent)
        entry.pack(padx=15, pady=(2, 15), fill="x")
        attach_context_menu(entry)
        return entry

    def _paste_to_prompt(self):
        try:
            self.txt_prompt.insert("insert", self.clipboard_get())
        except tk.TclError:
            pass

    def _apply_saved_config(self):
        cfg = load_config()
        self.entry_model.insert(0, cfg["model"])
        self.entry_ext.insert(0, cfg["ext"])
        self.entry_ignore.insert(0, cfg["ignore"])

        saved_path = Path(cfg["project_path"]) if cfg["project_path"] else None
        if saved_path and saved_path.exists():
            self.project_path = saved_path
            self.lbl_folder.configure(text=str(self.project_path), text_color="white")
            self.preview_scan()

    def _persist_config(self):
        save_config({
            "project_path": str(self.project_path) if self.project_path else "",
            "model": self.entry_model.get().strip(),
            "ext": self.entry_ext.get().strip(),
            "ignore": self.entry_ignore.get().strip(),
        })

    def select_folder(self):
        folder = filedialog.askdirectory()
        if folder:
            self.project_path = Path(folder)
            self.lbl_folder.configure(text=str(self.project_path), text_color="white")
            self._persist_config()
            self.preview_scan()

    def preview_scan(self):
        if not self.project_path:
            return
        self._persist_config()
        code, count = collect_project_code(self.project_path, self.entry_ext.get(), self.entry_ignore.get())
        self.lbl_stats.configure(text=f"Файлов: {count} | Символов: {len(code):,}")
        self.txt_output.delete("1.0", "end")
        self.txt_output.insert("end", f"Собрано файлов: {count} ({len(code):,} символов).\n")

    def start_analysis(self):
        if not self.project_path:
            messagebox.showwarning("Ошибка", "Сначала выбери папку проекта!")
            return
        task = self.txt_prompt.get("1.0", "end").strip()
        if not task:
            messagebox.showwarning("Ошибка", "Напиши задачу для нейросети!")
            return

        self._persist_config()
        code, count = collect_project_code(self.project_path, self.entry_ext.get(), self.entry_ignore.get())
        if count == 0:
            messagebox.showwarning("Ошибка", "Файлы по фильтрам не найдены!")
            return

        model = self.entry_model.get().strip()
        self.btn_send.configure(state="disabled", text="Qwen анализирует проект...")
        self.btn_apply.configure(state="disabled")
        self.txt_output.delete("1.0", "end")
        self.txt_output.insert("end", f"Отправляю {count} файлов ({len(code):,} символов) в {model}...\n")

        threading.Thread(target=self._worker, args=(model, code, task), daemon=True).start()

    def _worker(self, model: str, code: str, task: str):
        try:
            parsed = ask_ai(model, code, task)
            self.pending_edits = parsed.edits
            self.after(0, self._show_result, parsed)
        except Exception as e:
            self.after(0, self._show_error, str(e))

    def _show_result(self, parsed: AIResponse):
        self.btn_send.configure(state="normal", text="Анализировать проект")
        self.txt_output.delete("1.0", "end")
        self.txt_output.insert("end", f"РЕЗЮМЕ:\n{parsed.summary}\n{'='*50}\n\n")

        for i, edit in enumerate(parsed.edits, 1):
            self.txt_output.insert("end", f"[{i}] {edit.file_path} — {edit.explanation}\n")
            self.txt_output.insert("end", f"--- БЫЛО ---\n{edit.search_block}\n+++ СТАНЕТ +++\n{edit.replace_block}\n\n")

        if parsed.edits:
            self.btn_apply.configure(state="normal")

    def _show_error(self, msg: str):
        self.btn_send.configure(state="normal", text="Анализировать проект")
        self.txt_output.insert("end", f"\n❌ ОШИБКА:\n{msg}\n")

    def apply_changes(self):
        if not self.project_path or not self.pending_edits:
            return
        applied, errors = apply_edits_to_disk(self.project_path, self.pending_edits)
        self.btn_apply.configure(state="disabled")
        report = f"Обновлено файлов: {applied}."
        if errors:
            report += "\nОшибки:\n" + "\n".join(errors)
        messagebox.showinfo("Готово", report)


if __name__ == "__main__":
    AICoderApp().mainloop()
