#!/usr/bin/env python3
"""
sheet_publisher.py — 自动生成飞书「统计-拒审美化功能使用率」表格的周报/日报 Sheet

用法：
  # 周报模式
  python scripts/claude/sheet_publisher.py --mode weekly \\
    --sheet-title "3.26-4.1" --prev-sheet "3.19-3.25" \\
    --start-date 2026-03-26 --end-date 2026-04-02

  # 日报模式（自动查当天和前一天）
  python scripts/claude/sheet_publisher.py --mode daily \\
    --sheet-title "3.28" --target-date 2026-03-28

  # dry-run（只查数据，不写飞书）
  python scripts/claude/sheet_publisher.py --mode daily \\
    --sheet-title "3.28" --target-date 2026-03-28 --dry-run

飞书表格：统计-拒审美化功能使用率
Token: NP7Is2a6Th0p4dtfn4sctJBmnYg
汇总 Sheet sheetId: JZpZsZ
"""

import argparse
import json
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

# ── 路径配置 ──────────────────────────────────────────────────
_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(_root / "scripts"))

from db_utils import query_to_df  # noqa: E402

# ── 常量 ───────────────────────────────────────────────────────
SHEET_TOKEN = "NP7Is2a6Th0p4dtfn4sctJBmnYg"
SUMMARY_SHEET_ID = "JZpZsZ"
SQL_DOC_TOKEN = "VIFHd4AeZo3p97xiv6XcERADnXf"
SQL_DOC_URL = "https://feishu.cn/wiki/CMHfw0eShiAMOmkydkUctkh6nje"

COMMON_FILTERS = """
    AND b.appid < 1000000000000000000
    AND b.appid != 0
"""


# ═══════════════════════════════════════════════════════════════
# SQL 构造
# ═══════════════════════════════════════════════════════════════

def build_sql_show(start: str, end: str) -> str:
    """SQL A: show_status != 8, deleted=0，按 Web/API 分端"""
    return f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{start} 00:00:00'
      AND operation_time < '{end} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    a.show_status,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time BETWEEN '{start} 00:00:00' AND '{end} 00:00:00'
  AND deleted = 0
  AND show_status != 8
  {COMMON_FILTERS}
GROUP BY 1, 2
"""


def build_sql_audit(start: str, end: str) -> str:
    """SQL B: show_status = 8，不加 deleted=0，按 Web/API 分端"""
    return f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{start} 00:00:00'
      AND operation_time < '{end} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    a.final_audit_result,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time BETWEEN '{start} 00:00:00' AND '{end} 00:00:00'
  AND show_status = 8
  {COMMON_FILTERS}
GROUP BY 1, 2
"""


# ═══════════════════════════════════════════════════════════════
# 数据提取
# ═══════════════════════════════════════════════════════════════

def fetch_platform_data(start: str, end: str) -> dict:
    """
    查询并返回 Web/API 两端各 7 个原始数字。

    返回格式：
    {
      'Web端': {'s1':..,'s2':..,'s3':..,'s4':..,'s8':..,'审核':..,'通过':..},
      'API端': {...}
    }
    """
    import pandas as pd

    print(f"  [SQL A] 查展示状态 {start} ~ {end} ...")
    df_show = query_to_df(build_sql_show(start, end))
    for col in ['show_status', 'cnt']:
        if col in df_show.columns:
            df_show[col] = pd.to_numeric(df_show[col], errors='coerce')

    print(f"  [SQL B] 查审核状态 {start} ~ {end} ...")
    df_audit = query_to_df(build_sql_audit(start, end))
    for col in ['final_audit_result', 'cnt']:
        if col in df_audit.columns:
            df_audit[col] = pd.to_numeric(df_audit[col], errors='coerce')

    result = {}
    for platform in ['Web端', 'API端']:
        show = df_show[df_show['platform'] == platform].set_index('show_status')['cnt'].to_dict() if len(df_show) else {}
        audit = df_audit[df_audit['platform'] == platform].set_index('final_audit_result')['cnt'].to_dict() if len(df_audit) else {}

        s1 = int(show.get(1, 0))
        s2 = int(show.get(2, 0))
        s3 = int(show.get(3, 0))
        s4 = int(show.get(4, 0))
        s8 = int(sum(audit.values()))
        reviewed = int(sum(audit.values()))           # 已审核 = 全部 final_audit_result 有值的
        passed = int(audit.get(1, 0) + audit.get(2, 0) + audit.get(3, 0))  # 通过人审

        result[platform] = {
            's1': s1, 's2': s2, 's3': s3, 's4': s4, 's8': s8,
            '审核': reviewed, '通过': passed,
        }
        print(f"  {platform}: s1={s1} s2={s2} s3={s3} s4={s4} s8={s8} 审核={reviewed} 通过={passed}")

    return result


