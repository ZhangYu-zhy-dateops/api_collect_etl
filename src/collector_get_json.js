// src/collector.js
// 隐藏自动化特征
Object.defineProperty(navigator, 'webdriver', {get: () => undefined});

window.clickedPage = null;
window.lastActionTime = Date.now();
// 翻页冷却锁：防止短时间连续点击多次触发接口
let pageClickLock = false;
const LOCK_DURATION = 800;

// 点击监听
document.addEventListener('click', function(e) {
    window.lastActionTime = Date.now();
    // 冷却中直接拦截
    if (pageClickLock) return;
    const m = e.target.innerText?.trim()?.match(/\d+/);
    if (m && parseInt(m[0]) > 0) {
        window.clickedPage = parseInt(m[0]);
        // 上锁
        pageClickLock = true;
        setTimeout(() => {
            pageClickLock = false;
        }, LOCK_DURATION);
    }
}, true);

// 滚动监听
document.addEventListener('scroll', function() {
    window.lastActionTime = Date.now();
}, true);

// 获取页码
window.getPageNum = function() {
    return window.clickedPage;
};

window.getLastActionTime = function() {
    return window.lastActionTime;
};

// Toast 提示
window._pw_toast = function(msg, type = 'success') {
    const old = document.getElementById('_pw_toast_box');
    if (old) old.remove();
    const box = document.createElement('div');
    box.id = '_pw_toast_box';
    box.style.cssText = 'position:fixed;top:12px;left:50%;transform:translateX(-50%);z-index:999999;';
    const d = document.createElement('div');
    d.style.cssText = 'padding:10px 18px;border-radius:4px;color:#fff;background:' + (type === 'success' ? '#28a745' : '#17a2b8') + ';font-size:13px;';
    d.innerText = msg;
    box.appendChild(d);
    document.body.appendChild(box);
    setTimeout(() => { if (box.parentNode) box.remove(); }, 2000);
};

// 通用弹窗
window._pw_modal = function(msg, btnText = '确定') {
    return new Promise((resolve) => {
        const overlay = document.createElement('div');
        overlay.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.3);z-index:999999;display:flex;align-items:center;justify-content:center;';
        const box = document.createElement('div');
        box.style.cssText = 'background:#fff;padding:25px 30px;border-radius:6px;max-width:450px;min-width:280px;';
        const msgDiv = document.createElement('div');
        msgDiv.style.cssText = 'margin-bottom:18px;font-size:14px;line-height:1.6;text-align:left;white-space:pre-wrap;color:#333;';
        msgDiv.innerText = msg;
        box.appendChild(msgDiv);
        const btn = document.createElement('button');
        btn.innerText = btnText;
        btn.style.cssText = 'padding:6px 28px;font-size:13px;background:#1a73e8;color:#fff;border:none;border-radius:4px;cursor:pointer;display:block;margin:0 auto;';
        btn.onmouseover = function() { this.style.background = '#1557b0'; };
        btn.onmouseout = function() { this.style.background = '#1a73e8'; };
        btn.onclick = function() {
            overlay.remove();
            resolve();
        };
        box.appendChild(btn);
        overlay.appendChild(box);
        document.body.appendChild(overlay);
    });
};

