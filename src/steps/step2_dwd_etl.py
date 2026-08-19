# src/steps/step2_dwd_etl.py
TAB_TITLE = "第2步 数据转换(DWD)"

import tkinter as tk
from tkinter import ttk, messagebox
import os
import glob

from src.constants import (
    CFG_DWD_CONFIG_PATH,
    DEFAULT_DWD_TPL,
    CFG_DWD_RULE_MAP,
    CFG_MDM_SITE_KEY,
    CFG_MDM_SITE_NAME,
    CFG_DWD_FIELD_MAPPING,
    CFG_DWD_COLUMN_FORMAT,
    CFG_DWD_GLOBAL_COLUMNS,
    CFG_DWD_SAVE_DIR,
    DWD_DEFAULT_OUTPUT_DIR,
    CFG_MDM_CONFIG_PATH,
    FORMAT_OPTIONS,
    CFG_ODS_CONFIG_PATH,
    CFG_ODS_SAVE_DIR,
    ODS_DEFAULT_OUTPUT_DIR,
    COLOR_BG,
    UI_STATUS_COLOR_MAP
)
from src.config_io import (
    load_config,
    save_config,
    ensure_config_exists,
    batch_merge_mdm_to_dwd,
    calc_unused_dwd_fields,
    drop_unused_dwd_fields
)
from src.etl_core import check_single_site, export_site_data
from src.ui_dialogs import edit_list, edit_mapping_with_format, open_batch_delete_dialog


