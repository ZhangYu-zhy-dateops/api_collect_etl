# src/ui_dialogs.py
import tkinter as tk
from tkinter import ttk, messagebox

# ===================== 通用基础弹窗父类 =====================
class BaseDialog(tk.Toplevel):
    """弹窗基础父类：统一模态、居中、关闭行为，所有弹窗继承"""
    def __init__(self, parent, window_title, width=400, height=350):
        super().__init__(parent)
        self.title(window_title)
        self.geometry(f"{width}x{height}")
        self.transient(parent)
        self.grab_set()
        self.result_ok = False
        self.parent = parent

    def center_window(self):
        """窗口居中"""
        self.update()
        x = self.parent.winfo_rootx() + (self.parent.winfo_width() - self.winfo_width()) // 2
        y = self.parent.winfo_rooty() + (self.parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{x}+{y}")

    def on_cancel(self):
        self.result_ok = False
        self.destroy()

# ===================== 通用单列列表编辑弹窗（全局输出列专用） =====================
class EditListDialog(BaseDialog):
    def __init__(self, parent, title, init_data, on_save, item_label="条目"):
        super().__init__(parent, title, width=420, height=360)
        self.init_data = init_data.copy()
        self.on_save = on_save
        self.item_label = item_label
        self.center_window()

        ttk.Label(self, text=f"编辑 {self.item_label} 列表", font=("", 10, "bold")).pack(pady=6)

        list_frame = ttk.LabelFrame(self, text=f"{self.item_label}列表")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        self.list_box = tk.Listbox(list_frame)
        self.list_box.pack(fill=tk.BOTH, expand=True, padx=4, pady=4)
        for item in self.init_data:
            self.list_box.insert(tk.END, item)

        input_frame = ttk.Frame(self)
        input_frame.pack(padx=10, pady=4, fill=tk.X)
        self.new_item_var = tk.StringVar()
        ttk.Entry(input_frame, textvariable=self.new_item_var).pack(side="left", fill=tk.X, expand=True)
        ttk.Button(input_frame, text="新增", command=self.add_item).pack(side="left", padx=4)
        ttk.Button(input_frame, text="删除选中", command=self.delete_selected).pack(side="left", padx=4)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=12)
        ttk.Button(btn_frame, text="保存", command=self.on_ok).pack(side="left", padx=8)
        ttk.Button(btn_frame, text="取消", command=self.on_cancel).pack(side="left", padx=8)

    def add_item(self):
        text = self.new_item_var.get().strip()
        if not text:
            return
        exist_items = list(self.list_box.get(0, tk.END))
        if text in exist_items:
            messagebox.showwarning("重复提示", "该条目已存在，无需重复添加")
            return
        self.list_box.insert(tk.END, text)
        self.new_item_var.set("")

    def delete_selected(self):
        select_idx = self.list_box.curselection()
        if select_idx:
            self.list_box.delete(select_idx)

    def get_final_list(self) -> list:
        return [item.strip() for item in self.list_box.get(0, tk.END)]

    def on_ok(self):
        final_list = self.get_final_list()
        if not final_list:
            messagebox.showerror("填写错误", "列表不能为空，请至少保留一项")
            return
        self.on_save(final_list)
        self.result_ok = True
        self.destroy()

