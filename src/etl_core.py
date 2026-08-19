# src/etl_core.py

import os
import glob
import pandas as pd
from src.config_io import load_config, save_config
from src.constants import (
    FORMAT_OPTIONS,
    CFG_DWD_RULE_MAP,
    CFG_DWD_GLOBAL_COLUMNS,
    CFG_DWD_FIELD_MAPPING,
    CFG_DWD_COLUMN_FORMAT,
    DWD_MERGE_SUFFIX,
    ADS_DEFAULT_OUTPUT_DIR,
    ADS_DEFAULT_OUTFILE_FILENAME
)


# ===================== 格式规则 =====================
FORMAT_VAL_LIST = [v for _, v in FORMAT_OPTIONS]


# ===================== 校验 =====================
def check_single_site(site_key, ods_dir, config_path):
    """校验单个站点配置"""
    csv_list = sorted(glob.glob(os.path.join(ods_dir, f"{site_key}_*.csv")))
    if not csv_list:
        return "error", "无ODS原始数据文件", {}, {}

    try:
        df_head = pd.read_csv(csv_list[0], encoding="utf-8-sig", nrows=0)
        ods_header = set(df_head.columns.tolist())
    except Exception as e:
        return "error", f"读取表头失败:{str(e)}", {}, {}

    all_dwd_cfg = load_config(config_path)
    global_cols = all_dwd_cfg.get(CFG_DWD_GLOBAL_COLUMNS, [])
    if not global_cols:
        return "error", "未配置全局输出字段", {}, {}

    rule_map = all_dwd_cfg.get(CFG_DWD_RULE_MAP, {})
    site_cfg = rule_map.get(site_key, None)
    if not site_cfg:
        return "error", "暂无映射配置，请双击编辑", {}, {}

    field_map = site_cfg.get(CFG_DWD_FIELD_MAPPING, {})
    fmt_map = site_cfg.get(CFG_DWD_COLUMN_FORMAT, {})
    need_save = False
    err_msgs = []

    for col in global_cols:
        src = field_map.get(col, "")
        # 改动：只有空字符串才判定未配置；"无"属于合法配置，不报错
        if not src:
            err_msgs.append(f"【{col}】未配置源字段")
            continue
        if src != "无" and src not in ods_header:
            field_map[col] = ""
            need_save = True
            err_msgs.append(f"【{col}】源字段不存在已清空")

    for col in global_cols:
        fmt = fmt_map.get(col, "raw")
        if fmt not in FORMAT_VAL_LIST:
            err_msgs.append(f"【{col}】格式规则非法")

    if err_msgs:
        if need_save:
            site_cfg[CFG_DWD_FIELD_MAPPING] = field_map
            save_config(all_dwd_cfg, config_path)
        return "error", "；".join(err_msgs), field_map, fmt_map

    return "pass", "", field_map, fmt_map


# ===================== 转换 =====================
def apply_format_transforms(df, fmt_map):
    """根据格式规则转换DataFrame"""
    if not fmt_map:
        return df

    for col, fmt in fmt_map.items():
        if col not in df.columns:
            continue

        if fmt == "strip":
            df[col] = df[col].astype(str).str.strip()
        elif fmt == "hyperlink":
            df[col] = df[col].astype(str).apply(lambda x: f'=HYPERLINK("{x}","{x}")' if x and x.startswith("http") else x)
        elif fmt == "decimal_2":
            df[col] = pd.to_numeric(df[col], errors='coerce').round(2)
        elif fmt == "int":
            df[col] = pd.to_numeric(df[col], errors='coerce').fillna(0).astype(int)
        elif fmt == "date_ymd":
            df[col] = pd.to_datetime(df[col], unit='ms', errors='coerce').dt.strftime("%Y-%m-%d %H:%M:%S")

    return df


def export_site_data(site_key, ods_dir, dw_dir, full_dwd_config):
    """导出单个站点DWD数据"""
    pattern = os.path.join(ods_dir, f"{site_key}_*.csv")
    csv_files = sorted(glob.glob(pattern))
    if not csv_files:
        raise Exception(f"无数据文件: {site_key}")

    dfs = []
    for f in csv_files:
        df = pd.read_csv(f, encoding="utf-8-sig")
        dfs.append(df)
    df_all = pd.concat(dfs, ignore_index=True)

    # 全字段匹配去重，保留第一次出现
    df_all = df_all.drop_duplicates(keep="first")

    global_cols = full_dwd_config.get(CFG_DWD_GLOBAL_COLUMNS, [])
    rule_map = full_dwd_config.get(CFG_DWD_RULE_MAP, {})
    site_cfg = rule_map.get(site_key, {})

    field_map = site_cfg.get(CFG_DWD_FIELD_MAPPING, {})
    fmt_map = site_cfg.get(CFG_DWD_COLUMN_FORMAT, {})

    result_df = pd.DataFrame()
    total_rows = len(df_all)

    # 来源列
    result_df["来源"] = [site_key] * total_rows

    # 数据列
    for out_col in global_cols:
        src_col = field_map.get(out_col, "")
        if src_col == "无":
            # 映射为无，整列填充字符串"无"
            result_df[out_col] = ["无"] * total_rows
        elif src_col and src_col in df_all.columns:
            result_df[out_col] = df_all[src_col]
        else:
            result_df[out_col] = [""] * total_rows

    # 应用格式转换
    result_df = apply_format_transforms(result_df, fmt_map)

    output_filename = f"{site_key}{DWD_MERGE_SUFFIX}"
    output_path = os.path.join(dw_dir, output_filename)
    result_df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path


# ===================== ADS 汇总 =====================
def generate_ads_reports(dwd_dir, ads_dir=None, out_excel=None):
    """
    ADS汇总报表
    :param dwd_dir: DWD目录
    :param ads_dir: 输出目录，None使用常量ADS_DEFAULT_OUTPUT_DIR
    :param out_excel: 完整输出路径，None使用目录+ADS_DEFAULT_OUTFILE_FILENAME
    :return: 输出excel完整路径
    """
    if ads_dir is None:
        ads_dir = ADS_DEFAULT_OUTPUT_DIR
    if out_excel is None:
        out_excel = os.path.join(ads_dir, ADS_DEFAULT_OUTFILE_FILENAME)

    files = glob.glob(os.path.join(dwd_dir, f"*{DWD_MERGE_SUFFIX}"))
    if not files:
        raise Exception("未找到任何DWD合并文件")

    df_list = []
    for f in files:
        df_list.append(pd.read_csv(f, encoding="utf-8-sig"))

    result = pd.concat(df_list, ignore_index=True)
    # 整体全行去重
    result = result.drop_duplicates(keep="first", ignore_index=True)

    os.makedirs(ads_dir, exist_ok=True)
    result.to_excel(out_excel, index=False)
    return out_excel