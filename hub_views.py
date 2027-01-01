import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from git_export import git_push_all_projects, git_push_repo
from i18n import get_lang, t as tr
from tracker_excel import DEPARTMENTS, PROJECTS_ROOT, get_project_records

ACTIVE_FILE = Path(__file__).resolve().parent / "active_project.txt"
_URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+")

def bind_interactive_log_box(app) -> None:
    box = getattr(app, "log_box", None)
    if box is None:
        return
    box.configure(cursor="xterm")
    box.tag_configure("url_link", foreground="#06b6d4", underline=True)
    box.tag_bind("url_link", "<Enter>", lambda _e: box.configure(cursor="hand2"))
    box.tag_bind("url_link", "<Leave>", lambda _e: box.configure(cursor="xterm"))

    def _copy_selection(_event=None):
        try:
            sel = box.get(tk.SEL_FIRST, tk.SEL_LAST)
        except tk.TclError:
            sel = ""
        if sel:
            box.clipboard_clear()
            box.clipboard_append(sel)
        return "break"

    def _on_key(event):
        if (event.state & 0x4) and event.keysym.lower() in ("c", "insert"):
            return _copy_selection()
        if event.keysym in ("Up", "Down", "Left", "Right", "Home", "End", "Prior", "Next"):
            return None
        return "break"

    def _open_clicked_url(event):
        idx = box.index(f"@{event.x},{event.y}")
        ranges = box.tag_ranges("url_link")
        for i in range(0, len(ranges), 2):
            start_i, end_i = ranges[i], ranges[i + 1]
            if box.compare(start_i, "<=", idx) and box.compare(idx, "<=", end_i):
                url = box.get(start_i, end_i).strip()
                if url:
                    webbrowser.open(url)
                return "break"
        return None

    box.bind("<Button-1>", lambda _e: box.focus_set(), add="+")
    box.bind("<Control-c>", _copy_selection)
    box.bind("<Control-C>", _copy_selection)
    box.bind("<Key>", _on_key)
    box.tag_bind("url_link", "<Button-1>", _open_clicked_url)

    def _highlight_urls() -> None:
        box.tag_remove("url_link", "1.0", tk.END)
        content = box.get("1.0", tk.END)
        for m in _URL_RE.finditer(content):
            s_idx = f"1.0+{m.start()}c"
            e_idx = f"1.0+{m.end()}c"
            box.tag_add("url_link", s_idx, e_idx)

    orig_log = getattr(app, "_log", None)
    if callable(orig_log) and not getattr(orig_log, "_url_wrapped", False):
        def _wrapped_log(text: str) -> None:
            orig_log(text)
            _highlight_urls()
        _wrapped_log._url_wrapped = True
        app._log = _wrapped_log
    _highlight_urls()

def apply_language_view(app, core_services: dict | None = None) -> None:
    cur_lang = get_lang()
    for code, btn in getattr(app, "lang_btns", {}).items():
        btn.configure(bg="#2563eb" if code == cur_lang else "#334155")
    if hasattr(app, "lbl_app_title"):
        app.lbl_app_title.configure(text=tr("app_title"))
    if hasattr(app, "btn_push_all"):
        app.btn_push_all.configure(text=tr("push_all"))
    if hasattr(app, "btn_excel"):
        app.btn_excel.configure(text=tr("excel_tracker"))
    if hasattr(app, "btn_ai_prompt"):
        app.btn_ai_prompt.configure(text=tr("ai_prompt"))
    if hasattr(app, "lbl_projects_hdr"):
        app.lbl_projects_hdr.configure(text=tr("projects_plugins"))
    if hasattr(app, "btn_add_task"):
        app.btn_add_task.configure(text=tr("btn_add_task"))
    if hasattr(app, "btn_push_git"):
        app.btn_push_git.configure(text=tr("btn_push_git"))
    if hasattr(app, "btn_stress"):
        app.btn_stress.configure(text=tr("btn_stress_test"))
    if hasattr(app, "btn_restart_proc"):
        app.btn_restart_proc.configure(text=tr("btn_restart"))
    if hasattr(app, "btn_build_all_jars"):
        app.btn_build_all_jars.configure(text=tr("btn_build_all_jars"))
    if hasattr(app, "btn_jar_log"):
        app.btn_jar_log.configure(text=tr("btn_jar_log"))
    if hasattr(app, "btn_folder"):
        app.btn_folder.configure(text=tr("btn_folder"))
    if hasattr(app, "scope_combo"):
        s_vals = [tr("scope_all"), tr("scope_only")]
        app.scope_combo.configure(values=s_vals)
        cur_s = getattr(app, "scope_filter", "ALL")
        app.scope_var.set(s_vals[1] if cur_s == "ONLY" else s_vals[0])
    if hasattr(app, "status_combo"):
        st_map = {"ALL": "filter_all", "В ОЧЕРЕДИ": "filter_queued", "ГОТОВО": "filter_done", "ОШИБКА": "filter_error"}
        st_vals = [tr(st_map[k]) for k in ("ALL", "В ОЧЕРЕДИ", "ГОТОВО", "ОШИБКА")]
        app.status_combo.configure(values=st_vals)
        cur_st = getattr(app, "status_filter", "ALL")
        app.status_var.set(tr(st_map.get(cur_st, "filter_all")))
    if hasattr(app, "btn_refresh"):
        app.btn_refresh.configure(text=tr("btn_refresh"))
    if hasattr(app, "tree"):
        for col, tr_key in [("id", "col_id"), ("status", "col_status"), ("task", "col_task"), ("fin", "col_time"), ("err", "col_err")]:
            app.tree.heading(col, text=tr(tr_key))
    if hasattr(app, "lbl_term_hint"):
        app.lbl_term_hint.configure(text=tr("terminal_hint"))
    if hasattr(app, "btn_clear_log"):
        app.btn_clear_log.configure(text=tr("btn_clear"))
    if hasattr(app, "btn_copy_log"):
        app.btn_copy_log.configure(text=tr("btn_copy_log"))
    if hasattr(app, "btn_term_run"):
        app.btn_term_run.configure(text=f"▶ {tr('term.run', 'Run')}")
    if hasattr(app, "btn_term_stop"):
        app.btn_term_stop.configure(text=tr("btn_stop"))
    if hasattr(app, "tree_menu"):
        app.tree_menu.entryconfigure(0, label=tr("menu_retry"))
        app.tree_menu.entryconfigure(1, label=tr("menu_delete"))
        app.tree_menu.entryconfigure(3, label=tr("menu_copy"))
    if core_services is not None:
        update_svc_btns_view(app, core_services)
    if getattr(app, "current_project", None):
        select_project_view(app, app.current_project, force=True)

