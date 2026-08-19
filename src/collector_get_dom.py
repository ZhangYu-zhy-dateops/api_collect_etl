import json
import os
import subprocess
import sys
import winreg
import requests
import webview
import pandas as pd
import tkinter as tk
from tkinter import ttk, messagebox
from queue import Queue


# 导入项目全局常量
from constants import (
    CFG_ODS_CONFIG_PATH,
    CFG_ODS_DOM_SELECTORS,
    CFG_ODS_SITE_COLLECT,
    CFG_MDM_WEB_URL,
    CFG_ODS_SAVE_DIR,
    COLLECT_DOM_OUTPUT_CSV
)


webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = False


msg_queue = Queue()
collect_list = []
browser_win = None
current_site_key = None


# 检测WebView2环境
def check_webview2():
    reg_paths = [
        r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}",
        r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    ]
    try:
        reg = winreg.ConnectRegistry(None, winreg.HKEY_LOCAL_MACHINE)
        for path in reg_paths:
            try:
                key = winreg.OpenKey(reg, path)
                winreg.QueryValueEx(key, "pv")
                return True
            except FileNotFoundError:
                continue
        return False
    except Exception:
        return False


# 自动安装WebView2
def install_webview2():
    print("下载WebView2运行环境...")
    resp = requests.get("https://go.microsoft.com/fwlink/p/?LinkId=2124703", stream=True, timeout=180)
    with open("WebView2Setup.exe", "wb") as f:
        for chunk in resp.iter_content(8192):
            f.write(chunk)
    subprocess.run(["WebView2Setup.exe", "/silent"], creationflags=subprocess.CREATE_NO_WINDOW)
    os.remove("WebView2Setup.exe")
    subprocess.Popen([sys.executable] + sys.argv)
    sys.exit()


# 完整JS（完全保留你的原版，一行不动）
BROWSER_JS = r"""
let pickEnable = false;
let lastUrl = location.href;


window.setPickMode = flag => {
    pickEnable = flag;
    document.documentElement.style.filter = flag ? "brightness(0.78)" : "";
    document.body.style.cursor = flag ? "crosshair" : "";
};


// 获取元素CSS路径
function getCssPath(el) {
    let path = [];
    while(el && el.nodeType === 1) {
        let tag = el.tagName.toLowerCase();
        let idx = 1;
        let sib = el.previousElementSibling;
        while(sib){
            if(sib.tagName.toLowerCase() === tag) idx++;
            sib = sib.previousElementSibling;
        }
        idx > 1 && (tag += `:nth-of-type(${idx})`);
        path.unshift(tag);
        el = el.parentNode;
    }
    return path.join(" > ");
}


// 右键拾取监听
document.addEventListener("contextmenu", e => {
    if(!pickEnable) return;
    e.preventDefault();
    const rect = e.target.getBoundingClientRect();
    let mark = document.createElement("div");
    mark.style = `position:fixed;left:${rect.left}px;top:${rect.top}px;width:${rect.width}px;height:${rect.height}px;border:3px solid #f44336;background:rgba(244,67,54,0.12);pointer-events:none;z-index:99999`;
    document.body.appendChild(mark);
    setTimeout(()=>mark.remove(), 400);
    pywebview.api.on_pick_item(getCssPath(e.target), e.target.innerText.trim().slice(0,120));
}, true);


// 拾取开启时禁用点击
document.addEventListener("click", e => pickEnable && e.preventDefault(), true);


// 页面跳转自动关闭拾取
setInterval(() => {
    if(location.href !== lastUrl){
        lastUrl = location.href;
        setPickMode(false);
    }
}, 300);


// 行列对齐抓取（和控制台原版逻辑一致）
window.fetchRowByRow = function(countCss, fieldCssList){
    const allRows = Array.from(document.querySelectorAll(countCss));
    const rowTotal = allRows.length;
    const colDataList = fieldCssList.map(sel => {
        return Array.from(document.querySelectorAll(sel)).map(item => item.innerText.trim());
    });
    const resultData = [];
    for(let i = 0; i < rowTotal; i++){
        const line = [];
        colDataList.forEach(colArr => {
            line.push(colArr[i] || "");
        });
        resultData.push(line);
    }
    return resultData;
}

// 根据选择器获取第一个元素文本，没有返回null
window.getFirstElementText = function(cssSel){
    const el = document.querySelector(cssSel);
    if(!el) return null;
    return el.innerText.trim().slice(0,120);
}
"""


