# src/steps/step3_ads_export.py
TAB_TITLE = "第3步 汇总输出(ADS)"

import tkinter as tk
from tkinter import ttk, messagebox
import os
import glob
import subprocess
import sys
import json

from src.constants import (
    CFG_ADS_CONFIG_PATH,
    CFG_ADS_OUTPUT_DIR,
    CFG_ADS_OUTPUT_FILENAME,
    DWD_MERGE_SUFFIX,
    ADS_DEFAULT_OUTPUT_DIR,
    ADS_DEFAULT_OUTFILE_FILENAME,
    COLOR_BG,
    UI_STATUS_COLOR_MAP
)
from src.etl_core import generate_ads_reports

class PageClass:
    def __init__(self, parent_frame):
        self.parent = parent_frame
        self.dwd_dir = "dwd_data"

        # 加载ads配置
        self.ads_cfg = self.load_ads_config()
        self.ads_dir = self.ads_cfg.get(CFG_ADS_OUTPUT_DIR,ADS_DEFAULT_OUTPUT_DIR)
        self.ads_filename = self.ads_cfg.get(CFG_ADS_OUTPUT_FILENAME,ADS_DEFAULT_OUTFILE_FILENAME)
        self.excel_source = os.path.join(self.ads_dir, self.ads_filename)

        os.makedirs(self.dwd_dir, exist_ok=True)
        os.makedirs(self.ads_dir, exist_ok=True)

        parent_frame.columnconfigure(0, weight=1)
        parent_frame.rowconfigure(1, weight=1)

        style = ttk.Style()
        style.theme_use('clam')

        style.configure("My.TButton", background="#FFFFFF", foreground="#1976D2")
        style.map("My.TButton", background=[("active", "#E3F2FD")])

        # =========【统一布局范式】top_frm + top_inner，和step1、step2保持完全一致 =========
        top_frm = tk.Frame(parent_frame, bg=COLOR_BG)
        top_frm.grid(row=0, column=0, sticky="ew", padx=8, pady=4)

        top_inner = tk.Frame(top_frm, bg=COLOR_BG)
        top_inner.pack(side="left", anchor="n")

        btn_wrap = tk.Frame(top_inner, bg=COLOR_BG)
        btn_wrap.pack(side="left")

        ttk.Button(btn_wrap, text="🔄 刷新", style="My.TButton", command=self.refresh).pack(side="left", padx=3)
        ttk.Button(btn_wrap, text="▶ 生成汇总数据", style="My.TButton", command=self.make_report).pack(side="left", padx=3)
        ttk.Button(btn_wrap, text="📂 打开Excel文件", style="My.TButton", command=self.open_excel).pack(side="left", padx=3)

        # 文件列表容器
        frame_tree = tk.Frame(parent_frame,bg=COLOR_BG)
        frame_tree.grid(row=1, column=0, sticky="nsew", padx=8, pady=4)
        frame_tree.columnconfigure(0, weight=1)
        frame_tree.rowconfigure(2, weight=1)

        # 提示文字
        tk.Label(frame_tree, text="⚠ DWD文件有变动后，请先点击【🔄 刷新】再操作", fg="#c0392b")\
            .grid(row=0, column=0, sticky="w", pady=(0,4))
        tk.Label(frame_tree, text="DWD清洗文件列表").grid(row=1, column=0, sticky="w")

        self.tree = ttk.Treeview(
            frame_tree,
            columns=("site", "file", "state"),
            show="headings",
            height=15
        )
        self.tree.heading("site", text="站点")
        self.tree.heading("file", text="文件名")
        self.tree.heading("state", text="状态")
        self.tree.column("site", width=120)
        self.tree.column("file", width=300)
        self.tree.column("state", width=130)

        scroll = ttk.Scrollbar(frame_tree, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        scroll.grid(row=2, column=1, sticky="ns")
        self.tree.grid(row=2, column=0, sticky="nsew")

        # 底部状态栏，与step1/step2样式对齐
        status_frame = tk.Frame(parent_frame, bg="white")
        status_frame.grid(row=2, column=0, sticky="ew", padx=8)
        self.status_text = tk.StringVar(value="就绪，请先点击【🔄 刷新】加载DWD文件列表")
        self.status_label = tk.Label(status_frame, textvariable=self.status_text, anchor="w", padx=8, pady=2, bg="white")
        self.status_label.pack(fill="x")

        # 初始化不自动刷新，打开页面为空表
        # self.refresh()

    def _is_tree_empty(self):
        return len(self.tree.get_children()) == 0

    def _alert_need_refresh(self):
        messagebox.showwarning("操作拦截", "DWD文件有变动，请先点击【🔄 刷新】再执行该操作")

    def load_ads_config(self):
        """读取ads_config.json，文件不存在返回默认字典"""
        default_cfg = {
            CFG_ADS_OUTPUT_DIR: ADS_DEFAULT_OUTPUT_DIR,
            CFG_ADS_OUTPUT_FILENAME: ADS_DEFAULT_OUTFILE_FILENAME
        }
        if not os.path.exists(CFG_ADS_CONFIG_PATH):
            return default_cfg
        try:
            with open(CFG_ADS_CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return default_cfg

    def set_status(self, msg, typ="info"):
        cfg = UI_STATUS_COLOR_MAP.get(typ, UI_STATUS_COLOR_MAP["info"])
        msg = f"{cfg['icon']} {msg}"
        self.status_text.set(msg)
        self.status_label.config(bg=cfg["bg"], fg=cfg["fg"])

    def refresh(self):
        self.set_status("就绪", "info")
        self.tree.delete(*self.tree.get_children())
        files = glob.glob(os.path.join(self.dwd_dir, f"*{DWD_MERGE_SUFFIX}"))
        if not files:
            self.set_status("暂无DWD数据，请先完成第二步清洗", "warning")
            return
        for path in sorted(files):
            name = os.path.basename(path)
            site = name.replace(DWD_MERGE_SUFFIX, "")
            self.tree.insert("", tk.END, values=(site, name, "✅ 已就绪"))
        self.set_status(f"检测到 {len(files)} 个站点文件", "info")

    def make_report(self):
        if self._is_tree_empty():
            self._alert_need_refresh()
            return
        self.set_status("正在合并数据生成汇总Excel...", "running")
        if not glob.glob(os.path.join(self.dwd_dir, f"*{DWD_MERGE_SUFFIX}")):
            messagebox.showerror("错误", "请先执行第二步数据转换")
            self.set_status("数据缺失", "error")
            return
        try:
            generate_ads_reports(
                dwd_dir=self.dwd_dir,
                ads_dir=self.ads_dir,
                out_excel=self.excel_source
            )
            self.set_status("汇总数据生成完成", "success")
            messagebox.showinfo("完成", "汇总数据已生成\n点击确定后自动打开Excel")
            self.open_excel()
            self.refresh()
        except Exception as e:
            messagebox.showerror("生成失败", str(e))
            self.set_status(f"失败：{str(e)}", "error")

    def open_excel(self):
        if self._is_tree_empty():
            self._alert_need_refresh()
            return
        if not os.path.exists(self.excel_source):
            messagebox.showwarning("缺少数据", "请先生成汇总Excel数据")
            return
        try:
            if sys.platform == "win32":
                os.startfile(self.excel_source)
            elif sys.platform == "darwin":
                subprocess.run(["open", self.excel_source])
            else:
                subprocess.run(["xdg-open", self.excel_source])
            self.set_status("Excel已打开", "success")
        except Exception as e:
            messagebox.showerror("打开失败", str(e))
            self.set_status(f"打开失败：{str(e)}", "error")