// 接口选择弹窗
window._pw_select_api = function(apis) {
    return new Promise((resolve) => {
        const overlay = document.createElement('div');
        overlay.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;background:rgba(0,0,0,0.3);z-index:999999;display:flex;align-items:center;justify-content:center;';
        
        const box = document.createElement('div');
        box.style.cssText = 'background:#fff;padding:16px 20px;border-radius:6px;width:720px;height:480px;display:flex;flex-direction:column;border:1px solid #ddd;';
        
        // 标题栏
        const titleBar = document.createElement('div');
        titleBar.style.cssText = 'display:flex;justify-content:space-between;align-items:center;margin-bottom:6px;cursor:grab;user-select:none;padding-bottom:6px;border-bottom:1px solid #eee;';
        
        const title = document.createElement('div');
        title.style.cssText = 'font-size:15px;font-weight:bold;color:#333;';
        title.innerText = '📋 选择接口';
        titleBar.appendChild(title);
        box.appendChild(titleBar);
        
        const sub = document.createElement('div');
        sub.style.cssText = 'font-size:11px;color:#999;margin-bottom:8px;';
        sub.innerText = '点击左侧预览数据，选中后点确认';
        box.appendChild(sub);
        
        const content = document.createElement('div');
        content.style.cssText = 'display:flex;gap:12px;flex:1;min-height:0;';
        
        const listDiv = document.createElement('div');
        listDiv.style.cssText = 'width:200px;overflow-y:auto;border-right:1px solid #eee;padding-right:10px;flex-shrink:0;';
        
        const previewDiv = document.createElement('div');
        previewDiv.style.cssText = 'flex:1;overflow-y:auto;padding-left:10px;background:#f5f5f5;border-radius:4px;padding:10px;font-size:11px;white-space:pre-wrap;color:#333;font-family:monospace;';
        previewDiv.innerText = '👈 点击预览';
        
        let selectedUrl = null;
        
        apis.forEach((api, index) => {
            const btn = document.createElement('button');
            const label = api.url.split('/').pop() || api.url;
            btn.innerText = `${index+1}. ${label} (${api.count}条)`;
            btn.style.cssText = 'display:block;width:100%;text-align:left;padding:5px 10px;margin-bottom:3px;border:1px solid #ddd;border-radius:3px;background:#fff;cursor:pointer;font-size:12px;';
            
            btn.onmouseover = function() {
                this.style.background = '#f0f5ff';
                this.style.borderColor = '#1a73e8';
            };
            btn.onmouseout = function() {
                if (selectedUrl !== api.url) {
                    this.style.background = '#fff';
                    this.style.borderColor = '#ddd';
                }
            };
            
            btn.onclick = function() {
                listDiv.querySelectorAll('button').forEach(b => {
                    b.style.background = '#fff';
                    b.style.borderColor = '#ddd';
                });
                this.style.background = '#f0f5ff';
                this.style.borderColor = '#1a73e8';
                selectedUrl = api.url;
                
                let txt = `${api.url.split('/').pop()}\n${api.count}条\n`;
                if (api.json_body) {
                    try {
                        // 取第一条数据预览
                        const data_list = api.json_body?.data?.list || api.json_body?.list || api.json_body;
                        const sample = Array.isArray(data_list) ? data_list[0] : data_list;
                        txt += JSON.stringify(sample, null, 2);
                    } catch(e) {
                        txt += '预览失败';
                    }
                } else {
                    txt += '无数据';
                }
                previewDiv.innerText = txt;
            };
            listDiv.appendChild(btn);
        });
        
        content.appendChild(listDiv);
        content.appendChild(previewDiv);
        box.appendChild(content);
        
        const btnArea = document.createElement('div');
        btnArea.style.cssText = 'margin-top:10px;display:flex;justify-content:center;padding-top:8px;border-top:1px solid #eee;';
        
        const confirmBtn = document.createElement('button');
        confirmBtn.innerText = '✅ 确认';
        confirmBtn.style.cssText = 'padding:5px 28px;font-size:13px;background:#1a73e8;color:#fff;border:none;border-radius:4px;cursor:pointer;';
        confirmBtn.onmouseover = function() { this.style.background = '#1557b0'; };
        confirmBtn.onmouseout = function() { this.style.background = '#1a73e8'; };
        confirmBtn.onclick = function() {
            if (selectedUrl) {
                overlay.remove();
                resolve(selectedUrl);
            } else {
                alert('请先选择');
            }
        };
        btnArea.appendChild(confirmBtn);
        box.appendChild(btnArea);
        
        // 拖拽功能
        let isDragging = false, offsetX, offsetY;
        
        const startDrag = function(e) {
            isDragging = true;
            const rect = box.getBoundingClientRect();
            offsetX = e.clientX - rect.left;
            offsetY = e.clientY - rect.top;
            box.style.cursor = 'grabbing';
            titleBar.style.cursor = 'grabbing';
        };
        
        const doDrag = function(e) {
            if (!isDragging) return;
            e.preventDefault();
            let x = e.clientX - offsetX;
            let y = e.clientY - offsetY;
            const maxX = window.innerWidth - box.offsetWidth;
            const maxY = window.innerHeight - box.offsetHeight;
            x = Math.max(0, Math.min(x, maxX));
            y = Math.max(0, Math.min(y, maxY));
            box.style.position = 'fixed';
            box.style.left = x + 'px';
            box.style.top = y + 'px';
            box.style.bottom = 'auto';
            box.style.right = 'auto';
            box.style.margin = '0';
        };
        
        const stopDrag = function() {
            if (isDragging) {
                isDragging = false;
                box.style.cursor = 'default';
                titleBar.style.cursor = 'grab';
            }
        };
        
        titleBar.addEventListener('mousedown', startDrag);
        document.addEventListener('mousemove', doDrag);
        document.addEventListener('mouseup', stopDrag);
        titleBar.addEventListener('selectstart', function(e) { e.preventDefault(); });
        
        overlay.appendChild(box);
        document.body.appendChild(overlay);
    });
};