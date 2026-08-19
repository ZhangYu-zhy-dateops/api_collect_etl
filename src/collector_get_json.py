# src/collector_get_json.py
import os
import json
import asyncio
import traceback
from playwright.async_api import async_playwright
import pandas as pd

from src.constants import (
    CFG_ODS_SITE_COLLECT,
    CFG_MDM_WEB_URL,
    CFG_ODS_API_URL,
    CFG_ODS_COOKIES_DIR,
    SAVE_COOKIES,
    IDLE_TIMEOUT,
    JS_FILE,
    COLLECT_RESP_WAIT_MAX_SEC,
    COLLECT_RESP_WAIT_STEP,
    COLLECT_PAGE_RETRY_TIMES,
    COLLECT_LOOP_SLEEP,
    COLLECT_FMT_JSON,
    COLLECT_FMT_CSV,
    COLLECT_FMT_COOKIE,
)
from src.config_io import get_resource_path, load_config, save_config


def get_browser_cfg():
    return {
        "headless": False,
        "browser": "edge",
        "timeout": 60000,
        "args": ["--disable-blink-features=AutomationControlled"],
        "locale": "zh-CN",
        "timezone": "Asia/Shanghai",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"
    }


def find_first_list(data):
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for v in data.values():
            r = find_first_list(v)
            if r is not None:
                return r
    return None


def get_js_content():
    js_path = get_resource_path(JS_FILE)
    with open(js_path, 'r', encoding='utf-8') as f:
        return f.read()


async def show_toast(page, msg, typ="success"):
    try:
        if not page.is_closed():
            await page.evaluate(f'window._pw_toast({json.dumps(msg)}, {json.dumps(typ)})')
    except Exception:
        pass


async def show_modal(page, msg, btn_text="确定"):
    try:
        if not page.is_closed():
            await page.evaluate(f'window._pw_modal({json.dumps(msg)}, {json.dumps(btn_text)})')
    except Exception:
        pass


async def is_alive(ctx, page):
    try:
        return ctx and page and len(ctx.pages) > 0 and await page.evaluate("1") is not None
    except Exception:
        return False


async def _save_site_api(config_path: str, site_key: str, new_api: str):
    try:
        config = load_config(config_path)
        entry = config[CFG_ODS_SITE_COLLECT].setdefault(site_key, {})
        entry[CFG_ODS_API_URL] = new_api
        save_config(config, config_path)
    except Exception:
        pass


async def _fetch_and_save_first(selected_api, found_api_map, page, site_key, save_dir, saved_keys):
    api_item = found_api_map.get(selected_api)
    if not api_item:
        return
    json_body = api_item["json_body"]
    data_list = find_first_list(json_body)
    if data_list:
        await save_data(selected_api, json_body, data_list, page, site_key, save_dir, 1, saved_keys)
        print(f"✅ [{site_key}] 第一页数据已自动采集")


async def save_data(resp_url, json_body, data_list, page, site_key, save_dir, page_num, saved_keys):
    save_page = page_num if (page_num and page_num > 0) else 1
    key = f"{resp_url}_{save_page}"
    if key in saved_keys:
        print(f"⏭️ 跳过重复: 第{save_page}页")
        return False

    try:
        print(f"✅ [{site_key}] 保存接口数据: {resp_url}")
        json_name = COLLECT_FMT_JSON.format(site_key=site_key, page=save_page)
        json_path = os.path.join(save_dir, json_name)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(json_body, f, ensure_ascii=False, indent=2, sort_keys=False)

        count = len(data_list)
        print(f"📊 第{save_page}页，捕获 {count} 条")
        await show_toast(page, f"✅ 第{save_page}页 捕获 {count} 条", "success")

        df = pd.json_normalize(data_list)
        df = df[sorted(df.columns)]
        csv_name = COLLECT_FMT_CSV.format(site_key=site_key, page=save_page)
        df.to_csv(os.path.join(save_dir, csv_name), index=False, encoding="utf-8-sig")
        saved_keys.add(key)
        return True
    except Exception as e:
        print(f"⚠️ 保存数据失败: {e}")
        return False


