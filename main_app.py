import tkinter as tk
from tkinter import ttk
import webbrowser
import sys
import os
import importlib
from src.steps.step_list import step_list
from src.constants import COLOR_BG


# 路径适配函数：本地调试 / exe打包双环境通用
def get_resource_path(relative_path):
    if hasattr(sys, "_MEIPASS"):
        base = sys._MEIPASS
    else:
        base = os.path.abspath(".")
    return os.path.join(base, relative_path)

def discover_steps():
    """
    按src/steps/step_list.py 中 step_list，动态导入
    """
    step_items = []

    for fname in step_list:
        mod_name = fname[:-3]
        mod = importlib.import_module(f"src.steps.{mod_name}")
        if hasattr(mod, "TAB_TITLE") and hasattr(mod, "PageClass"):
            step_items.append({
                "tab_text": mod.TAB_TITLE,
                "cls": mod.PageClass
            })
    return step_items


class MainApp:
    def __init__(self, root):
        self.root = root
        self.root.title("采集、转换、加载(ETL)工具")
        self.root.geometry("800x520")

        style = ttk.Style()
        style.theme_use('clam')

        style.configure("TNotebook.Tab",
                        font=("微软雅黑", 10),
                        padding=(14,7),
                        background=COLOR_BG)

        style.map("TNotebook.Tab",
            background=[("selected", "#2478d0")],
            foreground=[("selected", "#ffffff"), ("!selected", "#222222")],
            font=[("selected", ("微软雅黑", 18, "bold"))])

        style.configure("TNotebook.TFrame", background=COLOR_BG)
        style.configure("TNotebook", background=COLOR_BG)

        # 顶部放置使用说明按钮
        help_btn = ttk.Button(
            self.root,
            text="📖 使用说明",
            command=self.open_help_html
        )
        help_btn.pack(side=tk.TOP,anchor="e",padx=5)

        notebook = ttk.Notebook(root)
        notebook.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)

        step_list = discover_steps()
        for info in step_list:
            frm = ttk.Frame(notebook, style="TNotebook.TFrame")
            notebook.add(frm, text=info["tab_text"], padding=(5,12,5,2))
            # 只传父容器
            info["cls"](frm)

        notebook.focus_set()

    def open_help_html(self):
        # 主程序同级目录下的 help.html
        html_file = get_resource_path("doc/help.html")
        webbrowser.open("file://" + html_file)


def main():
    root = tk.Tk()
    MainApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()