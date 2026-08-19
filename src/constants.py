# src/constants.py
"""
项目全局常量定义
用途：存放配置文件路径、JSON字段名、UI文本、采集器可调参数
所有魔法字符串、经常调整的数值统一在此维护，业务代码禁止硬编码
"""

# ========== mdm_config.json 主数据配置字段 ==========
# 主数据源配置文件路径
CFG_MDM_CONFIG_PATH = "configs/mdm_config.json"
# 网站唯一标识key
CFG_MDM_SITE_KEY = "site_key"
# 网站显示名称
CFG_MDM_SITE_NAME = "site_name"
# 网站访问地址
CFG_MDM_WEB_URL = "web_url"

# ========== ods_config.json 原始数据层配置字段 ==========
# ODS原始层配置文件路径
CFG_ODS_CONFIG_PATH = "configs/ods_config.json"
# ODS原始数据保存目录
CFG_ODS_SAVE_DIR = "ods_save_dir"
# Cookie持久化存储目录
CFG_ODS_COOKIES_DIR = "cookies_dir"
# 网站采集配置集合key
CFG_ODS_SITE_COLLECT = "site_collect"
CFG_ODS_COLLECT_MODE = "collect_mode"
# 目标接口地址
CFG_ODS_API_URL = "api_url"
# DOM采集选择器配置
CFG_ODS_DOM_SELECTORS = "dom_selectors"

# ========== dwd_config.json 明细数据层配置字段 ==========
# DWD清洗明细层配置文件路径
CFG_DWD_CONFIG_PATH = "configs/dwd_config.json"
# DWD清洗后数据输出目录
CFG_DWD_SAVE_DIR = "dwd_save_dir"
# 全局导出列配置
CFG_DWD_GLOBAL_COLUMNS = "global_export_columns"
# 清洗转换规则映射表
CFG_DWD_RULE_MAP = "rule_map"
# DWD配置默认模板，新建配置时使用
DEFAULT_DWD_TPL = {
    CFG_DWD_GLOBAL_COLUMNS: [],
    CFG_DWD_RULE_MAP: {}
}
# 字段映射配置（源字段→目标字段）
CFG_DWD_FIELD_MAPPING = "field_mapping"
# 列格式化规则配置
CFG_DWD_COLUMN_FORMAT = "column_format"

# ========== ads_config.json 应用输出层配置字段 ==========
CFG_ADS_CONFIG_PATH = "configs/ads_config.json"
# ADS汇总层输出目录
CFG_ADS_OUTPUT_DIR = "output_dir"
# ADS输出文件名
CFG_ADS_OUTPUT_FILENAME = "output_filename"

# ========== 采集器 collector_get_json 可调整运行参数 ========
# 是否开启Cookie持久化保存/加载
SAVE_COOKIES = True
# 浏览器空闲超时(秒)，无操作自动停止采集
IDLE_TIMEOUT = 300
# 采集器JS脚本文件路径（注入浏览器的脚本）
JS_FILE = "src/collector_get_json.js"

# 启动后等待捕获接口最大超时秒数
COLLECT_RESP_WAIT_MAX_SEC = 60
# 等待接口循环，每次sleep间隔(秒)
COLLECT_RESP_WAIT_STEP = 2
# 网页goto加载失败最大重试次数
COLLECT_PAGE_RETRY_TIMES = 3
# 主监听循环休眠间隔(秒)，降低CPU占用
COLLECT_LOOP_SLEEP = 5

# 文件命名模板，修改输出文件名规则只改动此处
# 原始接口JSON文件模板
COLLECT_FMT_JSON = "{site_key}_page_{page}.json"
# 原始数据CSV导出模板
COLLECT_FMT_CSV = "{site_key}_page_{page}.csv"
# Cookie持久化存储文件模板
COLLECT_FMT_COOKIE = "{site_key}_cookies.json"

# ========== 采集器 collector_get_dom 可调整运行参数 ========
# 默认输出excel文件名模板，{site_key}会被替换
COLLECT_DOM_OUTPUT_CSV = "{site_key}_dom采集.csv"

# ========== step1.py =========
ODS_DEFAULT_OUTPUT_DIR="./ods_data"

# ===== step2.py =======
DWD_DEFAULT_OUTPUT_DIR="./dwd_data"

# ===== step3.py ========
# DWD输出文件后缀
DWD_MERGE_SUFFIX = "_合并.csv"

ADS_DEFAULT_OUTPUT_DIR="./ads_output"
ADS_DEFAULT_OUTFILE_FILENAME="汇总报表.xlsx"


# ======= etl_core.py 常量==============
FORMAT_OPTIONS = [
    ("原始原样", "raw"),
    ("去除首尾空格", "strip"),
    ("Excel超链接", "hyperlink"),
    ("保留2位小数", "decimal_2"),
    ("转为整数", "int"),
    ("日期统一 yyyy-MM-dd", "date_ymd")
]

# =========== UI界面显示列名（GUI表格展示文本） ==========
UI_COL_SITE_KEY = "网站标识"
UI_COL_SITE_NAME = "网站名"
UI_COL_WEB_URL = "网址"
UI_COL_COLLECT_MODE = "采集类型"
COLOR_BG="#F6F9FF"

# ======= UI 状态栏配色 ==========
UI_STATUS_COLOR_MAP = {
    "info": {"bg": "#d1ecf1", "fg": "#0c5460", "icon": "💡"},
    "success": {"bg": "#d4edda", "fg": "#155724", "icon": "✅"},
    "warning": {"bg": "#fff3cd", "fg": "#856404", "icon": "⚠️"},
    "error": {"bg": "#f8d7da", "fg": "#721c24", "icon": "❌"},
    "running": {"bg": "#cce5ff", "fg": "#004085", "icon": "▶"},
}