# ═══════════════════════════════════════════════════════════════
# 飞书工具
# ═══════════════════════════════════════════════════════════════

def feishu_run(args: list, capture=True) -> str:
    """执行 feishu CLI 命令，返回 stdout 字符串。"""
    cmd = ["feishu"] + args
    print(f"  $ {' '.join(cmd)}")
    r = subprocess.run(cmd, capture_output=capture, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"feishu 命令失败:\n{r.stderr}")
    return r.stdout.strip() if capture else ""


def append_sql_to_doc(content: str) -> str:
    """追加 SQL 记录到 SQL 记录文档，返回文档 URL。"""
    feishu_run(["docx", "append", SQL_DOC_TOKEN, "-c", content])
    print(f"  ✅ SQL 已追加到记录文档: {SQL_DOC_URL}")
    return SQL_DOC_URL


def add_sheet(title: str) -> str:
    """新建 Sheet，返回 sheetId。"""
    out = feishu_run(["sheet", "add-sheet", SHEET_TOKEN, "--title", title])
    data = json.loads(out)
    sheet_id = data.get("sheetId") or data.get("sheet_id")
    if not sheet_id:
        raise RuntimeError(f"add-sheet 返回中找不到 sheetId: {out}")
    print(f"  新建 Sheet: title={title}, sheetId={sheet_id}")
    return sheet_id


def _cell(value):
    """
    将单元格值转为飞书 write API 支持的格式。
    以 '=' 开头的字符串自动包装为 {type:formula} 对象，确保飞书正确解析为公式。
    """
    if isinstance(value, str) and value.startswith("="):
        return {"type": "formula", "text": value}
    return value


def write_range(sheet_id: str, cell_range: str, values: list):
    """
    写入一个区域。values 是二维列表（行×列）。
    使用 --values 参数避免 -f 挂起问题。
    公式单元格自动包装为 {type:formula} 对象。
    """
    converted = [[_cell(v) for v in row] for row in values]
    values_json = json.dumps(converted, ensure_ascii=False)
    feishu_run([
        "sheet", "write", SHEET_TOKEN,
        f"{sheet_id}!{cell_range}",
        "--values", values_json,
    ])


# ═══════════════════════════════════════════════════════════════
# 周报 Sheet 构建
# ═══════════════════════════════════════════════════════════════