def update_svc_btns_view(app, core_services: dict) -> None:
    ap_alive = app._is_autopilot_running()
    for k, (default_lbl, _) in core_services.items():
        lbl = tr(f"svc.{k}", default_lbl)
        alive = ap_alive if k == "autopilot" else app._is_service_alive(k)
        _sb = app.svc_btns.get(k)
        if _sb and _sb.winfo_exists():
            _sb.configure(text=f"🟢 {lbl}" if alive else f"⚪ {lbl}", bg="#15803d" if alive else "#334155")
    if hasattr(app, "btn_factory_toggle"):
        st = getattr(app, "_ap_state", None) or {}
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
        app.lbl_factory_proj.configure(text=f"{tr('project_prefix')}: {cur_p} | {tr('tasks_prefix')}: {active_cnt}")
        if hasattr(app, "lbl_factory_task"):
            short_t = (cur_t[:68] + "...") if len(cur_t) > 68 else cur_t
            app.lbl_factory_task.configure(text=f"⚡ {short_t}" if short_t else tr("queue_free"))
        if not ap_alive:
            st_txt, st_fg = tr("state_stopped"), "#94a3b8"
        elif paused:
            st_txt, st_fg = tr("state_paused"), "#f87171"
        elif cur_t:
            st_txt, st_fg = tr("state_working"), "#38bdf8"
        else:
            st_txt, st_fg = tr("state_ready"), "#4ade80"
        app.lbl_factory_state.configure(text=st_txt, fg=st_fg)
        app.btn_factory_toggle.configure(text=tr("btn_stop") if ap_alive else tr("btn_start"), bg="#dc2626" if ap_alive else "#16a34a")
    if hasattr(app, "btn_proc") and app._is_factory_mode_project(app.current_project):
        app.btn_proc.configure(text=tr("btn_stop") if ap_alive else tr("btn_launch"), bg="#dc2626" if ap_alive else "#0d9488")

def select_department_view(app, dept: str) -> None:
    app.current_dept = dept
    if dept not in app.dept_btns and hasattr(app, "rebuild_dept_buttons"):
        app.rebuild_dept_buttons()
    for d, b in app.dept_btns.items():
        b.configure(bg="#2563eb" if d == dept else "#1e293b")
    app.proj_list.delete(0, tk.END)
    projects = DEPARTMENTS.get(dept, [])
    for p in projects:
        app.proj_list.insert(tk.END, p)
    if projects:
        app.proj_list.selection_set(0)
        select_project_view(app, projects[0], force=True)
    else:
        app.lbl_title.configure(text=f"📂 {dept} (0)")
        app.lbl_stat.configure(text="")
        if hasattr(app, "tree"):
            app.tree.delete(*app.tree.get_children())

