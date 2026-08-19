# src/steps/step1_ods_crawl.py
TAB_TITLE = "第1步 网页数据采集(ODS)"

import tkinter as tk
from tkinter import ttk, messagebox
import os
import threading
import multiprocessing
import asyncio
import traceback
import re
import sys

from src.constants import (
    CFG_ODS_CONFIG_PATH,
    CFG_MDM_CONFIG_PATH,
    CFG_ODS_SITE_COLLECT,
    CFG_ODS_COLLECT_MODE,
    CFG_ODS_API_URL,
    CFG_ODS_DOM_SELECTORS,
    CFG_ODS_SAVE_DIR,
    ODS_DEFAULT_OUTPUT_DIR,
    CFG_MDM_SITE_KEY,
    CFG_MDM_SITE_NAME,
    CFG_MDM_WEB_URL,
    UI_COL_SITE_KEY,
    UI_COL_SITE_NAME,
    UI_COL_WEB_URL,
    COLOR_BG,
    UI_STATUS_COLOR_MAP
)
from src.config_io import load_config, save_config, batch_merge_mdm_to_ods, calc_ods_orphan_sites, drop_ods_orphan_sites


def _dom_subprocess_entry(site_key):
    """子进程入口，独立进程运行dom采集面板，webview可以正常占用主线程"""
    import subprocess
    script_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../collector_get_dom.py"))
    subprocess.run([sys.executable, script_path, "--site-key", site_key])


class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        self.timer_show = None
        self.timer_hide = None
        widget.bind("<Enter>", self.on_enter)
        widget.bind("<Leave>", self.on_leave)

    def on_enter(self, event):
        if self.timer_hide:
            self.widget.after_cancel(self.timer_hide)
            self.timer_hide = None
        if not self.tip and not self.timer_show:
            self.timer_show = self.widget.after(250, self.show)

    def show(self):
        self.timer_show = None
        x = self.widget.winfo_rootx() + self.widget.winfo_width() + 1
        y = self.widget.winfo_rooty() + self.widget.winfo_height()-10
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        tk.Label(self.tip, text=self.text, bg="#ffffe0", relief="solid", bd=1, font=("",9)).pack()

    def on_leave(self, event):
        if self.timer_show:
            self.widget.after_cancel(self.timer_show)
            self.timer_show = None
        if self.tip and not self.timer_hide:
            self.timer_hide = self.widget.after(150, self.hide)

    def hide(self):
        self.timer_hide = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