def build_weekly_sheet(sheet_id: str, data: dict, sheet_title: str, prev_sheet: str):
    """
    写入完整的周报 Sheet 内容。
    data: {'Web端': {...7个数字...}, 'API端': {...}}
    """
    web = data['Web端']
    api = data['API端']
    p = prev_sheet  # 上周 Sheet 名，用于跨 Sheet 引用

    # ── 1. 标题行 + Web端原始数字区（A1:F13）─────────────────
    block_web = [
        # 行1: 标题
        ["web端", "美化结果", "广告数", "占比", None, None],
        # 行2~6: 5个状态
        [None, "待美化",    web['s1'], "=C2/SUM($C$2:$C$6)", None, None],
        [None, "美化中",    web['s2'], "=C3/SUM($C$2:$C$6)", None, None],
        [None, "美化成功",  web['s3'], "=C4/SUM($C$2:$C$6)", None, None],
        [None, "美化失败",  web['s4'], "=C5/SUM($C$2:$C$6)", None, None],
        [None, "已确认 = 8", web['s8'], "=C6/SUM($C$2:$C$6)", None, None],
        # 行7: 空
        [None, None, None, None, None, None],
        # 行8: 二级标题
        [None, "指标", "数量", "比例", None, None],
        # 行9~13: 派生指标
        [None, "客户使用ai美化",              "=C4+C5+C3+C6", "=SUM(D3:D6)",       None, None],
        [None, "ai美化后的素材模型判断非渣",  "=C4+C6",       "=C10/(C4+C5+C6)",  None, None],
        [None, "客户对非渣的ai素材确认",      "=C6",          "=C11/C10",         None, None],
        [None, "已审核",                       web['审核'],    None,               None, None],
        [None, "确认的ai素材最终通过人审",    web['通过'],    "=C13/C12",         None, None],
    ]
    write_range(sheet_id, "A1:F13", block_web)

    # ── 2. 空行（行14~15）+ API端原始数字区（A16:F28）──────────
    block_api = [
        # 行16: 标题
        ["API", "美化结果", "广告数", "占比", None, None],
        # 行17~21: 5个状态
        [None, "待美化",    api['s1'], "=C17/SUM($C$17:$C$21)", None, None],
        [None, "美化中",    api['s2'], "=C18/SUM($C$17:$C$21)", None, None],
        [None, "美化成功",  api['s3'], "=C19/SUM($C$17:$C$21)", None, None],
        [None, "美化失败",  api['s4'], "=C20/SUM($C$17:$C$21)", None, None],
        [None, "已确认",    api['s8'], "=C21/SUM($C$17:$C$21)", None, None],
        # 行22: 空
        [None, None, None, None, None, None],
        # 行23: 二级标题
        [None, "指标", "数量", "比例", None, None],
        # 行24~28: 派生指标
        [None, "客户使用ai美化",              "=C19+C20+C18+C21", "=SUM(D18:D21)",       None, None],
        [None, "ai美化后的素材模型判断非渣",  "=C19+C21",         "=C25/(C19+C20+C21)", None, None],
        [None, "客户对非渣的ai素材确认",      "=C21",             "=C26/C25",           None, None],
        [None, "已审核",                       api['审核'],        None,                 None, None],
        [None, "确认的ai素材最终通过人审",    api['通过'],        "=C28/C27",           None, None],
    ]
    write_range(sheet_id, "A16:F28", block_api)

    # ── 3. 右侧环比区 ──────────────────────────────────────────
    # 列映射（从 H 列起，即列索引 8）：
    # H=注释, I=客户建广类型, J=时间, K=美化点击率, L=模型过审率, M=客户采纳率
    # N=人审过审率, O=全部需美化广告数, P=客户点击美化数, Q=送审数量
    # R=非渣数量, S=客户已采纳数量, T=媒体已人审数量, U=媒体人审通过数量

    # Web端三行（行2=本周, 行13=本周数据行, 行14=上周, 行15=环比）
    # 注：按现有 Sheet 模式，右侧对比区的"本周"行嵌在行 13（与左侧指标区同行）
    web_this_title = f"本周（{sheet_title}）"
    web_prev_title = f"上周（{prev_sheet}）"
    api_this_title = f"本周（{sheet_title}）"
    api_prev_title = f"上周（{prev_sheet}）"

    # Web端汇总对比区（行 12-15）
    # 行12: 表头
    header_row = [
        "每周AIGC周会同步的", "客户建广类型", "时间",
        "美化点击率", "美观度模型过审率", "客户采纳率", "人审过审率",
        "全部需美化广告数", "客户点击美化数", "送美观度模型审核数量",
        "美观度模型判断非渣数量", "客户已采纳数量", "媒体已人审数量", "媒体人审通过数量",
    ]
    write_range(sheet_id, "H1:U1", [header_row])

    # Web端：本周（行13）/ 上周（行14）/ 环比（行15）
    web_this = [
        "每周投放周会同步的", "Web端建广", web_this_title,
        "=D9",   # 美化点击率
        "=D10",  # 模型过审率
        "=D11",  # 客户采纳率
        "=D13",  # 人审过审率
        "=C9",   # 全部需美化广告数
        "=C9-C2",  # 客户点击美化数 = 总 - 待美化
        "=C10+C6", # 送审数量 ≈ 美化成功+已确认
        "=C10",  # 非渣数量
        "=C11",  # 已采纳
        "=C12",  # 已人审
        "=C13",  # 人审通过
    ]
    web_prev = [
        None, None, web_prev_title,
        f"='{p}'!K13", f"='{p}'!L13", f"='{p}'!M13", f"='{p}'!N13",
        f"='{p}'!O13", f"='{p}'!P13", f"='{p}'!Q13",
        f"='{p}'!R13", f"='{p}'!S13", f"='{p}'!T13", f"='{p}'!U13",
    ]
    web_ratio = [
        None, None, "环比",
        "=K13/K14-1", "=L13/L14-1", "=M13/M14-1", "=N13/N14-1",
        "=O13/O14-1", "=P13/P14-1", "=Q13/Q14-1",
        "=R13/R14-1", "=S13/S14-1", "=T13/T14-1", "=U13/U14-1",
    ]
    write_range(sheet_id, "H13:U13", [web_this])
    write_range(sheet_id, "H14:U14", [web_prev])
    write_range(sheet_id, "H15:U15", [web_ratio])

    # API端：本周（行16）/ 上周（行17）/ 环比（行18）
    api_this = [
        None, "API建广", api_this_title,
        "=D24",  "=D25", "=D26", "=D28",
        "=C24",
        "=C24-C17",
        "=C25+C21",
        "=C25", "=C26", "=C27", "=C28",
    ]
    api_prev = [
        None, None, api_prev_title,
        f"='{p}'!K16", f"='{p}'!L16", f"='{p}'!M16", f"='{p}'!N16",
        f"='{p}'!O16", f"='{p}'!P16", f"='{p}'!Q16",
        f"='{p}'!R16", f"='{p}'!S16", f"='{p}'!T16", f"='{p}'!U16",
    ]
    api_ratio = [
        None, None, "环比",
        "=K16/K17-1", "=L16/L17-1", "=M16/M17-1", "=N16/N17-1",
        "=O16/O17-1", "=P16/P17-1", "=Q16/Q17-1",
        "=R16/R17-1", "=S16/S17-1", "=T16/T17-1", "=U16/U17-1",
    ]
    write_range(sheet_id, "H16:U16", [api_this])
    write_range(sheet_id, "H17:U17", [api_prev])
    write_range(sheet_id, "H18:U18", [api_ratio])

    # 综合使用率（行21~23）
    comp_this  = [None, None, f"综合使用率（{sheet_title}）", "=K13*L13*M13*N13"]
    comp_prev  = [None, None, f"综合使用率（{prev_sheet}）",  "=K14*L14*M14*N14"]
    comp_ratio = [None, None, "环比",                          "=K21/K22-1"]
    write_range(sheet_id, "H21:K21", [comp_this])
    write_range(sheet_id, "H22:K22", [comp_prev])
    write_range(sheet_id, "H23:K23", [comp_ratio])

    print(f"  ✅ 周报 Sheet 内容写入完成")


