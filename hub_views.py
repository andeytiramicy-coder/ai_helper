import threading
import tkinter as tk
from pathlib import Path
from git_export import git_push_all_projects, git_push_repo
from tracker_excel import DEPARTMENTS, PROJECTS_ROOT, get_project_records

ACTIVE_FILE = Path(__file__).resolve().parent / "active_project.txt"

def update_svc_btns_view(app, core_services: dict) -> None:
    ap_alive = app._is_autopilot_running()
    for k, (lbl, _) in core_services.items():
        alive = ap_alive if k == "autopilot" else app._is_service_alive(k)
        app.svc_btns[k].configure(text=f"🟢 {lbl}" if alive else f"⚪ {lbl}", bg="#15803d" if alive else "#334155")
    if hasattr(app, "btn_factory_toggle"):
        st = app._ap_state or {}
        cur_p = st.get("active") or (Path(ACTIVE_FILE.read_text("utf-8").strip()).name if ACTIVE_FILE.exists() and ACTIVE_FILE.read_text("utf-8").strip() else app.current_project)
        cur_t = st.get("current_task") or ""
        paused = bool(st.get("paused"))
        active_cnt = 0
        if PROJECTS_ROOT.exists():
            for tf in PROJECTS_ROOT.glob("*/tasks.txt"):
                if not tf.parent.name.startswith("."):
                    active_cnt += sum(
                        1 for ln in tf.read_text("utf-8", errors="ignore").splitlines()
                        if ln.strip() and not ln.strip().startswith(("[DONE]", "[FAILED]", "[SKIPPED]", "#"))
                    )
        app.lbl_factory_proj.configure(text=f"Проект: {cur_p} | Задач: {active_cnt}")
        if hasattr(app, "lbl_factory_task"):
            short_t = (cur_t[:68] + "...") if len(cur_t) > 68 else cur_t
            app.lbl_factory_task.configure(text=f"⚡ {short_t}" if short_t else "Очередь свободна")
        if not ap_alive:
            st_txt, st_fg = "⚪ ОСТАНОВЛЕН", "#94a3b8"
        elif paused:
            st_txt, st_fg = "⏸ ПАУЗА", "#f87171"
        elif cur_t:
            st_txt, st_fg = "⚡ РАБОТАЕТ", "#38bdf8"
        else:
            st_txt, st_fg = "🟢 ГОТОВ", "#4ade80"
        app.lbl_factory_state.configure(text=st_txt, fg=st_fg)
        app.btn_factory_toggle.configure(text="⏹ Стоп" if ap_alive else "▶ Запустить", bg="#dc2626" if ap_alive else "#16a34a")
    if hasattr(app, "btn_proc") and app._is_factory_mode_project(app.current_project):
        app.btn_proc.configure(text="⏹ Стоп" if ap_alive else "🚀 Запустить", bg="#dc2626" if ap_alive else "#0d9488")

def select_department_view(app, dept: str) -> None:
    app.current_dept = dept
    for d, b in app.dept_btns.items():
        b.configure(bg="#2563eb" if d == dept else "#1e293b")
    app.proj_list.delete(0, tk.END)
    for p in DEPARTMENTS[dept]:
        app.proj_list.insert(tk.END, p)
    if DEPARTMENTS[dept]:
        app.proj_list.selection_set(0)
        select_project_view(app, DEPARTMENTS[dept][0], force=True)