# ---------------- 传配置路径，函数内部自己读配置 ----------------
async def run_collector(config_path: str, site_key: str, save_dir: str):
    # 内部读取配置
    ods_config = load_config(config_path)
    site_cfg = ods_config[CFG_ODS_SITE_COLLECT][site_key]

    cfg = get_browser_cfg()
    web_url = site_cfg[CFG_MDM_WEB_URL]
    api_url = site_cfg.get(CFG_ODS_API_URL, "")

    os.makedirs(save_dir, exist_ok=True)
    cookie_base_dir = ods_config[CFG_ODS_COOKIES_DIR]
    os.makedirs(cookie_base_dir, exist_ok=True)
    cookie_name = COLLECT_FMT_COOKIE.format(site_key=site_key)
    cookie_path = os.path.join(cookie_base_dir, cookie_name)

    browser = ctx = page = pw = None
    selected_api = api_url or None
    found_api_map = dict()
    api_found = False
    saved_keys = set()
    resp_lock = asyncio.Lock()
    is_listening = True   # 开关：控制是否处理response事件

    try:
        pw = await async_playwright().start()
        launch_args = {"headless": cfg["headless"], "args": cfg["args"]}
        if cfg["browser"].lower() == "edge":
            launch_args["channel"] = "msedge"

        browser = await pw.chromium.launch(**launch_args)
        ctx = await browser.new_context(
            locale=cfg["locale"],
            timezone_id=cfg["timezone"],
            user_agent=cfg["user_agent"]
        )

        if SAVE_COOKIES and os.path.exists(cookie_path):
            try:
                with open(cookie_path, 'r', encoding='utf-8') as f:
                    await ctx.add_cookies(json.load(f))
                print(f"✅ [{site_key}] 加载Cookie成功")
            except Exception as e:
                print(f"⚠️ [{site_key}] 加载Cookie失败: {e}")

        await ctx.add_init_script(get_js_content())
        page = await ctx.new_page()

        await show_modal(page,
            f"📖 使用说明\n\n"
            f"点按钮后自动跳到站点：{site_key}\n网址：{web_url}\n\n"
            "1. 如需登录请手动登录\n2. 点翻页，自动保存网站数据到csv文件\n"
            "3. 关闭浏览器结束采集\n\n"
            "💡 接口不对时，在弹窗中重新选择",
            "我知道了，开始采集"
        )

        print(f"🌐 [{site_key}] 加载网页：{web_url}")
        for attempt in range(COLLECT_PAGE_RETRY_TIMES):
            if not await is_alive(ctx, page):
                print(f"🔄 [{site_key}] 浏览器已关闭")
                return
            try:
                await page.goto(web_url, timeout=cfg["timeout"])
                print(f"✅ [{site_key}] 加载成功")
                break
            except Exception as e:
                if "closed" in str(e).lower():
                    print(f"🔄 [{site_key}] 浏览器已关闭")
                    return
                if attempt == COLLECT_PAGE_RETRY_TIMES - 1:
                    print(f"❌ [{site_key}] 加载失败: {e}")
                    traceback.print_exc()
                    raise
                print(f"⏳ 重试 {attempt+1}/{COLLECT_PAGE_RETRY_TIMES}")
                await asyncio.sleep(2 ** attempt)

        async def _handle_response(resp):
            nonlocal selected_api, found_api_map, api_found
            if not is_listening:
                return
            async with resp_lock:
                try:
                    if resp.status != 200 or 'json' not in resp.headers.get('content-type', '').lower():
                        return
                    json_body = await resp.json()
                    data_list = find_first_list(json_body)
                    if not data_list:
                        return

                    if resp.url not in found_api_map:
                        found_api_map[resp.url] = {
                            'url': resp.url,
                            'count': len(data_list),
                            'sample': json.dumps(data_list[0], ensure_ascii=False, indent=2) if data_list else '无数据',
                            'json_body': json_body
                        }

                    if api_url and api_url == resp.url:
                        api_found = True
                        selected_api = api_url

                    if not selected_api or selected_api != resp.url:
                        return

                    page_num = await page.evaluate("window.getPageNum()")
                    await save_data(resp.url, json_body, data_list, page, site_key, save_dir, page_num, saved_keys)
                    await page.evaluate("window.clickedPage = null")
                except Exception:
                    return

        page.on("response", _handle_response)

        print(f"👆 [{site_key}] 请翻页触发接口...")
        wait_count = 0
        while not found_api_map and wait_count < COLLECT_RESP_WAIT_MAX_SEC:
            await asyncio.sleep(COLLECT_RESP_WAIT_STEP)
            wait_count += COLLECT_RESP_WAIT_STEP
            if wait_count % 10 == 0:
                print(f"⏳ 等待翻页接口... {wait_count}s / {COLLECT_RESP_WAIT_MAX_SEC}s")

        if not found_api_map:
            print(f"⚠️ [{site_key}] 超时未捕获到接口，停止处理响应")
            is_listening = False
            await show_modal(page, "⚠️ 超时未捕获到数据接口\n请确认网页执行翻页操作，重新运行采集", "确定")
            return

        if api_url and not api_found:
            print(f"⚠️ [{site_key}] 已保存的接口未出现，重新选择")
            await _save_site_api(config_path, site_key, "")
            selected_api = None

        if not selected_api:
            api_list = list(found_api_map.values())
            selected_api = await page.evaluate(f'window._pw_select_api({json.dumps(api_list)})')
            await _save_site_api(config_path, site_key, selected_api)
            print(f"✅ 接口已保存: {selected_api.split('/')[-1]}")
            await show_toast(page, f"✅ 已保存接口: {selected_api.split('/')[-1]}", "success")
            await _fetch_and_save_first(selected_api, found_api_map, page, site_key, save_dir, saved_keys)

        print(f"👆 [{site_key}] 等待操作，{IDLE_TIMEOUT}秒无操作自动停止")
        loop = asyncio.get_running_loop()
        while True:
            if not await is_alive(ctx, page):
                break
            try:
                last_action = await page.evaluate("window.getLastActionTs()")
                if (loop.time() - last_action / 1000) >= IDLE_TIMEOUT:
                    print(f"⏰ [{site_key}] 空闲超时，结束采集")
                    await show_modal(page, f"⏰ 超过{IDLE_TIMEOUT}秒无操作，采集结束", "关闭")
                    break
                await asyncio.sleep(COLLECT_LOOP_SLEEP)
            except Exception:
                await asyncio.sleep(COLLECT_LOOP_SLEEP)
                continue

    except Exception as e:
        if "closed" not in str(e).lower():
            print(f"❌ [{site_key}] 采集异常: {e}")
            traceback.print_exc()
            raise
        print(f"🔄 [{site_key}] 浏览器已关闭")
    finally:
        if SAVE_COOKIES and ctx:
            try:
                cookies = await ctx.cookies()
                valid = [c for c in cookies if c.get("value")]
                if valid:
                    with open(cookie_path, 'w', encoding='utf-8') as f:
                        json.dump(valid, f, ensure_ascii=False, indent=2)
                    print(f"✅ [{site_key}] 保存Cookie({len(valid)}个)")
            except Exception:
                pass
        try:
            if ctx:
                await ctx.close()
            if browser:
                await browser.close()
            if pw:
                await pw.stop()
        except Exception:
            pass
        print(f"✅ [{site_key}] 采集结束")
        print("="*60)