def update_summary_sheet(sheet_title: str):
    """更新汇总 Sheet（JZpZsZ）引用指向新周 Sheet。"""
    p = sheet_title
    # Web端 4格
    write_range(SUMMARY_SHEET_ID, "C3:F3", [[
        f"='{p}'!D9",
        f"='{p}'!D10",
        f"='{p}'!D11",
        f"='{p}'!D13",
    ]])
    # API端 4格
    write_range(SUMMARY_SHEET_ID, "C5:F5", [[
        f"='{p}'!D24",
        f"='{p}'!D25",
        f"='{p}'!D26",
        f"='{p}'!D28",
    ]])
    print(f"  ✅ 汇总 Sheet（JZpZsZ）引用已更新为 '{p}'")


# ═══════════════════════════════════════════════════════════════
# 日报 Sheet 构建
# ═══════════════════════════════════════════════════════════════

def build_daily_sheet(sheet_id: str, today_data: dict, yesterday_data: dict,
                      today_label: str, yesterday_label: str, sql_doc_url: str = None):
    """
    写入完整的日报 Sheet 内容。
    today_data / yesterday_data: {'Web端': {...}, 'API端': {...}}
    sql_doc_url: SQL 记录文档链接，写入 N1 单元格
    """

    def _row(platform_data: dict) -> list:
        d = platform_data
        return [d['s1'], d['s2'], d['s3'], d['s4'], d['s8'], d['审核'], d['通过']]

    # 行1: 表头（K/L/M 列名以用户在飞书中修改的为准）
    header = [
        "客户建广类型", "时间",
        "一键美化点击率", "美观度模型过审率", "客户采纳率", "人审过审率",
        "被拒审需要美化的素材数", "美化中", "美化成功", "美化失败",
        "客户已确认采纳", "媒体已审核", "客户已确认的ai素材最终通过媒体人审",
    ]
    write_range(sheet_id, "A1:M1", [header])

    # N1: SQL 记录文档链接
    if sql_doc_url:
        write_range(sheet_id, "N1:N1", [["SQL记录"]])
        write_range(sheet_id, "N2:N2", [[sql_doc_url]])

    # Web端（行2~4）
    web_today     = ["Web端建广", f"昨天（{today_label}）",     "=1-G2/SUM(G2:K2)", "=(I2+K2)/SUM(I2:K2)", "=K2/(I2+K2)", "=M2/L2"] + _row(today_data['Web端'])
    web_yesterday = [None,        f"前天（{yesterday_label}）",  "=1-G3/SUM(G3:K3)", "=(I3+K3)/SUM(I3:K3)", "=K3/(I3+K3)", "=M3/L3"] + _row(yesterday_data['Web端'])
    web_ratio     = [None,        "环比",                        "=C2-C3",           "=D2-D3",              "=E2-E3",      "=F2-F3",
                     None, None, None, None, None, None, None]
    write_range(sheet_id, "A2:M2", [web_today])
    write_range(sheet_id, "A3:M3", [web_yesterday])
    write_range(sheet_id, "A4:M4", [web_ratio])

    # API端（行5~7）
    api_today     = ["API建广", f"昨天（{today_label}）",     "=1-G5/SUM(G5:K5)", "=(I5+K5)/SUM(I5:K5)", "=K5/(I5+K5)", "=M5/L5"] + _row(today_data['API端'])
    api_yesterday = [None,      f"前天（{yesterday_label}）",  "=1-G6/SUM(G6:K6)", "=(I6+K6)/SUM(I6:K6)", "=K6/(I6+K6)", "=M6/L6"] + _row(yesterday_data['API端'])
    api_ratio     = [None,      "环比",                        "=C5-C6",           "=D5-D6",              "=E5-E6",      "=F5-F6",
                     None, None, None, None, None, None, None]
    write_range(sheet_id, "A5:M5", [api_today])
    write_range(sheet_id, "A6:M6", [api_yesterday])
    write_range(sheet_id, "A7:M7", [api_ratio])

    print(f"  ✅ 日报 Sheet 内容写入完成")