class PageClass:
    def __init__(self, parent_frame):
        self.parent = parent_frame
        self.show_ext_btn = False  # 和step1变量名保持一致，横向扩展开关

        ods_cfg = load_config(CFG_ODS_CONFIG_PATH)
        self.ods_dir = ods_cfg.get(CFG_ODS_SAVE_DIR, ODS_DEFAULT_OUTPUT_DIR)

        ensure_config_exists(CFG_DWD_CONFIG_PATH, DEFAULT_DWD_TPL)
        dwd_cfg = load_config(CFG_DWD_CONFIG_PATH)
        self.dwd_dir = dwd_cfg.get(CFG_DWD_SAVE_DIR, DWD_DEFAULT_OUTPUT_DIR)

        os.makedirs(self.ods_dir, exist_ok=True)
        os.makedirs(self.dwd_dir, exist_ok=True)

        parent_frame.columnconfigure(0, weight=1)
        parent_frame.rowconfigure(2, weight=1)

        style = ttk.Style()
        style.theme_use('clam')
        style.configure("My.TButton", background="#FFFFFF", foreground="#1976D2")
        style.map("My.TButton", background=[("active", "#E3F2FD")])

        # ========== 顶部按钮区，100%复刻step1布局结构 ==========
        top_frm = tk.Frame(parent_frame, bg=COLOR_BG)
        top_frm.grid(row=0, column=0, sticky="ew", padx=8, pady=4)

        top_inner = tk.Frame(top_frm, bg=COLOR_BG)
        top_inner.pack(side="left", anchor="n")

        self.btn_main_frm = tk.Frame(top_inner, bg=COLOR_BG)
        self.btn_main_frm.pack(side="left")

        ttk.Button(self.btn_main_frm, text="🔄 MDM同步+刷新", style="My.TButton", command=self.mdm_sync_and_refresh).pack(side="left", padx=2)
        ttk.Button(self.btn_main_frm, text="📋 全局输出列", style="My.TButton", command=self.open_global_cfg).pack(side="left", padx=2)
        ttk.Button(self.btn_main_frm, text="✅校验+▶转换生成DW明细", style="My.TButton", command=self.batch_transform).pack(side="left", padx=2)

        self.btn_toggle_adv = ttk.Button(self.btn_main_frm, text="> 更多", width=6, style="My.TButton", command=self.toggle_ext_panel)
        self.btn_toggle_adv.pack(side="left", padx=2)

        # 横向扩展面板，和主按钮同一行，初始化隐藏，同step1
        self.ext_panel = tk.Frame(top_inner, bg=COLOR_BG)
        ttk.Button(self.ext_panel, text="🧹清理废弃映射字段", style="My.TButton", command=self.clean_obsolete_fields).pack(side="left", padx=2)
        ttk.Button(self.ext_panel, text="🧹清理废弃站点", style="My.TButton", command=self.clean_obsolete_sites).pack(side="left", padx=2)

        # ========== 表格区域 ==========
        tree_frame = tk.Frame(parent_frame, bg=COLOR_BG)
        tree_frame.grid(row=2, column=0, sticky="nsew", padx=8, pady=4)
        tree_frame.columnconfigure(0, weight=1)
        tree_frame.rowconfigure(1, weight=1)

        tk.Label(tree_frame, text="⚠ ODS/MDM改动后，请先【🔄 MDM同步+刷新】；双击行编辑字段映射", fg="#c0392b")\
            .grid(row=0, column=0, sticky="nw", pady=(0,4))

        self.tree = ttk.Treeview(
            tree_frame,
            columns=("site", "site_name", "files", "state"),
            show="headings",
            height=15
        )
        self.tree.heading("site", text="站点标识")
        self.tree.heading("site_name", text="站点名称")
        self.tree.heading("files", text="原始文件数")
        self.tree.heading("state", text="校验状态")
        self.tree.column("site", width=120)
        self.tree.column("site_name", width=140)
        self.tree.column("files", width=80)
        self.tree.column("state", width=200)

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)

        vsb.grid(row=1, column=1, sticky="ns")
        self.tree.grid(row=1, column=0, sticky="nsew")

        self.tree.bind("<Double-1>", self.edit_mapping_win)

        # ========== 状态栏 ==========
        status_frm = tk.Frame(parent_frame, bg="white")
        status_frm.grid(row=3, column=0, sticky="ew", padx=8)
        self.status_var = tk.StringVar(value="就绪，ODS/MDM改动后请先MDM同步+刷新")
        self.status_label = tk.Label(status_frm, textvariable=self.status_var, anchor="w", padx=8, pady=2, bg="white")
        self.status_label.pack(fill="x")

    def toggle_ext_panel(self):
        """完全复制step1横向切换逻辑：向右展开，不改变垂直高度，无抖动"""
        self.show_ext_btn = not self.show_ext_btn
        if self.show_ext_btn:
            self.ext_panel.pack(side="left", padx=(6,0), anchor="n")
            self.btn_toggle_adv.config(text="< 收起")
        else:
            self.ext_panel.pack_forget()
            self.btn_toggle_adv.config(text="> 更多")

    def _is_tree_empty(self):
        return len(self.tree.get_children()) == 0

    def _alert_need_refresh(self):
        messagebox.showwarning("操作拦截", "ODS/MDM有改动，请先点击【🔄 MDM同步+刷新】再执行该操作")

    def clean_obsolete_fields(self):
        if self._is_tree_empty():
            self._alert_need_refresh()
            return
        cfg_root = load_config(CFG_DWD_CONFIG_PATH)
        global_cols = cfg_root.get(CFG_DWD_GLOBAL_COLUMNS, [])
        rule_map = cfg_root.get(CFG_DWD_RULE_MAP, {})

        drop_list = calc_unused_dwd_fields(
            global_export_cols=global_cols,
            dwd_rule_map=rule_map,
            dwd_field_mapping=CFG_DWD_FIELD_MAPPING,
            dwd_field_column_format=CFG_DWD_COLUMN_FORMAT
        )
        if not drop_list:
            messagebox.showinfo("提示", "未检测到废弃字段，无需清理")
            return

        def on_confirm_callback(selected_fields):
            if not selected_fields:
                return
            # 弹窗停留期间可能外部修改json，重读磁盘最新配置
            cfg = load_config(CFG_DWD_CONFIG_PATH)
            rm = cfg.get(CFG_DWD_RULE_MAP, {})
            new_rule_map, changed = drop_unused_dwd_fields(
                dwd_rule_map=rm,
                drop_col_list=selected_fields,
                dwd_field_mapping=CFG_DWD_FIELD_MAPPING,
                dwd_field_column_format=CFG_DWD_COLUMN_FORMAT
            )
            if changed:
                cfg[CFG_DWD_RULE_MAP] = new_rule_map
                save_config(cfg, CFG_DWD_CONFIG_PATH)
                messagebox.showinfo("完成", f"已清理废弃key共 {len(selected_fields)} 个\n{', '.join(selected_fields)}")
                self.render()

        open_batch_delete_dialog(
            parent=self.parent,
            title="清理DWD废弃映射字段",
            tip_text="⚠仅删除站点多余映射字段配置，不会修改磁盘原始业务数据，请勾选要清理的字段",
            item_list=drop_list,
            on_confirm=on_confirm_callback
        )
    def clean_obsolete_sites(self):
        if self._is_tree_empty():
            self._alert_need_refresh()
            return
        try:
            mdm_list = load_config(CFG_MDM_CONFIG_PATH)
        except FileNotFoundError:
            messagebox.showerror("错误", "mdm_config.json 不存在")
            return
        mdm_keys = {item[CFG_MDM_SITE_KEY] for item in mdm_list if item.get(CFG_MDM_SITE_KEY)}

        dwd_cfg = load_config(CFG_DWD_CONFIG_PATH)
        rule_map = dwd_cfg.get(CFG_DWD_RULE_MAP, {})
        orphan_sites = [k for k in rule_map.keys() if k not in mdm_keys]

        if not orphan_sites:
            messagebox.showinfo("提示", "未检测到废弃DWD站点，无需清理")
            return

        # 和step1保持一致：回调内部重读磁盘，只使用用户勾选的del_keys，不捕获外层rule_map/dwd_cfg
        def on_confirm_callback(del_keys: list):
            if not del_keys:
                return
            cfg = load_config(CFG_DWD_CONFIG_PATH)
            rm = cfg.get(CFG_DWD_RULE_MAP, {})
            for key in del_keys:
                rm.pop(key, None)
            save_config(cfg, CFG_DWD_CONFIG_PATH)
            self.set_status(f"已清理DWD废弃站点：{','.join(del_keys)}", "success")
            self.render()

        open_batch_delete_dialog(
            parent=self.parent,
            title="清理DWD废弃站点配置",
            tip_text="⚠仅删除DWD配置规则，ODS原始CSV磁盘文件保留不动",
            item_list=orphan_sites,
            on_confirm=on_confirm_callback
        )

    def mdm_sync_and_refresh(self):
        self.do_mdm_sync()
        self.refresh()

    def set_status(self, msg, msg_type="info"):
        cfg = UI_STATUS_COLOR_MAP.get(msg_type, UI_STATUS_COLOR_MAP["info"])
        msg = f"{cfg['icon']} {msg}"
        self.status_var.set(msg)
        self.status_label.config(bg=cfg["bg"], fg=cfg["fg"])

    def refresh(self):
        self.set_status("就绪", "info")
        self.render()

    def get_site_key(self, item):
        """从行tags取出真实DWD字典主键"""
        tags = self.tree.item(item, "tags")
        if tags:
            return tags[0]
        return ""

    def set_status_text(self, item, status, msg=""):
        vals = list(self.tree.item(item)["values"])
        if status == "pass":
            vals[3] = "✅ 校验通过"
        else:
            vals[3] = f"❌ {msg}"
        self.tree.item(item, values=vals)

    def edit_mapping_win(self, event):
        item = self.tree.focus()
        if not item:
            return
        site_key = self.get_site_key(item)
        all_dwd_cfg = load_config(CFG_DWD_CONFIG_PATH)
        rule_map = all_dwd_cfg.get(CFG_DWD_RULE_MAP, {})
        global_cols = self.get_global_export_cols()
        site_cfg = rule_map.get(site_key, {
            CFG_MDM_SITE_NAME: site_key,
            CFG_DWD_FIELD_MAPPING: {col: "无" for col in global_cols},
            CFG_DWD_COLUMN_FORMAT: {col: "raw" for col in global_cols}
        })

        def save_callback(new_mapping, new_format):
            cfg_root = load_config(CFG_DWD_CONFIG_PATH)
            rm = cfg_root.get(CFG_DWD_RULE_MAP, {})
            old_item = rm.get(site_key, {})
            rm[site_key] = {
                CFG_MDM_SITE_NAME: old_item.get(CFG_MDM_SITE_NAME, site_key),
                CFG_DWD_FIELD_MAPPING: new_mapping,
                CFG_DWD_COLUMN_FORMAT: new_format
            }
            cfg_root[CFG_DWD_RULE_MAP] = rm
            save_config(cfg_root, CFG_DWD_CONFIG_PATH)
            self.render()

        edit_mapping_with_format(
            parent=self.parent,
            title=f"{site_key} 字段映射与格式配置",
            global_cols=global_cols,
            field_map=site_cfg[CFG_DWD_FIELD_MAPPING],
            fmt_map=site_cfg[CFG_DWD_COLUMN_FORMAT],
            fmt_options=FORMAT_OPTIONS,
            save_func=save_callback
        )

    def get_global_export_cols(self):
        cfg = load_config(CFG_DWD_CONFIG_PATH)
        return cfg.get(CFG_DWD_GLOBAL_COLUMNS, [])

    def set_global_export_cols(self, col_list):
        cfg_root = load_config(CFG_DWD_CONFIG_PATH)
        cfg_root[CFG_DWD_GLOBAL_COLUMNS] = col_list
        rule_map = cfg_root.get(CFG_DWD_RULE_MAP, {})

        for site_key in list(rule_map.keys()):
            site_cfg = rule_map[site_key]
            # 显式拷贝副本，杜绝原地修改引用对象
            field_map = dict(site_cfg.get(CFG_DWD_FIELD_MAPPING, {}))
            fmt_map = dict(site_cfg.get(CFG_DWD_COLUMN_FORMAT, {}))

            for col in col_list:
                if col not in field_map:
                    field_map[col] = "无"
                if col not in fmt_map:
                    fmt_map[col] = "raw"

            site_cfg[CFG_DWD_FIELD_MAPPING] = field_map
            site_cfg[CFG_DWD_COLUMN_FORMAT] = fmt_map

        cfg_root[CFG_DWD_RULE_MAP] = rule_map
        save_config(cfg_root, CFG_DWD_CONFIG_PATH)

    def open_global_cfg(self):
        cols = self.get_global_export_cols()
        def on_save(new_cols):
            self.set_global_export_cols(new_cols)
            self.render()
        edit_list(
            parent=self.parent,
            title="全局输出列配置",
            init_data=cols,
            save_callback=on_save,
            item_label="列名"
        )

    def do_mdm_sync(self):
        dwd_cfg = load_config(CFG_DWD_CONFIG_PATH)
        mdm_data = load_config(CFG_MDM_CONFIG_PATH)
        global_cols = self.get_global_export_cols()

        new_rule_map, cnt_add, cnt_update, _changed = batch_merge_mdm_to_dwd(
            dwd_rule_map=dwd_cfg.get(CFG_DWD_RULE_MAP, {}),
            mdm_site_list=mdm_data,
            mdm_field_site_key=CFG_MDM_SITE_KEY,
            mdm_field_site_name=CFG_MDM_SITE_NAME,
            dwd_field_mapping=CFG_DWD_FIELD_MAPPING,
            dwd_field_column_format=CFG_DWD_COLUMN_FORMAT,
            global_export_cols=global_cols
        )

        dwd_cfg[CFG_DWD_RULE_MAP] = new_rule_map
        save_config(dwd_cfg, CFG_DWD_CONFIG_PATH)
        self.set_status(f"MDM同步完成，新增:{cnt_add}，更新:{cnt_update}", "success")

    def render(self):
        self.tree.delete(*self.tree.get_children())
        dwd_cfg = load_config(CFG_DWD_CONFIG_PATH)
        rule_map = dwd_cfg.get(CFG_DWD_RULE_MAP, {})

        try:
            mdm_list = load_config(CFG_MDM_CONFIG_PATH)
        except FileNotFoundError:
            mdm_list = []
        mdm_site_keys = {item[CFG_MDM_SITE_KEY] for item in mdm_list if item.get(CFG_MDM_SITE_KEY)}

        for dict_site_key, cfg in rule_map.items():
            # MDM不存在的站点，UI直接不渲染
            if dict_site_key not in mdm_site_keys:
                continue

            site_name = cfg.get(CFG_MDM_SITE_NAME, "")
            csv_list = glob.glob(os.path.join(self.ods_dir, f"{dict_site_key}_*.csv"))
            file_count = len(csv_list)
            # tags存储真实dict_site_key
            iid = self.tree.insert(
                "", tk.END,
                values=(dict_site_key, site_name, file_count, "待校验"),
                tags=(dict_site_key,)
            )

    def verify_one_site(self, item):
        site_key = self.get_site_key(item)
        status, tip, _, _ = check_single_site(site_key, self.ods_dir, CFG_DWD_CONFIG_PATH)
        self.set_status_text(item, status, tip)
        self.tree.update_idletasks()   # 刷新单行UI
        if status == "pass":
            self.set_status(f"{site_key} 校验通过", "success")
        else:
            self.set_status(f"{site_key}: {tip}", "error")

    def verify_all(self):
        for item in self.tree.get_children():
            self.verify_one_site(item)

        error_count = 0
        for item in self.tree.get_children():
            stat_text = self.tree.item(item)["values"][3]   # 修复：校验状态在第4列下标3
            if stat_text.startswith("❌"):
                error_count += 1

        if error_count > 0:
            messagebox.showerror("校验完成", f"存在 {error_count} 个站点校验失败，请双击修正")
            self.set_status(f"校验结束：{error_count}个站点异常", "error")
        else:
            self.set_status("✅ 全部站点校验通过", "success")

    def batch_transform(self):
        if self._is_tree_empty():
            self._alert_need_refresh()
            return
        self.verify_all()
        has_err = any(self.tree.item(i)["values"][3].startswith("❌") for i in self.tree.get_children())
        if has_err:
            self.set_status("转换终止：存在校验失败站点", "error")
            messagebox.showerror("无法执行转换", "请修正所有异常站点后重试")
            return

        self.set_status("正在执行ETL清洗转换...", "running")
        cfg_all = load_config(CFG_DWD_CONFIG_PATH)
        success_num = 0
        fail_list = []

        for item in self.tree.get_children():
            sk = self.get_site_key(item)
            try:
                export_site_data(sk, self.ods_dir, self.dwd_dir, cfg_all)
                success_num += 1
            except Exception as e:
                fail_list.append(f"{sk}: {str(e)}")
                print(f"转换异常 {sk}：{e}")

        if not fail_list:
            self.set_status(f"转换完成，成功{success_num}个站点", "success")
            messagebox.showinfo("执行完毕", f"已生成标准明细文件\n存放目录：{self.dwd_dir}")
        else:
            err_txt = "\n".join(fail_list)
            self.set_status(f"成功{success_num}个，失败{len(fail_list)}个", "warning")
            messagebox.showwarning("部分失败", f"成功：{success_num}\n失败明细：\n{err_txt}")