def select_project_view(app, proj: str, force: bool = False) -> None:
    app.current_project = proj
    if hasattr(app, "_sync_add_task_btn_visibility"):
        app._sync_add_task_btn_visibility()
    app.lbl_title.configure(text=f"📁 {proj} ({app.current_dept})")
    if hasattr(app, "btn_gh_allow"):
        from github_whitelist import is_project_allowed
        ok = is_project_allowed(proj)
        app.btn_gh_allow.configure(
            text=tr("btn_gh_allowed") if ok else tr("btn_gh_denied"),
            bg="#15803d" if ok else "#475569",
        )
    if hasattr(app, "scope_frame"):
        if proj == "ai_helper":
            if not app.scope_frame.winfo_ismapped():
                before_w = getattr(app, "status_combo", None)
                if before_w:
                    app.scope_frame.pack(side=tk.LEFT, padx=(0, 6), before=before_w)
                else:
                    app.scope_frame.pack(side=tk.LEFT, padx=(0, 6))
        else:
            app.scope_frame.pack_forget()
    if hasattr(app, "lbl_term_cwd"):
        app.lbl_term_cwd.configure(text=f"PS {proj}>")
    is_java = (app.current_dept == "Minecraft TwilightFox" or proj.startswith("Twilight")) and proj != "mc_server_launcher"
    app.btn_build.configure(text=tr("btn_build_jar") if is_java else tr("btn_build_zip"), bg="#d97706" if is_java else "#0284c7")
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
        run = app._is_autopilot_running() if (proj == "ai_helper" or (app._is_factory_mode_project(proj) and proj != "mc_server_launcher")) else app._is_proj_running(proj)
        app.btn_proc.configure(text=tr("btn_stop") if run else tr("btn_launch"), bg="#dc2626" if run else "#0d9488")
    include_all = (proj == "ai_helper" and app.scope_filter == "ALL")
    cur_t = ((getattr(app, "_ap_state", None) or {}).get("current_task") or "").strip()
    all_recs = get_project_records(proj, include_all=include_all)
    recs = all_recs if app.status_filter == "ALL" else [r for r in all_recs if r[1] == app.status_filter]
    snap = (proj, app.scope_filter, app.status_filter, get_lang(), cur_t, tuple((r[0], r[1], r[4], r[6]) for r in recs))
    if not force and snap == app._last_snapshot:
        return
    app._last_snapshot = snap
    app.lbl_stat.configure(text=f"{tr('stat_done')}: {sum(r[1]=='ГОТОВО' for r in all_recs)} | {tr('stat_queued')}: {sum(r[1]=='В ОЧЕРЕДИ' for r in all_recs)} | {tr('stat_errors')}: {sum(r[1]=='ОШИБКА' for r in all_recs)}")
    sel_tid = str(app.tree.item(app.tree.selection()[0], "values")[0]) if app.tree.selection() else None
    yview = app.tree.yview()
    app.tree.delete(*app.tree.get_children())
    target = None
    status_display_map = {
        "ГОТОВО": tr("filter_done"),
        "В ОЧЕРЕДИ": tr("filter_queued"),
        "ОШИБКА": tr("filter_error"),
    }
    for r in recs:
        raw_status = r[1]
        tag_status = raw_status
        if raw_status == "В ОЧЕРЕДИ" and cur_t and (cur_t in str(r[4]) or str(r[4]) in cur_t):
            disp_status = tr("status_in_progress")
        else:
            disp_status = status_display_map.get(raw_status, raw_status)
        iid = app.tree.insert("", tk.END, values=(r[0], disp_status, r[2], r[4], r[6]), tags=(tag_status,))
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
        app.btn_gh_allow.configure(text=tr("btn_gh_allowed") if allowed else tr("btn_gh_denied"), bg="#15803d" if allowed else "#475569")
    status_msg = tr("gh.allowed_log", "✅ GitHub push enabled") if allowed else tr("gh.excluded_log", "🚫 Excluded from GitHub")
    app._log(f"{status_msg}: {p}")

def push_git_view(app, push_all: bool = False) -> None:
    from github_whitelist import clean_and_prepare_repo, is_project_allowed
    if push_all:
        threading.Thread(target=lambda: (app.after(0, lambda: app._log(f"🚀 {tr('git.mass_push', 'Mass Commit & Push...')}")), app.after(0, lambda r=git_push_all_projects(PROJECTS_ROOT): app._log(r))), daemon=True).start()
    else:
        p = app.current_project
        if not is_project_allowed(p):
            app._log(f"🚫 [{p}] {tr('gh.excluded_warn', 'Project is excluded from GitHub. Click \"Not on GitHub\" to enable push.')}")
            return
        def _worker() -> None:
            app.after(0, lambda: app._log(f"✨ {tr('gh.clean_and_push', 'Formatting, cleaning .gitignore and pushing [{proj}]...', proj=p)}"))
            app.after(0, lambda m=clean_and_prepare_repo(PROJECTS_ROOT / p): app._log(m))
            app.after(0, lambda r=git_push_repo(PROJECTS_ROOT / p): app._log(r))
        threading.Thread(target=_worker, daemon=True).start()