# ═══════════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════════

def run_weekly(args):
    start = args.start_date
    end = args.end_date
    sheet_title = args.sheet_title
    prev_sheet = args.prev_sheet

    print(f"\n{'='*55}")
    print(f"周报模式: {sheet_title}  (上周: {prev_sheet})")
    print(f"查询范围: {start} ~ {end}")
    print(f"{'='*55}")

    print("\n[1/3] 从 DataWorks 查询数据...")
    data = fetch_platform_data(start, end)

    if args.dry_run:
        print("\n[dry-run] 数据查询完成，跳过飞书写入。")
        return

    print("\n[2/3] 新建飞书 Sheet...")
    sheet_id = add_sheet(sheet_title)

    print("\n[3/3] 写入 Sheet 内容...")
    build_weekly_sheet(sheet_id, data, sheet_title, prev_sheet)

    print(f"\n✅ 周报完成！Sheet: {sheet_title}（sheetId: {sheet_id}）")
    print(f"   飞书链接: https://mi.feishu.cn/wiki/YBnEwVhvHiJSEHkA3IecNTeUnUh?sheet={sheet_id}")


def run_daily(args):
    target = datetime.strptime(args.target_date, "%Y-%m-%d")
    prev = target - timedelta(days=1)
    sheet_title = args.sheet_title

    today_start = target.strftime("%Y-%m-%d")
    today_end = (target + timedelta(days=1)).strftime("%Y-%m-%d")
    prev_start = prev.strftime("%Y-%m-%d")
    prev_end = target.strftime("%Y-%m-%d")

    today_label = target.strftime("%-m.%-d")
    yesterday_label = prev.strftime("%-m.%-d")

    print(f"\n{'='*55}")
    print(f"日报模式: {sheet_title}")
    print(f"昨天（目标日）: {today_start}  前天: {prev_start}")
    print(f"{'='*55}")

    print("\n[1/3] 从 DataWorks 查询数据...")
    print(f"  >> 查昨天（{today_start}）数据")
    today_data = fetch_platform_data(today_start, today_end)
    print(f"  >> 查前天（{prev_start}）数据")
    yesterday_data = fetch_platform_data(prev_start, prev_end)

    if args.dry_run:
        print("\n[dry-run] 数据查询完成，跳过飞书写入。")
        return

    print("\n[2/3] 新建/复用飞书 Sheet...")
    if getattr(args, 'sheet_id', None):
        sheet_id = args.sheet_id
        print(f"  复用已有 Sheet: sheetId={sheet_id}")
    else:
        sheet_id = add_sheet(sheet_title)

    print("\n[2.5/3] 追加 SQL 到记录文档...")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    sheet_url = f"https://mi.feishu.cn/wiki/YBnEwVhvHiJSEHkA3IecNTeUnUh?sheet={sheet_id}"
    sql_record = f"""## 日报 {sheet_title} — {now_str}

**查询时间**: {now_str}
**数据周期**: 昨天 {today_start} / 前天 {prev_start}
**写入位置**: NP7Is2a6Th0p4dtfn4sctJBmnYg / Sheet: {sheet_title} (sheetId: {sheet_id})
**飞书链接**: {sheet_url}

### SQL A — 展示状态（昨天 {today_start}）
```sql{build_sql_show(today_start, today_end)}```

### SQL B — 审核状态（昨天 {today_start}）
```sql{build_sql_audit(today_start, today_end)}```

### SQL A — 展示状态（前天 {prev_start}）
```sql{build_sql_show(prev_start, prev_end)}```

### SQL B — 审核状态（前天 {prev_start}）
```sql{build_sql_audit(prev_start, prev_end)}```
"""
    sql_doc_url = append_sql_to_doc(sql_record)

    print("\n[3/3] 写入 Sheet 内容...")
    build_daily_sheet(sheet_id, today_data, yesterday_data, today_label, yesterday_label, sql_doc_url=sql_doc_url)

    print(f"\n✅ 日报完成！Sheet: {sheet_title}（sheetId: {sheet_id}）")
    print(f"   飞书链接: {sheet_url}")