def select_project_view(app, proj: str, force: bool = False) -> None:
    app.current_project = proj
    app._sync_add_task_btn_visibility()
    app.lbl_title.configure(text=f"📁 {proj} ({app.current_dept})")
    if hasattr(app, "btn_gh_allow"):
        from github_whitelist import is_project_allowed
        ok = is_project_allowed(proj)
        app.btn_gh_allow.configure(
            text="✅ В GitHub" if ok else "🚫 Не в GitHub",
            bg="#15803d" if ok else "#475569",
        )
    if hasattr(app, "scope_frame"):
        if proj == "ai_helper":
            if not app.scope_frame.winfo_ismapped():
                app.scope_frame.pack(side=tk.LEFT, padx=(0, 8), before=app.status_btns["ALL"])
        else:
            app.scope_frame.pack_forget()
    if hasattr(app, "lbl_term_cwd"):
        app.lbl_term_cwd.configure(text=f"PS {proj}>")
    is_java = (app.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")) and proj != "mc_server_launcher"
    app.btn_build.configure(text="🔨 Собрать JAR" if is_java else "🗜 Собрать архив", bg="#d97706" if is_java else "#0284c7")
    for attr, ref, side in (("btn_build_all_jars", app.btn_build, "after"), ("btn_jar_log", getattr(app, "btn_build_all_jars", app.btn_build), "after")):
        w = getattr(app, attr, None)
        if w:
            if is_java and not w.winfo_ismapped():
                w.pack(side=tk.LEFT, padx=5, **{side: ref})
            elif not is_java:
                w.pack_forget()
    if not is_java and hasattr(app, 'btn_restart_proc') and not app.btn_restart_proc.winfo_ismapped(): app.btn_restart_proc.pack(side=tk.LEFT, padx=5, before=app.btn_build)
    if is_java:
        app.btn_proc.pack_forget()
        app.btn_restart_proc.pack_forget()
    else:
        if not app.btn_proc.winfo_ismapped(): app.btn_proc.pack(side=tk.LEFT, padx=5)
        if not app.btn_restart_proc.winfo_ismapped(): app.btn_restart_proc.pack(side=tk.LEFT, padx=5)
        run = app._is_autopilot_running() if (app._is_factory_mode_project(proj) and proj != "mc_server_launcher") else app._is_proj_running(proj)
        app.btn_proc.configure(text="⏹ Стоп" if run else "🚀 Запустить", bg="#dc2626" if run else "#0d9488")
    include_all = (proj == "ai_helper" and app.scope_filter == "ALL")
    cur_t = ((getattr(app, "_ap_state", None) or {}).get("current_task") or "").strip()
    all_recs = get_project_records(proj, include_all=include_all)
    recs = all_recs if app.status_filter == "ALL" else [r for r in all_recs if r[1] == app.status_filter]
    snap = (proj, app.scope_filter, app.status_filter, cur_t, tuple((r[0], r[1], r[4], r[6]) for r in recs))
    if not force and snap == app._last_snapshot:
        return
    app._last_snapshot = snap
    app.lbl_stat.configure(text=f"✅ Готово: {sum(r[1]=='ГОТОВО' for r in all_recs)} | ⏳ В очереди: {sum(r[1]=='В ОЧЕРЕДИ' for r in all_recs)} | ❌ Ошибок: {sum(r[1]=='ОШИБКА' for r in all_recs)}")
    sel_tid = str(app.tree.item(app.tree.selection()[0], "values")[0]) if app.tree.selection() else None
    yview = app.tree.yview()
    app.tree.delete(*app.tree.get_children())
    target = None
    for r in recs:
        status = r[1]
        if status == "В ОЧЕРЕДИ" and cur_t and (cur_t in str(r[4]) or str(r[4]) in cur_t):
            status = "⚡ В РАБОТЕ"
        iid = app.tree.insert("", tk.END, values=(r[0], status, r[2], r[4], r[6]), tags=(status,))
        if sel_tid and str(r[0]) == sel_tid:
            target = iid
    if target:
        app.tree.selection_set(target)
    if yview:
        app.tree.yview_moveto(yview[0])

def toggle_gh_whitelist_view(app) -> None:
    from github_whitelist import toggle_project_allowed
    p = app.current_project
    allowed = toggle_project_allowed(p)
    if hasattr(app, "btn_gh_allow"):
        app.btn_gh_allow.configure(text="✅ В GitHub" if allowed else "🚫 Не в GitHub", bg="#15803d" if allowed else "#475569")
    app._log(f"{'✅ Разрешена отправка на GitHub' if allowed else '🚫 Исключён из GitHub'}: {p}")

def push_git_view(app, push_all: bool = False) -> None:
    from github_whitelist import clean_and_prepare_repo, is_project_allowed
    if push_all:
        threading.Thread(target=lambda: (app.after(0, lambda: app._log("🚀 Массовый Commit & Push...")), app.after(0, lambda r=git_push_all_projects(PROJECTS_ROOT): app._log(r))), daemon=True).start()
    else:
        p = app.current_project
        if not is_project_allowed(p):
            app._log(f"🚫 [{p}] Проект исключён из GitHub. Нажмите «🚫 Не в GitHub», чтобы разрешить отправку.")
            return
        def _worker() -> None:
            app.after(0, lambda: app._log(f"✨ Оформление, чистка .gitignore и Push [{p}]..."))
            app.after(0, lambda m=clean_and_prepare_repo(PROJECTS_ROOT / p): app._log(m))
            app.after(0, lambda r=git_push_repo(PROJECTS_ROOT / p): app._log(r))
        threading.Thread(target=_worker, daemon=True).start()
