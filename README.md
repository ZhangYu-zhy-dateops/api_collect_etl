# API采集分层ETL工具
## 项目简介
基于Python + Tkinter开发的桌面端可视化数据采集、清洗、汇总工具，遵循ODS-DWD-ADS数据分层架构，实现手动登录和点击翻页，自动网页抓取、数据规整、多站点数据一键合并导出Excel，全程图形化操作，无需命令行。

## 目录结构
```
api_collect_etl/
├─ configs/                     # 配置文件夹
│   ├─ ods_config.json          # 原始采集层抓取参数配置
│   ├─ dwd_config.json          # 明细层清洗规则配置
│   └─ ads_config.json          # 汇总导出规则配置
├─ src/
│   ├─ steps/                   # UI分步页面代码
│   │    ├─ step_list.py        # 步骤列表：新写步骤代码放到steps文件夹后，在此文件中列出名字，主页会自动显示
│   │    ├─ step1_ods_crawl.py  # 步骤1：网页原始数据采集
│   │    ├─ step2_dwd_etl.py    # 步骤2：数据清洗规整
│   │    └─ step3_ads_export.py # 步骤3：多站点数据合并导出Excel
│   ├─ collector_get_json.py       # playwright监听接口响应方式，获取数据
│   ├─ collector_get_json.js       # 浏览器注入JS
│   ├─ collector_get_dom.js       # 用户从界面上配置Dom网页元素方式，获取数据
│   ├─ etl_core.py              # 数据拼接合并核心模块
│   ├─ config_io.py             # 配置文件读写工具
│   ├─ ui_dialogs.py            # 配置编辑弹窗组件
│   └─ _cookies/                 # 浏览器Cookie缓存（Git忽略，隐私文件）
├─ ods_data/                    # 原始抓取数据（程序运行生成，Git忽略）
├─ dwd_data/                    # 清洗后明细数据（程序运行生成，Git忽略）
├─ ads_output/                  # 最终汇总Excel报表（程序运行生成，Git忽略）
├─ doc/
│   └─ help.html                # 本地网页版使用帮助文档
├─ main_app.py                  # 程序入口启动文件
├─ README.md                    # 项目说明文档
├─ requirements.txt             # Python依赖列表
└─ .gitignore                   # Git提交忽略规则配置
```

## 环境部署
### 1. 运行环境
Python 版本：`3.9`以上

### 2. 安装依赖
终端进入项目根目录，执行命令安装所需第三方库：
```bash
pip install -r requirements.txt
```

### 3. 启动程序
```bash
python main_app.py
```

## 标准使用流程
1. **第一步：原始数据采集（ODS层）**
切换至采集标签页，载入站点抓取配置，填写网站标识、网站名、网址，选择采集方式，点采集按钮启动采集；抓取后的原始数据自动存入 `ods_data` 目录。

2. **第二步：数据清洗规整（DWD层）**
切换至清洗步骤页面，读取原始采集数据，统一字段格式、剔除无效脏数据、去重、按网站标识合并；清洗完毕的明细文件输出至 `dwd_data` 文件夹。

3. **第三步：多站点数据汇总导出（ADS层）**
进入汇总导出页面，点击【生成汇总数据】；程序自动拼接所有站点明细数据。
- 弹出成功提示框，点击确定后系统自动打开Excel查看汇总表格
- 最终文件存放路径：`ads_output/`

4. **查阅使用教程**
点击软件顶部 **📖 使用说明** 按钮，系统默认浏览器打开本地 `help.html` 详细使用文档。

## Git版本管控规则
### 纳入仓库托管（可提交）
源码、配置模板、帮助文档、依赖清单等静态文件：
`src/`、`configs/`、`doc/`、`main_app.py`、`README.md`、`requirements.txt`

### Git自动忽略（不会提交至仓库）
程序运行生成的数据文件、缓存、隐私信息：
- 业务数据目录：`ods_data/`、`dwd_data/`、`ads_output/`
- 隐私缓存：`configs/cookies/`
- Python编译缓存：`__pycache__/`、`*.pyc`

> 若目录曾经被提交过仓库，执行命令取消追踪（本地文件不会删除）：
> ```bash
> git rm -r --cached ods_data/ dwd_data/ ads_output/ src/_cookies/
> git commit -m "屏蔽运行数据目录，交由gitignore管控"
> ```

## 工具核心优势
- 🖥️ 可视化桌面界面，全程无需命令行操作
- 📊 标准数仓分层架构，数据流转清晰可追溯
- 📑 纯原始数据拼接合并，无强制空值填充，最大程度保留原始数据
- 🛡️ 内置JS注入脚本，适配主流网页前端反爬机制
- 📦 一键合并多站点数据，自动导出标准Excel报表
- 📖 本地HTML帮助文档，查阅便捷

## 注意事项
1. Cookie文件属于个人账号隐私，禁止上传至公共代码仓库；
2. 更换设备使用时，复制完整项目文件夹，重新配置Cookie即可正常抓取；
3. `ods_data`、`dwd_data`、`ads_output` 文件夹可随时清空，不会损坏程序源码与配置；
4. 新增站点、调整清洗规则，修改对应配置文件与src下核心脚本即可拓展。