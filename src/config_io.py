import json
import os
import sys
from copy import deepcopy
from typing import Dict, Any, Tuple, List


def get_resource_path(relative_path: str) -> str:
    """
    本地开发 / PyInstaller EXE打包双环境路径适配
    :param relative_path: 配置文件相对路径
    :return: 文件真实绝对路径
    """
    if hasattr(sys, "_MEIPASS"):
        # EXE打包后临时解压目录
        base = sys._MEIPASS
    else:
        # 源码运行，取当前工作目录
        base = os.path.abspath(".")
    return os.path.join(base, relative_path)


def load_config(config_path: str) -> Dict[str, Any] | List[Any]:
    """
    加载JSON配置文件，自动适配exe打包路径，支持数组/对象两种根节点
    :param config_path: 配置文件相对路径
    :return: 解析后的配置字典或数组
    :raises FileNotFoundError: 文件不存在抛出异常
    """
    real_path = get_resource_path(config_path)
    if not os.path.exists(real_path):
        raise FileNotFoundError(f"配置文件不存在：{real_path}")
    with open(real_path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(cfg: Dict[str, Any], config_path: str) -> None:
    """
    保存配置字典到JSON文件，过滤Python特殊类型，适配打包环境
    :param cfg: 待保存配置字典
    :param config_path: 配置文件相对路径
    """
    real_path = get_resource_path(config_path)
    # json序列化再反序列化，剔除不能序列化的Python对象
    pure_data = json.loads(json.dumps(cfg))
    with open(real_path, "w", encoding="utf-8") as f:
        json.dump(pure_data, f, ensure_ascii=False, indent=4)


def ensure_config_exists(config_path: str, default_data: Dict[str, Any]) -> None:
    """
    检测配置文件，不存在则使用默认模板生成
    :param config_path: 配置文件相对路径
    :param default_data: 默认配置模板字典
    """
    real_path = get_resource_path(config_path)
    dir_name = os.path.dirname(real_path)
    # exe运行时临时目录不需要手动创建，只处理源码环境
    if dir_name and not os.path.exists(dir_name):
        os.makedirs(dir_name, exist_ok=True)
    # 文件不存在则写入默认配置
    if not os.path.exists(real_path):
        with open(real_path, "w", encoding="utf-8") as f:
            json.dump(default_data, f, ensure_ascii=False, indent=4)


def batch_merge_mdm_to_ods(
    ods_site_collection: Dict[str, Any],
    mdm_site_collection: List[Dict[str, Any]],
    mdm_field_site_key: str,
    mdm_field_site_name: str,
    mdm_field_web_url: str,
    default_ods_site: Dict[str, Any]
) -> Tuple[Dict[str, Any], bool]:
    """
    批量：MDM数组站点合并到ODS站点集合（内存操作，不写磁盘）
    MDM输入为数组 [{"site_key":"xxx","site_name":"xxx","web_url":"xxx"},...]
    规则：
        1. MDM有、ODS无 → 使用default_ods_site为模板新建，再覆盖MDM主数据字段
        2. MDM有、ODS有 → 仅覆盖3个主数据字段，保留ODS采集参数
        3. ODS独有（MDM不存在）的站点：原样保留不动

    :param ods_site_collection: ODS原始站点集合 {site_key:item}
    :param mdm_site_collection: MDM原始站点集合 list数组
    :param mdm_field_site_key: 主数据site_key字段
    :param mdm_field_site_name: 主数据name字段
    :param mdm_field_web_url: 主数据web_url字段
    :param default_ods_site: 新建ODS站点使用的默认模板（采集参数默认值）
    :return: (新ODS集合副本, bool是否发生变更)
    """
    new_ods = deepcopy(ods_site_collection)
    changed = False

    for mdm_item in mdm_site_collection:
        site_key = mdm_item.get(mdm_field_site_key)
        if not site_key:
            continue

        if site_key not in new_ods:
            # MDM存在，ODS不存在：新建
            base_item = deepcopy(default_ods_site)
            base_item[mdm_field_site_key] = site_key
            base_item[mdm_field_site_name] = mdm_item.get(mdm_field_site_name, "")
            base_item[mdm_field_web_url] = mdm_item.get(mdm_field_web_url, "")
            new_ods[site_key] = base_item
            changed = True
        else:
            # 已存在，仅更新主数据字段
            target = new_ods[site_key]
            updated = False
            mdm_name = mdm_item.get(mdm_field_site_name)
            mdm_url = mdm_item.get(mdm_field_web_url)
            if mdm_name is not None and target.get(mdm_field_site_name) != mdm_name:
                target[mdm_field_site_name] = mdm_name
                updated = True
            if mdm_url is not None and target.get(mdm_field_web_url) != mdm_url:
                target[mdm_field_web_url] = mdm_url
                updated = True
            if updated:
                changed = True

    return new_ods, changed


def batch_merge_mdm_to_dwd(
    dwd_rule_map: Dict[str, Any],
    mdm_site_list: List[Dict[str, Any]],
    mdm_field_site_key: str,
    mdm_field_site_name: str,        # MDM主数据中的站点名称字段
    dwd_field_mapping: str,          # DWD field_mapping key名
    dwd_field_column_format: str,    # DWD column_format key名
    global_export_cols: List[str],
) -> Tuple[Dict[str, Any], int, int, bool]:
    """
    MDM数组站点合并到DWD rule_map
    规则：
        1. DWD已存在site_key：仅覆盖site_name；映射、格式化保留DWD本地
        2. DWD不存在site_key：直接使用global_export_cols初始化mapping/format
        3. DWD独有、MDM没有的站点完整保留

    :param dwd_rule_map: DWD原有 rule_map 字典
    :param mdm_site_list: MDM原始list数组 [{"site_key":"xxx",...}]
    :param mdm_field_site_key: MDM数组内site_key字段名
    :param mdm_field_site_name: MDM主数据中站点名称字段
    :param dwd_field_mapping: DWD field_mapping key名称
    :param dwd_field_column_format: DWD column_format key名称
    :param global_export_cols: 全局输出列
    :return: (合并后新rule_map, 新增站点数, 更新名称站点数, 是否发生变更)
    """
    new_rule_map = deepcopy(dwd_rule_map)
    changed = False
    add_count = 0
    update_name_count = 0

    for mdm_item in mdm_site_list:
        site_key = mdm_item.get(mdm_field_site_key)
        if not site_key:
            continue

        mdm_site_name = mdm_item.get(mdm_field_site_name, site_key)

        if site_key in new_rule_map:
            exist_rule = new_rule_map[site_key]
            if exist_rule.get(mdm_field_site_name, "") != mdm_site_name:
                exist_rule[mdm_field_site_name] = mdm_site_name
                update_name_count += 1
                changed = True
        else:
            # 新建站点：底层直接按全局列初始化，不再是空{}
            new_rule = {
                mdm_field_site_name: mdm_site_name,
                dwd_field_mapping: {col: "无" for col in global_export_cols},
                dwd_field_column_format: {col: "raw" for col in global_export_cols}
            }
            new_rule_map[site_key] = new_rule
            add_count += 1
            changed = True

    return new_rule_map, add_count, update_name_count, changed


def calc_ods_orphan_sites(
    mdm_site_list: List[Dict[str, Any]],
    mdm_field_site_key: str,
    ods_site_collection: Dict[str, Any]
) -> List[str]:
    """计算ODS孤儿站点：ODS存在、MDM已移除的site_key"""
    mdm_keys = set()
    for item in mdm_site_list:
        sk = item.get(mdm_field_site_key)
        if sk:
            mdm_keys.add(sk)
    orphan = [sk for sk in ods_site_collection if sk not in mdm_keys]
    return sorted(orphan)


def drop_ods_orphan_sites(
    ods_site_collection: Dict[str, Any],
    drop_site_keys: List[str]
) -> Tuple[Dict[str, Any], bool]:
    """删除ODS指定孤儿站点，返回副本与变更标记"""
    ods_new = deepcopy(ods_site_collection)
    changed = False
    for sk in drop_site_keys:
        if sk in ods_new:
            del ods_new[sk]
            changed = True
    return ods_new, changed


def calc_unused_dwd_fields(
    global_export_cols: List[str],
    dwd_rule_map: Dict[str, Any],
    dwd_field_mapping: str,
    dwd_field_column_format: str,
) -> List[str]:
    """
    找出DWD rule_map内，不在全局输出列中的废弃字段集合
    """
    exist_keys = set()
    for site_cfg in dwd_rule_map.values():
        exist_keys.update(site_cfg.get(dwd_field_mapping, {}).keys())
        exist_keys.update(site_cfg.get(dwd_field_column_format, {}).keys())
    global_set = set(global_export_cols)
    return sorted(k for k in exist_keys if k not in global_set)


def drop_unused_dwd_fields(
    dwd_rule_map: Dict[str, Any],
    drop_col_list: List[str],
    dwd_field_mapping: str,
    dwd_field_column_format: str,
) -> Tuple[Dict[str, Any], bool]:
    """
    删除DWD所有站点mapping/format里指定废弃列
    :return: (新rule_map副本, 是否变更)
    """
    rule_map = deepcopy(dwd_rule_map)
    drop_set = set(drop_col_list)
    changed = False
    for site_cfg in rule_map.values():
        fm = site_cfg.get(dwd_field_mapping, {})
        fmt = site_cfg.get(dwd_field_column_format, {})
        for c in drop_set:
            if c in fm:
                del fm[c]
                changed = True
            if c in fmt:
                del fmt[c]
                changed = True
    return rule_map, changed


def calc_dwd_orphan_sites(
    mdm_site_list: List[Dict[str, Any]],
    mdm_field_site_key: str,
    dwd_rule_map: Dict[str, Any]
) -> List[str]:
    """
    计算DWD孤儿站点：DWD存在，但MDM主数据已不存在的site_key列表
    """
    mdm_keys = set()
    for item in mdm_site_list:
        sk = item.get(mdm_field_site_key)
        if sk:
            mdm_keys.add(sk)
    orphan = [sk for sk in dwd_rule_map if sk not in mdm_keys]
    return sorted(orphan)


def drop_dwd_orphan_sites(
    dwd_rule_map: Dict[str, Any],
    drop_site_keys: List[str]
) -> Tuple[Dict[str, Any], bool]:
    """
    从DWD rule_map删除指定孤儿站点
    :return: (新rule_map副本, 是否变更)
    """
    rule_map = deepcopy(dwd_rule_map)
    changed = False
    for sk in drop_site_keys:
        if sk in rule_map:
            del rule_map[sk]
            changed = True
    return rule_map, changed