class PageClass:
    CFG_FLAG_TEMP_NEW = "_temp_new"

    def __init__(self, parent_frame):
        self.mdm_data = load_config(CFG_MDM_CONFIG_PATH)
        if not isinstance(self.mdm_data, list):
            self.mdm_data = []

        ods_cfg = load_config(CFG_ODS_CONFIG_PATH)
        self.raw_dir = ods_cfg.get(CFG_ODS_SAVE_DIR, ODS_DEFAULT_OUTPUT_DIR)
        os.makedirs(self.raw_dir, exist_ok=True)

        self._collect_thread = None
        self.show_ext_btn = False  # 扩展按钮默认隐藏

        self.parent = parent_frame
        self.parent.columnconfigure(0, weight=1)
        self.parent.rowconfigure(1, weight=1)

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("My.TButton", background="#FFFFFF", foreground="#1976D2")
        style.map("My.TButton", background=[("active", "#E3F2FD")])
        style.layout("My.Combobox", style.layout("TCombobox"))
        style.configure("My.Combobox", foreground="#1976D2")

        # ==========【修复】增加top_inner，anchor="n"，消除展开抖动，和step2/step3统一布局 ==========
        top_frm = tk.Frame(parent_frame, bg=COLOR_BG)
        top_frm.grid(row=0, column=0, sticky="ew", padx=8, pady=(4, 4))

        top_inner = tk.Frame(top_frm, bg=COLOR_BG)
        top_inner.pack(side="left", anchor="n")

        self.btn_main_frm = tk.Frame(top_inner, bg=COLOR_BG)
        self.btn_main_frm.pack(side="left")

        ttk.Button(self.btn_main_frm, text="➕ 新增一行", style="My.TButton", command=self.add_new_empty_row).pack(side="left", padx=2)
        ttk.Button(self.btn_main_frm, text="🔄 刷新列表", style="My.TButton", command=self.render_list).pack(side="left", padx=2)

        self.btn_toggle_adv = ttk.Button(self.btn_main_frm, text="> 更多", width=6, style="My.TButton", command=self.toggle_ext_panel)
        self.btn_toggle_adv.pack(side="left", padx=2)

        # 可隐藏扩展面板，挂载top_inner下
        self.ext_panel = tk.Frame(top_inner, bg=COLOR_BG)
        self.btn_clean_orphan = ttk.Button(self.ext_panel, text="🧹清理ODS中废弃配置", style="My.TButton", command=self.clean_ods_orphan_config)
        self.btn_clean_orphan.pack(side="left", padx=2)

        scroll_container = ttk.Frame(parent_frame)
        scroll_container.grid(row=1, column=0, sticky="nsew", padx=8, pady=(0, 4))
        scroll_container.columnconfigure(0, weight=1)
        scroll_container.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(scroll_container, bg=COLOR_BG)
        vsb = ttk.Scrollbar(scroll_container, orient="vertical", command=self.canvas.yview)
        self.scroll_frm = tk.Frame(self.canvas, bg="#FFFFFF")
        self.scroll_frm.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.create_window((0, 0), window=self.scroll_frm, anchor="nw")
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        self.status_var = tk.StringVar(value="💡 就绪")
        self.status_label = tk.Label(
            parent_frame,
            textvariable=self.status_var,
            font=("", 10),
            anchor="w",
            padx=8,
            pady=2,
            bg="white"
        )
        self.status_label.grid(row=2, column=0, sticky="nsew", padx=8)

        self.render_list()

    def toggle_ext_panel(self):
        """切换扩展按钮面板显示/隐藏；增加anchor="n"，横向展开不向下挤压"""
        self.show_ext_btn = not self.show_ext_btn
        if self.show_ext_btn:
            self.ext_panel.pack(side="left", padx=(6,0), anchor="n")
            self.btn_toggle_adv.config(text="< 收起")
        else:
            self.ext_panel.pack_forget()
            self.btn_toggle_adv.config(text="> 更多")

    def clean_ods_orphan_config(self):
        """清理ods_config.json孤儿站点配置；磁盘CSV不动"""
        from src.ui_dialogs import open_batch_delete_dialog

        ods_cfg = load_config(CFG_ODS_CONFIG_PATH)
        ods_site_coll = ods_cfg.get(CFG_ODS_SITE_COLLECT, {})

        orphan_list = calc_ods_orphan_sites(
            mdm_site_list=self.mdm_data,
            mdm_field_site_key=CFG_MDM_SITE_KEY,
            ods_site_collection=ods_site_coll
        )
        if not orphan_list:
            messagebox.showinfo("提示", "ODS配置无孤儿站点")
            self.set_status("ODS配置无孤儿站点", "info")
            return

        def on_confirm(selected_keys):
            new_sites, modified = drop_ods_orphan_sites(ods_site_coll, selected_keys)
            if modified:
                ods_cfg[CFG_ODS_SITE_COLLECT] = new_sites
                save_config(ods_cfg, CFG_ODS_CONFIG_PATH)
                self.set_status(f"已清理ODS孤儿站点：{','.join(selected_keys)}", "success")
                self.render_list()

        open_batch_delete_dialog(
            parent=self.parent,
            title="清理ODS孤儿站点配置",
            tip_text="仅删除ODS采集配置，磁盘原始CSV文件保留",
            item_list=orphan_list,
            on_confirm=on_confirm
        )

    def _save_mdm_file(self):
        save_config(self.mdm_data, CFG_MDM_CONFIG_PATH)

    def set_status(self, msg: str, msg_type: str = "info"):
        colors = UI_STATUS_COLOR_MAP
        c = colors.get(msg_type, colors["info"])
        if not any(msg.startswith(icon) for icon in ["💡", "✅", "⚠️", "❌", "▶"]):
            msg = f"{c['icon']} {msg}"
        self.status_var.set(msg)
        self.status_label.config(bg=c["bg"], fg=c["fg"])

    def add_new_empty_row(self):
        for item in self.mdm_data:
            if item.get(self.CFG_FLAG_TEMP_NEW, False):
                self.set_status("存在未保存的空行，请先保存或删除", "warning")
                messagebox.showwarning("提示", "⚠️ 存在未保存的空行，请先保存或删除")
                return
        new_row = {
            CFG_MDM_SITE_KEY: "",
            CFG_MDM_SITE_NAME: "",
            CFG_MDM_WEB_URL: "",
            self.CFG_FLAG_TEMP_NEW: True
        }
        self.mdm_data.append(new_row)
        self.set_status("新行已添加，请填写内容后点击保存", "warning")
        self.render_list()

    def _thread_run_site(self, site_key, collect_mode):
        try:
            if collect_mode == "api":
                from src.collector_get_json import run_collector
                asyncio.run(run_collector(CFG_ODS_CONFIG_PATH, site_key, self.raw_dir))
                self.parent.after(0, lambda: self.set_status(f"{site_key} 采集结束", "success"))
                self.parent.after(0, lambda: messagebox.showinfo("完成", f"{site_key} 采集结束"))
            elif collect_mode == "dom":
                p = multiprocessing.Process(target=_dom_subprocess_entry, args=(site_key,), daemon=True)
                p.start()
                self.parent.after(0, lambda: self.set_status(f"{site_key} DOM拾取面板已打开，请在面板操作，关闭采集弹窗结束采集", "running"))
                return
            else:
                raise RuntimeError(f"不支持采集模式:{collect_mode}")
        except Exception as e:
            self.parent.after(0, lambda: messagebox.showerror("采集错误", f"{site_key} 异常：{e}"))
            traceback.print_exc()

    def render_list(self):
        for w in self.scroll_frm.winfo_children():
            w.destroy()

        col_weights = [(0, 0), (1, 0), (2, 0), (3, 1), (4, 0)]
        for col, weight in col_weights:
            self.scroll_frm.columnconfigure(col, weight=weight)

        headers = ["操作", UI_COL_SITE_KEY, UI_COL_SITE_NAME, UI_COL_WEB_URL, "采集操作"]
        for col, text in enumerate(headers):
            tk.Label(self.scroll_frm, text=text, font=("", 10, "bold")).grid(
                row=0, column=col, padx=2, pady=4, sticky="w"
            )

        has_temp = any(item.get(self.CFG_FLAG_TEMP_NEW, False) for item in self.mdm_data)
        self.set_status(
            "存在未保存的行（黄色高亮），请填写后点击保存" if has_temp else f"共 {len(self.mdm_data)} 个站点，就绪",
            "warning" if has_temp else "info"
        )

        mode_options_display = ["接口捕获", "DOM解析"]
        mode_options_real = ["api", "dom"]
        ods_cfg = load_config(CFG_ODS_CONFIG_PATH)
        ods_site_dict = ods_cfg.get(CFG_ODS_SITE_COLLECT, {})

        for row_idx, mdm_item in enumerate(self.mdm_data, start=1):
            is_temp = mdm_item.get(self.CFG_FLAG_TEMP_NEW, False)
            bg = "#fff3cd" if is_temp else "white"
            fg = "#856404" if is_temp else "black"

            e_key = tk.Entry(self.scroll_frm, bg=bg, fg=fg, width=8)
            e_key.insert(0, mdm_item.get(CFG_MDM_SITE_KEY, ""))
            ToolTip(e_key, "(唯一)只能输入字母数字")

            e_name = tk.Entry(self.scroll_frm, bg=bg, fg=fg, width=10)
            e_name.insert(0, mdm_item.get(CFG_MDM_SITE_NAME, ""))

            e_web = tk.Entry(self.scroll_frm, bg=bg, fg=fg, width=40)
            e_web.insert(0, mdm_item.get(CFG_MDM_WEB_URL, ""))

            op_main_frm = tk.Frame(self.scroll_frm, bg="#FFFFFF")
            btn_save = ttk.Button(op_main_frm, text="💾 保存", style="My.TButton", width=7)
            btn_save.pack(side="left", padx=2)
            ToolTip(btn_save, "保存主数据到MDM")

            btn_del = ttk.Button(op_main_frm, text="🗑 删除", style="My.TButton", width=7)
            btn_del.pack(side="left", padx=2)
            ToolTip(btn_del, "删除本条主数据")

            op_run_frm = tk.Frame(self.scroll_frm, bg="#FFFFFF")
            mode_var = tk.StringVar()
            cb_mode = ttk.Combobox(
                op_run_frm,
                textvariable=mode_var,
                values=mode_options_display,
                state="readonly",
                width=8,
                style="My.Combobox"
            )
            sk = mdm_item.get(CFG_MDM_SITE_KEY, "")
            saved_mode = ods_site_dict.get(sk, {}).get(CFG_ODS_COLLECT_MODE, "api")
            idx_real = mode_options_real.index(saved_mode) if saved_mode in mode_options_real else 0
            cb_mode.current(idx_real)
            cb_mode.pack(side="left", padx=2)

            btn_run = ttk.Button(op_run_frm, text="▶ 采集", style="My.TButton", width=7)
            btn_run.pack(side="left", padx=2)
            ToolTip(btn_run, "启动采集；下拉框选择接口捕获 / DOM解析")

            def make_save(idx=row_idx-1, mi=mdm_item, ek=e_key, en=e_name, ew=e_web):
                nk, nn, nw = ek.get().strip(), en.get().strip(), ew.get().strip()
                if not all([nk, nn, nw]):
                    self.set_status(f"{UI_COL_SITE_KEY}、{UI_COL_SITE_NAME}、{UI_COL_WEB_URL}不能为空", "warning")
                    messagebox.showwarning("校验", f"{UI_COL_SITE_KEY}、{UI_COL_SITE_NAME}、{UI_COL_WEB_URL}不能为空！")
                    return
                if not re.match(r'^[a-zA-Z0-9]+$', nk):
                    self.set_status(f"{UI_COL_SITE_KEY}只能是字母数字", "error")
                    messagebox.showerror("错误", f"{UI_COL_SITE_KEY}只能是字母数字(a‑z,A‑Z,0‑9)")
                    return
                for i, it in enumerate(self.mdm_data):
                    if i == idx:
                        continue
                    if it.get(CFG_MDM_SITE_KEY) == nk:
                        self.set_status(f"{UI_COL_SITE_KEY}[{nk}]已存在", "error")
                        messagebox.showerror("错误", f"{UI_COL_SITE_KEY} {nk} 已存在")
                        return
                mi[CFG_MDM_SITE_KEY] = nk
                mi[CFG_MDM_SITE_NAME] = nn
                mi[CFG_MDM_WEB_URL] = nw
                if self.CFG_FLAG_TEMP_NEW in mi:
                    del mi[self.CFG_FLAG_TEMP_NEW]
                self._save_mdm_file()
                self.set_status(f"已保存主数据：{nk}", "success")
                messagebox.showinfo("保存成功", f"✅ 主数据 {nk} 已保存！")
                self.render_list()

            def make_run(idx=row_idx-1, mi=mdm_item, m_var=mode_var):
                if mi.get(self.CFG_FLAG_TEMP_NEW, False):
                    self.set_status("请先保存主数据再运行", "warning")
                    messagebox.showwarning("提示", "⚠️ 请先保存主数据再运行")
                    return
                if self._collect_thread is not None and self._collect_thread.is_alive():
                    self.set_status("已有采集正在运行，请等待结束", "warning")
                    messagebox.showwarning("忙碌", "已有采集任务正在运行，请等待结束！")
                    return
                site_key = mi.get(CFG_MDM_SITE_KEY)
                disp_val = m_var.get()
                ui_collect_mode = mode_options_real[mode_options_display.index(disp_val)]
                try:
                    mdm_sites = load_config(CFG_MDM_CONFIG_PATH)
                    ods_disk_cfg = load_config(CFG_ODS_CONFIG_PATH)
                    ods_disk_sites = ods_disk_cfg.setdefault(CFG_ODS_SITE_COLLECT, {})
                    default_ods_template = {
                        CFG_MDM_SITE_KEY: "",
                        CFG_MDM_SITE_NAME: "",
                        CFG_MDM_WEB_URL: "",
                        CFG_ODS_COLLECT_MODE: "api",
                        CFG_ODS_API_URL: "",
                        CFG_ODS_DOM_SELECTORS: [],
                    }
                    new_ods_sites, has_change = batch_merge_mdm_to_ods(
                        ods_site_collection=ods_disk_sites,
                        mdm_site_collection=mdm_sites,
                        mdm_field_site_key=CFG_MDM_SITE_KEY,
                        mdm_field_site_name=CFG_MDM_SITE_NAME,
                        mdm_field_web_url=CFG_MDM_WEB_URL,
                        default_ods_site=default_ods_template
                    )
                    if has_change:
                        ods_disk_cfg[CFG_ODS_SITE_COLLECT] = new_ods_sites
                        save_config(ods_disk_cfg, CFG_ODS_CONFIG_PATH)
                        self.set_status("已同步MDM主数据到ODS", "success")
                    ods_sites = ods_disk_cfg.setdefault(CFG_ODS_SITE_COLLECT, {})
                    if site_key in ods_sites:
                        ods_sites[site_key][CFG_ODS_COLLECT_MODE] = ui_collect_mode
                        save_config(ods_disk_cfg, CFG_ODS_CONFIG_PATH)
                except Exception as sync_err:
                    traceback.print_exc()
                    self.set_status(f"MDM同步警告：{str(sync_err)}", "warning")
                self.set_status(f"正在启动 {site_key} ...", "running")
                self._collect_thread = threading.Thread(
                    target=self._thread_run_site,
                    args=(site_key, ui_collect_mode),
                    daemon=True
                )
                self._collect_thread.start()

            def make_del(idx=row_idx-1, mi=mdm_item):
                sk = mi.get(CFG_MDM_SITE_KEY, "")
                if not messagebox.askyesno("确认", f"确定删除主数据 {sk}？"):
                    return
                del self.mdm_data[idx]
                self._save_mdm_file()
                self.set_status(f"已删除主数据：{sk}", "info")
                self.render_list()

            btn_run.configure(command=make_run)
            btn_save.configure(command=make_save)
            btn_del.configure(command=make_del)

            op_main_frm.grid(row=row_idx, column=0, padx=2, pady=4, sticky="w")
            e_key.grid(row=row_idx, column=1, padx=2, pady=4, sticky="ew")
            e_name.grid(row=row_idx, column=2, padx=2, pady=4, sticky="ew")
            e_web.grid(row=row_idx, column=3, padx=2, pady=4, sticky="ew")
            op_run_frm.grid(row=row_idx, column=4, padx=2, pady=4, sticky="w")