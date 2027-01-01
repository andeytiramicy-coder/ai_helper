import os
import tkinter as tk
from tkinter import filedialog, simpledialog, ttk
from i18n import SUPPORTED_LANGS, get_lang, set_lang, t as tr
from tracker_excel import DEPARTMENTS, PROJECTS_ROOT, add_department, add_project_to_department, get_department_dir

def make_btn(p, t: str, bg: str, cmd) -> tk.Button:
    return tk.Button(p, text=t, bg=bg, fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, padx=10, pady=5, cursor="hand2", command=cmd)

def build_hub_widgets(app, core_services: dict) -> None:
    s = ttk.Style(app)
    s.theme_use("clam")
    for k, bg, fg, f in [
        ("TFrame", "#0f172a", None, None), ("Card.TFrame", "#1e293b", None, None),
        ("TLabel", "#0f172a", "#f8fafc", ("Segoe UI", 10)), ("Header.TLabel", "#0f172a", "#38bdf8", ("Segoe UI", 14, "bold")),
        ("Sub.TLabel", "#1e293b", "#94a3b8", ("Segoe UI", 9)), ("Treeview", "#1e293b", "#f1f5f9", ("Segoe UI", 9)),
        ("Treeview.Heading", "#334155", "#f8fafc", ("Segoe UI", 9, "bold")),
    ]:
        kw = {"background": bg} | ({"foreground": fg} if fg else {}) | ({"font": f} if f else {})
        if k == "Treeview":
            kw |= {"fieldbackground": bg, "rowheight": 26}
        s.configure(k, **kw)
    s.map("Treeview", background=[("selected", "#2563eb")])
    s.configure("Dark.TCombobox", fieldbackground="#0f172a", background="#334155", foreground="#f8fafc", arrowcolor="#38bdf8", bordercolor="#334155", lightcolor="#334155", darkcolor="#334155", padding=4)
    s.map("Dark.TCombobox", fieldbackground=[("readonly", "#0f172a")], selectbackground=[("readonly", "#0f172a")], selectforeground=[("readonly", "#f8fafc")], foreground=[("readonly", "#f8fafc")])

    top = ttk.Frame(app, padding=10)
    top.pack(fill=tk.X)
    app.lbl_app_title = ttk.Label(top, text=tr("app_title"), style="Header.TLabel")
    app.lbl_app_title.pack(side=tk.LEFT)
    bar = ttk.Frame(top)
    bar.pack(side=tk.RIGHT)

    def _switch_ui_lang(code: str) -> None:
        set_lang(code)
        from hub_views import apply_language_view
        apply_language_view(app, core_services)

    app.lang_btns = {}
    app.svc_btns = {}

    def _show_crash_log_in_terminal() -> None:
        base = os.path.dirname(os.path.abspath(__file__))
        found = False
        if hasattr(app, "log_box"):
            app.log_box.delete("1.0", tk.END)
        for fn in ("crash_log.txt", "boot_crash.log"):
            fp = os.path.join(base, fn)
            if os.path.exists(fp):
                found = True
                try:
                    with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                        lines = f.readlines()[-45:]
                    txt = "".join(lines).strip()
                    if txt and hasattr(app, "_log"):
                        app._log(f"\n=== {tr('crash.tail_header', '{fn} (latest lines)', fn=fn)} ===\n{txt}")
                except Exception:
                    pass
        if not found and hasattr(app, "_log"):
            app._log(f"✅ {tr('crash.logs_empty', 'Files crash_log.txt and boot_crash.log are empty or missing.')}")

    app.settings_drawer = tk.Frame(app, bg="#1e293b", highlightbackground="#38bdf8", highlightthickness=1)

    d_hdr = tk.Frame(app.settings_drawer, bg="#0f172a", padx=12, pady=8)
    d_hdr.pack(fill=tk.X)
    tk.Label(d_hdr, text=f"⚙️ {tr('settings.header', 'Settings & Controls')}", bg="#0f172a", fg="#38bdf8", font=("Segoe UI", 10, "bold")).pack(side=tk.LEFT)

    def _close_settings_drawer(_e=None) -> None:
        if app.settings_drawer.winfo_ismapped():
            app.settings_drawer.place_forget()
            app.btn_settings.configure(bg="#334155")

    def _toggle_settings_drawer() -> None:
        if app.settings_drawer.winfo_ismapped():
            _close_settings_drawer()
            return
        app.settings_drawer.place(relx=1.0, rely=0.0, x=-10, y=52, anchor="ne", width=360)
        app.settings_drawer.lift()
        app.btn_settings.configure(bg="#2563eb")
        from hub_views import update_svc_btns_view
        update_svc_btns_view(app, core_services)

    app.close_settings_drawer = _close_settings_drawer
    make_btn(d_hdr, "✕", "#334155", _close_settings_drawer).pack(side=tk.RIGHT)
    app.bind("<Escape>", _close_settings_drawer, add="+")

    d_body = tk.Frame(app.settings_drawer, bg="#1e293b", padx=12, pady=10)
    d_body.pack(fill=tk.BOTH, expand=True)

    tk.Label(d_body, text=f"🌐 {tr('settings.lang_title', 'Interface Language')}", bg="#1e293b", fg="#f8fafc", font=("Segoe UI", 9, "bold")).pack(anchor=tk.W)
    tk.Label(d_body, text=tr("settings.lang_hint", "Switches language of buttons, tabs, and panel statuses"), bg="#1e293b", fg="#94a3b8", font=("Segoe UI", 8)).pack(anchor=tk.W, pady=(0, 5))
    lrow = tk.Frame(d_body, bg="#1e293b")
    lrow.pack(fill=tk.X, pady=(0, 10))
    cur_l = get_lang()
    for code in SUPPORTED_LANGS:
        lb = make_btn(lrow, code, "#2563eb" if code == cur_l else "#334155", lambda c=code: _switch_ui_lang(c))
        lb.configure(padx=9, pady=4)
        lb.pack(side=tk.LEFT, padx=(0, 5))
        app.lang_btns[code] = lb

    tk.Label(d_body, text=f"⚙️ {tr('settings.services_title', 'Background Services')}", bg="#1e293b", fg="#f8fafc", font=("Segoe UI", 9, "bold")).pack(anchor=tk.W)
    svc_descs = {
        "autopilot": tr("svc.desc_autopilot", "Main server (8765): accepts tasks and communicates with AI"),
        "watcher": tr("svc.desc_watcher", "Monitors folders, checks .py syntax, and wakes the queue"),
        "bridge": tr("svc.desc_bridge", "Remote panel and PC screen access from mobile (iOS/Android)"),
    }
    for k, (lbl, _) in core_services.items():
        sitem = tk.Frame(d_body, bg="#0f172a", padx=8, pady=6)
        sitem.pack(fill=tk.X, pady=3)
        sb = make_btn(sitem, f"⚪ {lbl}", "#334155", lambda x=k: app.toggle_core_service(x))
        sb.configure(width=15, anchor="w")
        sb.pack(side=tk.LEFT)
        app.svc_btns[k] = sb
        tk.Label(sitem, text=svc_descs.get(k, tr("svc.desc_default", "Background system service")), bg="#0f172a", fg="#94a3b8", font=("Segoe UI", 8), wraplength=185, justify=tk.LEFT).pack(side=tk.LEFT, padx=(8, 0))

    tk.Label(d_body, text=f"🛠 {tr('settings.tools_title', 'Tools & Diagnostics')}", bg="#1e293b", fg="#f8fafc", font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, pady=(8, 2))
    tools_cfg = [
        ("btn_push_all", tr("push_all"), "#7c3aed", lambda: (_close_settings_drawer(), app.push_all_git()), tr("tool.push_all_desc", "Pushes changes of all whitelisted projects to GitHub")),
        ("btn_excel", tr("excel_tracker"), "#0284c7", lambda: (_close_settings_drawer(), app.open_excel()), tr("tool.excel_desc", "Opens the Excel spreadsheet with full task history")),
        ("btn_tokens", "📊 Токены", "#0f766e", lambda: (_close_settings_drawer(), __import__("hub_actions").open_token_stats_dialog(app)), "Показывает расход токенов за 1ч/3ч, мысли и топ просадок"),
        ("btn_ai_prompt", tr("ai_prompt"), "#0d9488", lambda: (app.copy_ai_system_prompt(), _close_settings_drawer()), tr("tool.prompt_desc", "Copies the system prompt for a new AI chat session")),
        ("btn_crash_log", "📄 Crash Log", "#b91c1c", lambda: (_close_settings_drawer(), _show_crash_log_in_terminal()), tr("tool.crash_desc", "Prints recent startup errors into the bottom log")),
    ]
    for attr_name, b_txt, b_col, b_cmd, b_desc in tools_cfg:
        titem = tk.Frame(d_body, bg="#0f172a", padx=8, pady=5)
        titem.pack(fill=tk.X, pady=3)
        tb = make_btn(titem, b_txt, b_col, b_cmd)
        tb.configure(width=15, anchor="w")
        tb.pack(side=tk.LEFT)
        setattr(app, attr_name, tb)
        tk.Label(titem, text=b_desc, bg="#0f172a", fg="#94a3b8", font=("Segoe UI", 8), wraplength=185, justify=tk.LEFT).pack(side=tk.LEFT, padx=(8, 0))

    app.btn_settings = make_btn(bar, "⚙️", "#334155", _toggle_settings_drawer)
    app.btn_settings.configure(padx=10, pady=4, font=("Segoe UI", 11, "bold"))
    app.btn_settings.pack(side=tk.RIGHT)

    dbar = ttk.Frame(app, padding=(10, 0, 10, 8))
    dbar.pack(fill=tk.X)
    app.btn_dept_left = make_btn(dbar, "◀", "#1e293b", lambda: app.dept_canvas.xview_scroll(-3, "units"))
    app.btn_dept_left.configure(padx=8, pady=4)
    app.btn_dept_left.pack(side=tk.LEFT, padx=(0, 4))
    dscroll_wrap = tk.Frame(dbar, bg="#0f172a")
    dscroll_wrap.pack(side=tk.LEFT, fill=tk.X, expand=True)
    app.dept_canvas = tk.Canvas(dscroll_wrap, height=34, bg="#0f172a", highlightthickness=0, bd=0, xscrollincrement=36)
    app.dept_canvas.pack(side=tk.TOP, fill=tk.X, expand=True)
    app.dept_inner = tk.Frame(app.dept_canvas, bg="#0f172a")
    app.dept_canvas.create_window((0, 0), window=app.dept_inner, anchor="nw")
    app.dept_inner.bind("<Configure>", lambda _e: app.dept_canvas.configure(scrollregion=app.dept_canvas.bbox("all")))
    app.dept_canvas.bind("<MouseWheel>", lambda e: app.dept_canvas.xview_scroll(int(-1 * (e.delta / 120)), "units"))

    def _rebuild_dept_buttons() -> None:
        for w in app.dept_inner.winfo_children():
            w.destroy()
        app.dept_btns = {}
        cur_d = getattr(app, "current_dept", None)
        for d in DEPARTMENTS:
            btn = tk.Button(
                app.dept_inner,
                text=d,
                font=("Segoe UI", 10, "bold"),
                bg="#2563eb" if d == cur_d else "#1e293b",
                fg="#e2e8f0",
                relief=tk.FLAT,
                padx=14,
                pady=6,
                cursor="hand2",
                command=lambda x=d: app.select_department(x),
            )
            btn.pack(side=tk.LEFT, padx=4)
            btn.bind("<MouseWheel>", lambda e: app.dept_canvas.xview_scroll(int(-1 * (e.delta / 120)), "units"))
            app.dept_btns[d] = btn
        app.dept_inner.update_idletasks()
        app.dept_canvas.configure(scrollregion=app.dept_canvas.bbox("all"))

    def _on_add_department() -> None:
        dept_name = simpledialog.askstring(tr("dept.new_title", "New Department"), tr("dept.new_prompt", "Enter new department name:"), parent=app)
        if not dept_name or not dept_name.strip():
            return
        clean_name = dept_name.strip()
        chosen_dir = filedialog.askdirectory(title=tr("dept.choose_dir", "Root directory for \"{name}\"", name=clean_name), initialdir=str(PROJECTS_ROOT), parent=app)
        if not chosen_dir:
            return
        if add_department(clean_name, chosen_dir):
            _rebuild_dept_buttons()
            app.select_department(clean_name)

    app.rebuild_dept_buttons = _rebuild_dept_buttons
    _rebuild_dept_buttons()
    app.btn_add_dept = make_btn(dbar, "+", "#16a34a", _on_add_department)
    app.btn_add_dept.configure(font=("Segoe UI", 11, "bold"), padx=12, pady=4)
    app.btn_add_dept.pack(side=tk.RIGHT, padx=(4, 0), anchor="n")
    app.btn_dept_right = make_btn(dbar, "▶", "#1e293b", lambda: app.dept_canvas.xview_scroll(3, "units"))
    app.btn_dept_right.configure(padx=8, pady=4)
    app.btn_dept_right.pack(side=tk.RIGHT, padx=(4, 0))

    body = ttk.Frame(app, padding=(10, 4, 10, 10))
    body.pack(fill=tk.BOTH, expand=True)
    left = ttk.Frame(body, width=250, style="Card.TFrame", padding=8)
    left.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))
    left.pack_propagate(False)
    phead = tk.Frame(left, bg="#1e293b")
    phead.pack(fill=tk.X, pady=(0, 6))
    app.lbl_projects_hdr = ttk.Label(phead, text=tr("projects_plugins"), background="#1e293b", foreground="#38bdf8", font=("Segoe UI", 10, "bold"))
    app.lbl_projects_hdr.pack(side=tk.LEFT)

    def _on_add_project() -> None:
        cur_dept = getattr(app, "current_dept", None) or next(iter(DEPARTMENTS), tr("dept.other", "Other"))
        base_dir = get_department_dir(cur_dept)
        dlg = tk.Toplevel(app)
        dlg.title(tr("proj.add_title", "Add project to \"{dept}\"", dept=cur_dept))
        dlg.configure(bg="#1e293b")
        dlg.resizable(False, False)
        dlg.transient(app)
        dlg.grab_set()
        tk.Label(dlg, text=tr("proj.dept_label", "Department: {dept}", dept=cur_dept), bg="#1e293b", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(anchor=tk.W, padx=12, pady=(10, 4))
        tk.Label(dlg, text=tr("proj.name_hint", "New project name (will be created in department folder):"), bg="#1e293b", fg="#cbd5e1", font=("Segoe UI", 9)).pack(anchor=tk.W, padx=12)
        name_var = tk.StringVar()
        ent = tk.Entry(dlg, textvariable=name_var, bg="#0f172a", fg="#f8fafc", insertbackground="#38bdf8", font=("Segoe UI", 10), relief=tk.FLAT, width=34)
        ent.pack(padx=12, pady=(4, 10), ipady=4)
        ent.focus_set()

        def _create_new(_e=None) -> None:
            raw = name_var.get().strip()
            if not raw:
                return
            proj_name = add_project_to_department(cur_dept, raw, create_if_missing=True)
            dlg.destroy()
            app.select_department(cur_dept)
            if proj_name in DEPARTMENTS.get(cur_dept, []):
                idx = DEPARTMENTS[cur_dept].index(proj_name)
                app.proj_list.selection_clear(0, tk.END)
                app.proj_list.selection_set(idx)
                app.select_project(proj_name, force=True)

        def _pick_existing() -> None:
            chosen = filedialog.askdirectory(title=tr("proj.pick_dir", "Select project folder for \"{dept}\"", dept=cur_dept), initialdir=str(base_dir), parent=dlg)
            if not chosen:
                return
            proj_name = add_project_to_department(cur_dept, chosen, create_if_missing=True)
            dlg.destroy()
            app.select_department(cur_dept)
            if proj_name in DEPARTMENTS.get(cur_dept, []):
                idx = DEPARTMENTS[cur_dept].index(proj_name)
                app.proj_list.selection_clear(0, tk.END)
                app.proj_list.selection_set(idx)
                app.select_project(proj_name, force=True)

        ent.bind("<Return>", _create_new)
        brow = tk.Frame(dlg, bg="#1e293b")
        brow.pack(fill=tk.X, padx=12, pady=(0, 12))
        make_btn(brow, f"✨ {tr('proj.create_new', 'Create new')}", "#16a34a", _create_new).pack(side=tk.LEFT, padx=(0, 6))
        make_btn(brow, f"📂 {tr('proj.select_folder', 'Select folder...')}", "#2563eb", _pick_existing).pack(side=tk.LEFT)

    app.btn_add_project = make_btn(phead, "+", "#16a34a", _on_add_project)
    app.btn_add_project.configure(font=("Segoe UI", 10, "bold"), padx=8, pady=1)
    app.btn_add_project.pack(side=tk.RIGHT)
    app.proj_list = tk.Listbox(left, bg="#0f172a", fg="#f8fafc", selectbackground="#2563eb", font=("Segoe UI", 10), relief=tk.FLAT, highlightthickness=0)
    app.proj_list.pack(fill=tk.BOTH, expand=True)
    app.proj_list.bind("<<ListboxSelect>>", lambda _e: app.select_project(app.proj_list.get(app.proj_list.curselection()[0]), force=True) if app.proj_list.curselection() else None)

    fbox = tk.Frame(left, bg="#0f172a", padx=8, pady=8, highlightbackground="#334155", highlightthickness=1)
    fbox.pack(fill=tk.X, pady=(8, 0))
    fhead = tk.Frame(fbox, bg="#0f172a")
    fhead.pack(fill=tk.X)
    tk.Label(fhead, text="⚡ AI FACTORY", bg="#0f172a", fg="#38bdf8", font=("Segoe UI", 9, "bold")).pack(side=tk.LEFT)
    app.lbl_factory_state = tk.Label(fhead, text=tr("state_stopped"), bg="#0f172a", fg="#94a3b8", font=("Segoe UI", 8, "bold"))
    app.lbl_factory_state.pack(side=tk.RIGHT)
    app.lbl_factory_proj = tk.Label(fbox, text=tr("factory.proj_none", "Project: —"), bg="#0f172a", fg="#cbd5e1", font=("Segoe UI", 8))
    app.lbl_factory_proj.pack(anchor=tk.W, pady=(3, 0))
    app.lbl_factory_task = tk.Label(fbox, text=tr("queue_free"), bg="#0f172a", fg="#ffa657", font=("Segoe UI", 8), wraplength=215, justify=tk.LEFT)
    app.lbl_factory_task.pack(anchor=tk.W, pady=(2, 6))
    frow = tk.Frame(fbox, bg="#0f172a")
    frow.pack(fill=tk.X)
    app.btn_factory_toggle = make_btn(frow, tr("btn_start"), "#16a34a", lambda: app.toggle_core_service("autopilot"))
    app.btn_factory_toggle.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
    app.btn_factory_reset = tk.Button(frow, text="🔄", width=3, bg="#b45309", fg="#fff", font=("Segoe UI", 9, "bold"), relief=tk.FLAT, pady=5, cursor="hand2", command=lambda: app.reset_factory_step())
    app.btn_factory_reset.pack(side=tk.RIGHT)

    right = ttk.Frame(body)
    right.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    ctrl = ttk.Frame(right, style="Card.TFrame", padding=10)
    ctrl.pack(fill=tk.X, pady=(0, 8))
    app.lbl_title = ttk.Label(ctrl, text="", background="#1e293b", foreground="#fff", font=("Segoe UI", 12, "bold"))
    app.lbl_title.pack(anchor=tk.W)
    app.lbl_stat = ttk.Label(ctrl, text="", style="Sub.TLabel")
    app.lbl_stat.pack(anchor=tk.W, pady=(2, 8))

    act = ttk.Frame(ctrl, style="Card.TFrame")
    act.pack(fill=tk.X)
    app.btn_add_task = make_btn(act, tr("btn_add_task"), "#2563eb", app.add_task)
    app.btn_add_task.pack(side=tk.LEFT, padx=(0, 5))
    from hub_views import toggle_gh_whitelist_view
    app.btn_gh_allow = make_btn(act, tr("btn_gh_allowed"), "#15803d", lambda: toggle_gh_whitelist_view(app))
    app.btn_gh_allow.pack(side=tk.LEFT, padx=4)
    app.btn_push_git = make_btn(act, tr("btn_push_git"), "#6d28d9", app.push_current_git)
    app.btn_push_git.pack(side=tk.LEFT, padx=4)
    app.btn_stress = make_btn(act, tr("btn_stress_test"), "#059669", app.run_factory_stress_test)
    app.btn_stress.pack(side=tk.LEFT, padx=5)
    app.btn_proc = make_btn(act, tr("btn_launch"), "#0d9488", app.toggle_proc)
    app.btn_proc.pack(side=tk.LEFT, padx=5)
    app.btn_restart_proc = make_btn(act, tr("btn_restart"), "#d97706", app.restart_proc)
    app.btn_restart_proc.pack(side=tk.LEFT, padx=5)
    app.btn_build = make_btn(act, tr("btn_build_jar"), "#d97706", app.build_artifact)
    app.btn_build.pack(side=tk.LEFT, padx=5)
    app.btn_build_all_jars = make_btn(act, tr("btn_build_all_jars"), "#b45309", app.build_all_twilight_jars)
    app.btn_build_all_jars.pack(side=tk.LEFT, padx=5)
    app.btn_jar_log = make_btn(act, tr("btn_jar_log"), "#0369a1", app.show_jar_build_log)
    app.btn_jar_log.pack(side=tk.LEFT, padx=5)
    app.btn_folder = make_btn(act, tr("btn_folder"), "#475569", lambda: os.startfile(str(PROJECTS_ROOT / app.current_project)) if (PROJECTS_ROOT / app.current_project).exists() else None)
    app.btn_folder.pack(side=tk.LEFT, padx=5)

    fbar = ttk.Frame(right, style="Card.TFrame", padding=(8, 6))
    fbar.pack(fill=tk.X, pady=(0, 6))
    app.scope_btns = {}
    app.status_btns = {}
    app.scope_keys = ["ALL", "ONLY"]
    app.status_keys = ["ALL", "В ОЧЕРЕДИ", "ГОТОВО", "ОШИБКА"]

    app.scope_frame = ttk.Frame(fbar, style="Card.TFrame")
    app.scope_var = tk.StringVar(value=tr("scope_all"))
    app.scope_combo = ttk.Combobox(app.scope_frame, textvariable=app.scope_var, values=[tr("scope_all"), tr("scope_only")], state="readonly", width=18, style="Dark.TCombobox", font=("Segoe UI", 9, "bold"))
    app.scope_combo.pack(side=tk.LEFT, padx=(0, 4))
    app.scope_combo.bind("<<ComboboxSelected>>", lambda _e: app.set_scope_filter(app.scope_keys[app.scope_combo.current()]) if app.scope_combo.current() >= 0 else None)

    app.status_var = tk.StringVar(value=tr("filter_all"))
    app.status_combo = ttk.Combobox(fbar, textvariable=app.status_var, values=[tr("filter_all"), tr("filter_queued"), tr("filter_done"), tr("filter_error")], state="readonly", width=16, style="Dark.TCombobox", font=("Segoe UI", 9, "bold"))
    app.status_combo.pack(side=tk.LEFT, padx=3)
    app.status_combo.bind("<<ComboboxSelected>>", lambda _e: app.set_status_filter(app.status_keys[app.status_combo.current()]) if app.status_combo.current() >= 0 else None)

    app.btn_refresh = make_btn(fbar, tr("btn_refresh"), "#0284c7", app.refresh_all)
    app.btn_refresh.pack(side=tk.RIGHT, padx=3)

    paned = tk.PanedWindow(right, orient=tk.VERTICAL, bg="#0f172a", sashwidth=5)
    paned.pack(fill=tk.BOTH, expand=True)
    app.right_paned = paned
    hf = ttk.Frame(paned)
    paned.add(hf, height=340)
    app.tree = ttk.Treeview(hf, columns=("id", "status", "task", "fin", "err"), show="headings")
    for c, t, w in [
        ("id", tr("col_id"), 45),
        ("status", tr("col_status"), 100),
        ("task", tr("col_task"), 440),
        ("fin", tr("col_time"), 125),
        ("err", tr("col_err"), 230),
    ]:
        app.tree.heading(c, text=t)
        app.tree.column(c, width=w, anchor=tk.CENTER if c in ("id", "status", "fin") else tk.W)
    for tag, bg, fg in [("ГОТОВО", "#14532d", "#dcfce7"), ("ОШИБКА", "#7f1d1d", "#fee2e2"), ("В ОЧЕРЕДИ", "#1e293b", "#fde047")]:
        app.tree.tag_configure(tag, background=bg, foreground=fg)
    sb = ttk.Scrollbar(hf, orient=tk.VERTICAL, command=app.tree.yview)
    app.tree.configure(yscrollcommand=sb.set)
    app.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
    sb.pack(side=tk.RIGHT, fill=tk.Y)
    app.tree.bind("<<TreeviewSelect>>", app.on_row_sel)

    app.tree_menu = tk.Menu(app.tree, tearoff=0, bg="#1e293b", fg="#f8fafc", activebackground="#2563eb", activeforeground="#ffffff")
    app.tree_menu.add_command(label=tr("menu_retry"), command=app.retry_selected_task)
    app.tree_menu.add_command(label=tr("menu_delete"), command=app.delete_selected_task)
    app.tree_menu.add_separator()
    app.tree_menu.add_command(label=tr("menu_copy"), command=app.copy_selected_task)
    app.tree.bind("<Button-3>", app.show_tree_menu)
    app.tree.bind("<Delete>", lambda _e: app.delete_selected_task())

    lf = ttk.Frame(paned, style="Card.TFrame", padding=6)
    paned.add(lf, height=220)
    lhead = ttk.Frame(lf, style="Card.TFrame")
    lhead.pack(fill=tk.X)
    app.lbl_term_hint = ttk.Label(lhead, text=tr("terminal_hint"), style="Sub.TLabel")
    app.lbl_term_hint.pack(side=tk.LEFT)
    app.btn_clear_log = make_btn(lhead, tr("btn_clear"), "#475569", app.clear_log)
    app.btn_clear_log.pack(side=tk.RIGHT, padx=(4, 0))
    app.btn_copy_log = make_btn(lhead, tr("btn_copy_log"), "#334155", app.copy_log_to_clipboard)
    app.btn_copy_log.pack(side=tk.RIGHT)

    tbar = ttk.Frame(lf, style="Card.TFrame")
    tbar.pack(side=tk.BOTTOM, fill=tk.X, pady=(4, 0))
    app.lbl_term_cwd = tk.Label(tbar, text="PS >", bg="#1e293b", fg="#38bdf8", font=("Consolas", 9, "bold"))
    app.lbl_term_cwd.pack(side=tk.LEFT, padx=(0, 6))
    app.term_entry = tk.Entry(tbar, bg="#0f172a", fg="#f8fafc", insertbackground="#38bdf8", font=("Consolas", 10), relief=tk.FLAT)
    app.term_entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)
    app.term_entry.bind("<Return>", lambda _e: app.run_terminal_command())
    app.term_entry.bind("<Up>", lambda _e: app.term_history_nav(-1))
    app.term_entry.bind("<Down>", lambda _e: app.term_history_nav(1))
    app.term_entry.bind("<Control-KeyPress>", app.on_term_ctrl_key)
    app.btn_term_run = make_btn(tbar, f"▶ {tr('term.run', 'Run')}", "#16a34a", app.run_terminal_command)
    app.btn_term_run.pack(side=tk.LEFT, padx=(6, 0))
    app.btn_term_stop = make_btn(tbar, tr("btn_stop"), "#dc2626", app.stop_terminal_command)
    app.btn_term_stop.pack(side=tk.LEFT, padx=(4, 0))

    app.log_box = tk.Text(lf, bg="#020617", fg="#e2e8f0", insertbackground="#38bdf8", selectbackground="#2563eb", font=("Consolas", 9), relief=tk.FLAT, height=6, wrap=tk.WORD)
    app.log_box.pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=(4, 0))
    from hub_views import bind_interactive_log_box
    bind_interactive_log_box(app)
