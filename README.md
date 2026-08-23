# API采集分层ETL工具

## 项目初衷

本项目最初目标为练习数据工程思想（ODS→DWD→ADS 分层、数据治理、主数据管理），实现招聘网站投递记录自动采集与统计分析。项目推进过程中持续与前端反爬机制对抗，最终因投入产出比过低暂停采集层维护，但完整保留了 GUI 配置系统与 ETL 管道设计，可作为数仓分层、配置驱动架构的练手案例。

> ⚠️ **当前状态**：采集层因目标站点反爬策略更新暂不可用（Playwright 启动即被拦截，DOM 拾取模式因前端改版选择器失效）。ETL 管道（DWD/ADS）不受影响，可用历史数据或手动导入的 CSV 验证。

## 目录结构

text
api_collect_etl/
├─ configs/                     # 配置文件
│   ├─ mdm_config.json          # 主数据（站点唯一可信源）
│   ├─ ods_config.json          # 原始采集层配置
│   ├─ dwd_config.json          # 清洗规则配置
│   └─ ads_config.json          # 汇总导出配置
├─ src/
│   ├─ steps/                   # GUI 分步页面（插件化，新增步骤自动注册）
│   │    ├─ step_list.py        # 步骤注册表
│   │    ├─ step1_ods_crawl.py  # 站点管理 + 采集控制（MDM/ODS 同步）
│   │    ├─ step2_dwd_etl.py    # 数据清洗规整
│   │    └─ step3_ads_export.py # 多站点合并导出 Excel
│   ├─ collector_get_json.py     # Playwright 接口监听采集
│   ├─ collector_get_json.js     # 浏览器注入 JS（接口选择弹窗、反爬规避）
│   ├─ collector_get_dom.py     # WebView2 DOM 拾取采集
│   ├─ collector_get_dom.js     # DOM 拾取注入脚本
│   ├─ etl_core.py              # ETL 核心引擎（校验/转换/汇总）
│   ├─ config_io.py             # 配置读写工具
│   ├─ ui_dialogs.py            # 弹窗组件
│   └─ _cookies/                # Cookie 缓存（Git 忽略）
├─ ods_data/                    # 原始数据（运行生成，Git 忽略）
├─ dwd_data/                    # 清洗后明细（运行生成，Git 忽略）
├─ ads_output/                  # 最终 Excel 报表（运行生成，Git 忽略）
├─ doc/
│   └─ help.html                # 本地网页版使用帮助文档
├─ main_app.py                  # 程序入口启动文件
├─ requirements.txt             # Python依赖列表
└─ README.md                    # 项目说明文档


## 环境部署

bash
Python 3.9+

pip install -r requirements.txt
python main_app.py


## 使用流程

1. **ODS 采集**：在 step1 中管理站点（增/删/改），选择采集模式（接口监听 / DOM 拾取），启动采集。原始数据存入 `ods_data/`
2. **DWD 清洗**：step2 读取 ODS 数据，统一字段格式、去重、按站点合并，输出至 `dwd_data/`
3. **ADS 导出**：step3 一键合并所有站点明细，自动打开 Excel，文件存于 `ads_output/`

> 💡 点击软件顶部 **📖 使用说明** 可打开本地帮助文档。

## 架构设计要点

- **MDM/ODS/DWD 三层配置联动**：`mdm_config.json` 为主数据唯一源，ODS 和 DWD 配置均从中自动派生并同步，支持孤儿站点/字段检测与清理
- **全局列 + 站点级映射**：DWD 层定义全局输出列（一致性维度），每个站点维护自己的字段映射和格式规则，新增站点自动派生默认配置
- **格式规则引擎**：`etl_core.py` 实现可扩展的转换算子（strip / hyperlink / decimal_2 / int / date_ymd），新增格式只需加规则项
- **插件化步骤**：`steps/` 下新建文件 + `step_list.py` 注册即可添加新步骤，无需修改主程序
- **进程隔离**：DOM 拾取模式通过子进程启动 WebView2，避免阻塞 GUI 主线程
- **配置驱动**：新增站点无需修改代码，所有行为由 JSON 配置控制
- **前置校验、快速失败**：DWD 转换前先校验所有站点（文件存在性、映射完整性），有错误直接阻断

## ETL 核心流程

text
ODS (原始CSV)
  │
  ├─ 全字段去重（drop_duplicates）
  │
DWD (清洗后CSV)
  │
  ├─ 字段映射（全局列 → 站点源字段，"无"显式标记）
  ├─ 格式转换（规则引擎）
  │
ADS (汇总Excel)
  │
  └─ 多站点合并 + 全行去重 → 输出 Excel


## Git 版本管控

| 纳入仓库（可提交） | Git自动忽略（不提交） |
|---------|------|
| `src/`、`configs/`、`doc/`、`main_app.py`、`requirements.txt`、`README.md` | `ods_data/`、`dwd_data/`、`ads_output/`、`_cookies/`、`__pycache__/` |

若目录曾经被提交过仓库，执行命令取消追踪（本地文件不会删除）：

bash
git rm -r --cached ods_data/ dwd_data/ ads_output/ _cookies/
git commit -m "屏蔽运行数据目录，交由gitignore管控"


## 注意事项

- Cookie 属于个人账号隐私，**禁止上传至公共仓库**
- 更换设备时复制项目文件夹，重新配置 Cookie 即可
- 数据目录可随时清空，不影响源码与配置
- 新增站点或修改清洗规则，编辑配置文件或对应 `src/` 模块即可

## 反爬对抗复盘（技术决策记录）

项目在采集层先后尝试了两种方案，均因目标站点更新而失效：

1. **Playwright 接口监听模式**：通过注入 JS Hook `fetch` 自动捕获 XHR 响应，用户从弹窗中选择目标接口。后期猎聘、Boss 直聘均能通过 CDP 痕迹、TLS 指纹等识别 Playwright，启动即白屏。
2. **WebView2 DOM 拾取模式**：改用无 CDP 暴露的 WebView2 宿主，用户右键拾取元素 CSS 路径进行抓取。后期 Boss 直聘前端改版（CSS-in-JS 哈希、虚拟列表），原有选择器全部失效；同时薪资字段存在字体反爬（自定义字体映射数字），DOM 层无法稳定获取原始值。

**决策**：个人低频需求下，持续对抗反爬的边际成本已远超收益。采集层暂停维护，ETL 管道改为接收手动导出的 CSV 作为输入源，继续完成数据治理练习目标。


直接全选复制保存为 README.md 即可。需要我微调措辞或者补充其他内容随时说。