# 浏览器交互回调
class BrowserAPI:
    def on_pick_item(self, css, text):
        msg_queue.put(("add", css, text))


def load_site_dom(site_key):
    global collect_list
    if not os.path.exists(CFG_ODS_CONFIG_PATH):
        collect_list = []
        return
    with open(CFG_ODS_CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    site_info = cfg.get(CFG_ODS_SITE_COLLECT, {}).get(site_key, {})
    collect_list = site_info.get(CFG_ODS_DOM_SELECTORS, [])


def save_site_dom(site_key, sel_list):
    if not os.path.exists(CFG_ODS_CONFIG_PATH):
        return
    with open(CFG_ODS_CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    cfg[CFG_ODS_SITE_COLLECT][site_key][CFG_ODS_DOM_SELECTORS] = sel_list
    with open(CFG_ODS_CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)


def get_site_weburl(site_key):
    with open(CFG_ODS_CONFIG_PATH, "r", encoding="utf-8") as f:
        cfg = json.load(f)
    return cfg[CFG_ODS_SITE_COLLECT][site_key].get(CFG_MDM_WEB_URL, "")


def tk_main_loop():
    global collect_list, browser_win, current_site_key

    root = tk.Tk()
    root.title("采集配置面板")
    root.geometry("500x620")
    root.attributes("-topmost", True)
    root.resizable(width=False, height=False)
    root.attributes("-toolwindow", True)
    root.protocol("WM_DELETE_WINDOW", lambda: None)

    btn_frm = ttk.Frame(root, padding=5)
    btn_frm.pack(fill="x")

    def safe_js(script):
        try:
            return browser_win.evaluate_js(script)
        except Exception:
            print("页面未加载完成，稍后重试")
            return None

    pick_mode_on = False
    def toggle_pick():
        nonlocal pick_mode_on
        pick_mode_on = not pick_mode_on
        safe_js(f"setPickMode({str(pick_mode_on).lower()})")
        if pick_mode_on:
            btn_toggle_pick.config(text="关闭拾取")
        else:
            btn_toggle_pick.config(text="开启拾取")

    def btn_load_and_preview():
        """读取配置 + 预览每个选择器第一个元素，不存在直接删除并保存"""
        nonlocal root
        load_site_dom(current_site_key)

        for item in collect_list:
            js_ret = safe_js(f'window.getFirstElementText({json.dumps(item["css"])})')
            if js_ret :
                item["text"] = js_ret
            else:
                item["text"] = "【元素不存在】"
        refresh()

    ttk.Button(btn_frm, text="读取配置预览数据", command=btn_load_and_preview).grid(row=0,column=0,padx=5,sticky="w")
    btn_toggle_pick=ttk.Button(btn_frm, text="开启拾取", command=toggle_pick)
    btn_toggle_pick.grid(row=0,column=1,padx=5,sticky="w")
    ttk.Button(btn_frm, text="采集汇总到csv", command=lambda:export_csv()).grid(row=0,column=2,padx=5,sticky="ew")

    ttk.Separator(root).pack(fill="x", padx=5, pady=5)

    wrap = ttk.Frame(root)
    wrap.pack(fill="both", expand=True, padx=5)
    canvas = tk.Canvas(wrap, highlightthickness=0)
    scroll = ttk.Scrollbar(wrap, orient="vertical", command=canvas.yview)
    list_frm = ttk.Frame(canvas)

    list_frm.bind("<Configure>", lambda e:canvas.config(scrollregion=canvas.bbox("all")))
    canvas.create_window((0,0), window=list_frm, anchor="nw")
    canvas.configure(yscrollcommand=scroll.set)
    canvas.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")

    def refresh():
        for w in list_frm.winfo_children():
            w.destroy()
        for idx,item in enumerate(collect_list):
            row_frm = ttk.Frame(list_frm, padding=8)
            row_frm.pack(fill="x")
            ttk.Button(row_frm, text="×", width=2, command=lambda i=idx: (collect_list.pop(i), refresh())).grid(row=0,column=1,sticky="w")

            tk.Label(row_frm,text="输入列名：").grid(row=0,column=2,sticky="e")
            var = tk.StringVar(value=item["col_name"])
            var.trace_add("write", lambda *a, v=var, i=idx: collect_list.__getitem__(i).__setitem__("col_name", v.get()))
            ttk.Entry(row_frm, textvariable=var).grid(row=0,column=3,sticky="w")

            tk.Label(row_frm,text="预览文字：",fg="#626262").grid(row=1,column=2,sticky="e")
            t1 = tk.Text(row_frm, height=1,width=50,fg="#626262", wrap="word")
            t1.insert("end", item["text"])
            t1.config(state="disabled")
            t1.grid(row=1,column=3,sticky="w")
        canvas.yview_moveto(1.0)

    def export_csv():
        global current_site_key
        if not current_site_key:
            messagebox.showwarning("提示", "未指定站点")
            return
        # 修改：先保存配置，再导出
        save_site_dom(current_site_key, collect_list)

        if len(collect_list) < 2:
            messagebox.showerror("列字段配置不足","需要先拾取至少一个字段")
            return

        base_css = collect_list[0]["css"]
        field_css = [item["css"] for item in collect_list]
        headers = [item["col_name"] if item["col_name"] else f"列名{i+1}" for i,item in enumerate(collect_list)]

        js_code = f'window.fetchRowByRow(`{base_css}`, {json.dumps(field_css)})'
        page_data = safe_js(js_code)

        if not page_data or len(page_data) == 0:
            messagebox.showwarning("等待加载完成","当前页面未抓取到数据，等待加载完成重试")
            return

        new_df = pd.DataFrame(page_data, columns=headers)
        with open(CFG_ODS_CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = json.load(f)
        ods_save_dir = cfg.get(CFG_ODS_SAVE_DIR, {})
        out_file =os.path.join(ods_save_dir, COLLECT_DOM_OUTPUT_CSV.format(site_key=current_site_key))

        if os.path.exists(out_file):
            try:
                old_df = pd.read_csv(out_file, encoding="utf-8-sig")
                final_df = pd.concat([old_df, new_df], ignore_index=True)
            except Exception:
                final_df = new_df
        else:
            final_df = new_df

        # 全字段匹配去重，保留第一次出现
        final_df = final_df.drop_duplicates(keep="first")
        print(os.path.abspath(out_file))
        final_df.to_csv(out_file, index=False, encoding="utf-8-sig")
        messagebox.showinfo("完成",f"采集完成。\n本次抓取：{len(page_data)} 条 | 累计总数：{len(final_df)}"
                            f"\n数据已保存至 {out_file}")

    def loop_queue():
        while not msg_queue.empty():
            typ, css, txt = msg_queue.get()
            if typ == "add":
                collect_list.append({"col_name":"", "text":txt, "css":css})
                refresh()
        root.after(50, loop_queue)

    refresh()
    root.after(200, loop_queue)
    root.mainloop()


def main(arg_site_key: str):
    global current_site_key, browser_win
    global collect_list
    collect_list = []  # 打开网页初始化空，不再自动读配置

    if not check_webview2():
        install_webview2()

    browser_win = webview.create_window(
        "DOM采集浏览器",
        "",
        width=1100,
        height=720,
        js_api=BrowserAPI(),
        background_color="#ffffff"
    )

    # ==========页面每一次loaded，注入JS==========
    def loaded_callback(window):
        window.evaluate_js(BROWSER_JS)

    browser_win.events.loaded += loaded_callback

    def on_browser_ready():
        global current_site_key
        current_site_key = arg_site_key
        url = get_site_weburl(current_site_key)
        browser_win.load_url(url)
        # 启动tk子线程
        import threading
        tk_thread = threading.Thread(target=tk_main_loop, daemon=True)
        tk_thread.start()

    # 空字符串：使用系统默认存储位置，无需手动创建文件夹
    webview.start(debug=False, gui="edgechromium", func=on_browser_ready, storage_path="")


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--site-key", required=True)
    args = parser.parse_args()
    main(args.site_key)