# ===================== 【新增】三列弹窗：目标字段+源字段+格式化下拉 =====================
class EditMappingWithFormatDialog(BaseDialog):
    """
    三列配置弹窗
    列1：目标输出字段（固定不可改）
    列2：原始源字段（双击输入修改）
    列3：格式转换规则（下拉选择）
    """
    def __init__(
            self, parent, title,
            global_cols, field_map, fmt_map,
            fmt_options, save_func
    ):
        super().__init__(parent, title, width=760, height=460)
        self.global_cols = global_cols
        self.field_map = field_map.copy()
        self.fmt_map = fmt_map.copy()
        self.fmt_options = fmt_options
        self.fmt_name_to_val = {n:v for n,v in fmt_options}
        self.save_func = save_func
        self.center_window()

        tip_frame = ttk.LabelFrame(self, text="操作：双击源字段单元格修改内容；格式列下拉选择转换规则")
        tip_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=6)

        # 三列表格
        self.tree = ttk.Treeview(
            tip_frame,
            columns=("target", "source", "format"),
            show="headings"
        )
        self.tree.heading("target", text="目标输出字段(固定)")
        self.tree.heading("source", text="原始数据源字段")
        self.tree.heading("format", text="清洗格式规则")

        self.tree.column("target", width=240, anchor="w")
        self.tree.column("source", width=280, anchor="w")
        self.tree.column("format", width=180, anchor="w")
        self.tree.pack(fill=tk.BOTH, expand=True)

        # 悬浮编辑控件
        self.edit_entry = None
        self.edit_row = None
        self.edit_col = None

        # 格式下拉列表名称
        self.fmt_display_names = [name for name, _ in fmt_options]

        self.fill_data()

        # 绑定双击事件
        self.tree.bind("<Double-1>", self.on_double_click)

        # 底部按钮
        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=12)
        ttk.Button(btn_frame, text="保存配置", command=self.on_save).pack(side="left", padx=8)
        ttk.Button(btn_frame, text="取消", command=self.on_cancel).pack(side="left", padx=8)

    def fill_data(self):
        self.tree.delete(*self.tree.get_children())
        for col in self.global_cols:
            src = self.field_map.get(col, "")
            fmt_val = self.fmt_map.get(col, "raw")
            # 取值反向匹配展示名称
            fmt_show = "原始原样"
            for name, val in self.fmt_options:
                if val == fmt_val:
                    fmt_show = name
                    break
            self.tree.insert("", tk.END, values=(col, src, fmt_show))

    def on_double_click(self, event):
        row_id = self.tree.focus()
        if not row_id:
            return
        col_id = self.tree.identify_column(event.x)

        # 第一列禁止编辑
        if col_id == "#1":
            return

        x, y, w, h = self.tree.bbox(row_id, col_id)
        old_vals = list(self.tree.item(row_id)["values"])

        # 第二列：源字段，输入框编辑
        if col_id == "#2":
            if self.edit_entry:
                self.edit_entry.destroy()
            self.edit_entry = tk.Entry(self.tree)
            self.edit_entry.insert(0, old_vals[1])
            self.edit_entry.select_range(0, tk.END)
            self.edit_entry.place(x=x, y=y, width=w, height=h)
            self.edit_entry.focus()
            self.edit_row = row_id
            self.edit_col = 2

            def confirm(_=None):
                new_text = self.edit_entry.get().strip()
                old_vals[1] = new_text
                self.tree.item(row_id, values=old_vals)
                self.edit_entry.destroy()
                self.edit_entry = None

            def esc_cancel(_=None):
                if self.edit_entry:
                    self.edit_entry.destroy()
                    self.edit_entry = None

            self.edit_entry.bind("<Return>", confirm)
            self.edit_entry.bind("<FocusOut>", confirm)
            self.edit_entry.bind("<Escape>", esc_cancel)

        # 第三列：格式，下拉框选择
        elif col_id == "#3":
            if self.edit_entry:
                self.edit_entry.destroy()
            self.edit_entry = ttk.Combobox(self.tree, values=self.fmt_display_names, state="readonly")
            self.edit_entry.set(old_vals[2])
            self.edit_entry.place(x=x, y=y, width=w, height=h)
            self.edit_entry.focus()
            self.edit_row = row_id
            self.edit_col = 3

            def select_done(_=None):
                selected_name = self.edit_entry.get()
                old_vals[2] = selected_name
                self.tree.item(row_id, values=old_vals)
                self.edit_entry.destroy()
                self.edit_entry = None

            self.edit_entry.bind("<<ComboboxSelected>>", select_done)
            self.edit_entry.bind("<Escape>", lambda e: self.edit_entry.destroy())

    def collect_result(self):
        new_field_map = {}
        new_fmt_map = {}
        for row in self.tree.get_children():
            target, source, fmt_name = self.tree.item(row)["values"]
            new_field_map[target] = source
            new_fmt_map[target] = self.fmt_name_to_val[fmt_name]
        return new_field_map, new_fmt_map

    def on_save(self):
        # 销毁残留编辑框
        if self.edit_entry:
            self.edit_entry.destroy()
        mapping, fmt_rule = self.collect_result()
        self.save_func(mapping, fmt_rule)
        self.result_ok = True
        self.destroy()

# ===================== 对外调用函数 =====================
def edit_list(parent, title: str, init_data: list, save_callback, item_label: str = "条目") -> bool:
    dialog = EditListDialog(parent, title, init_data, save_callback, item_label)
    parent.wait_window(dialog)
    return dialog.result_ok

# 新增：三列映射+格式弹窗调用入口
def edit_mapping_with_format(
        parent, title,
        global_cols, field_map, fmt_map,
        fmt_options, save_func
) -> bool:
    dialog = EditMappingWithFormatDialog(
        parent=parent,
        title=title,
        global_cols=global_cols,
        field_map=field_map,
        fmt_map=fmt_map,
        fmt_options=fmt_options,
        save_func=save_func
    )
    parent.wait_window(dialog)
    return dialog.result_ok


# ===================== 通用批量删除弹窗（供孤儿site、废弃字段共用） =====================
class BatchDeleteDialog(BaseDialog):
    def __init__(self, parent, title: str, tip_text: str, item_list: list, on_confirm):
        super().__init__(parent, title, width=460, height=340)
        self._tip_text = tip_text
        self._item_list = item_list
        self._on_confirm = on_confirm
        self.center_window()

        ttk.Label(self, text=self._tip_text, foreground="#c00000").pack(pady=3)
        ttk.Label(self, text="Ctrl多选｜Shift区间选").pack(pady=0)

        frame_tree = ttk.Frame(self)
        frame_tree.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        self._tree = ttk.Treeview(frame_tree, columns=("name",), show="headings", selectmode="extended")
        self._tree.heading("name", text="待清理项")
        self._tree.column("name", width=400)

        vsb = ttk.Scrollbar(frame_tree, orient="vertical", command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)

        self._tree.pack(side="left", fill=tk.BOTH, expand=True)
        vsb.pack(side="right", fill="y")

        self._row_map = {}
        self._fill_data()

        btn_frame = ttk.Frame(self)
        btn_frame.pack(pady=8)
        ttk.Button(btn_frame, text="删除选中", command=self._handle_ok).pack(side="left", padx=6)
        ttk.Button(btn_frame, text="取消", command=self.on_cancel).pack(side="left", padx=6)

    def _fill_data(self):
        self._tree.delete(*self._tree.get_children())
        self._row_map.clear()
        for name in self._item_list:
            rid = self._tree.insert("", tk.END, values=(name,))
            self._row_map[rid] = name

    def _handle_ok(self):
        selected = self._tree.selection()
        if not selected:
            messagebox.showinfo("提示", "请选中待清理项")
            return
        del_items = [self._row_map[rid] for rid in selected]
        preview = "\n".join(del_items)
        if not messagebox.askyesno("确认删除", f"即将删除：\n{preview}"):
            return
        self._on_confirm(del_items)
        self.result_ok = True
        self.destroy()


def open_batch_delete_dialog(parent, title: str, tip_text: str, item_list: list, on_confirm) -> bool:
    dlg = BatchDeleteDialog(parent, title, tip_text, item_list, on_confirm)
    parent.wait_window(dlg)
    return dlg.result_ok