def main():
    parser = argparse.ArgumentParser(description="飞书表格周报/日报自动生成")
    parser.add_argument("--mode", choices=["weekly", "daily"], required=True)
    parser.add_argument("--sheet-title", required=True, help="新 Sheet 的标题，如 '3.26-4.1' 或 '3.28'")
    parser.add_argument("--dry-run", action="store_true", help="只查数据，不写飞书")

    # 周报参数
    parser.add_argument("--prev-sheet", help="[weekly] 上周 Sheet 标题，用于环比引用")
    parser.add_argument("--start-date", help="[weekly] 开始日期 YYYY-MM-DD（含）")
    parser.add_argument("--end-date", help="[weekly] 结束日期 YYYY-MM-DD（不含）")

    # 日报参数
    parser.add_argument("--target-date", help="[daily] 目标日期 YYYY-MM-DD（作为'昨天'填入）")
    parser.add_argument("--sheet-id", help="[daily] 复用已有 Sheet ID，跳过新建（用于覆写修正）")

    args = parser.parse_args()

    if args.mode == "weekly":
        if not all([args.prev_sheet, args.start_date, args.end_date]):
            parser.error("weekly 模式需要 --prev-sheet, --start-date, --end-date")
        run_weekly(args)
    else:
        if not args.target_date:
            parser.error("daily 模式需要 --target-date")
        run_daily(args)


if __name__ == "__main__":
    main()
