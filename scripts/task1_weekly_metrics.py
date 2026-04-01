#!/usr/bin/env python3
"""
Task 1: 按周期（每7天）的综合使用率子指标统计
- 区分 Web 端 / API 端 / 合计
- 严格遵循参考 SQL 模式：
  * show_status != 8 的查询加 deleted=0
  * show_status = 8 的查询不加 deleted=0
  * 加 createtime 过滤条件（miui_ad_info 表）
  * 使用 display_type 字段名
- 合并为少量 SQL 减少查询次数
"""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from db_utils import query_to_df
import pandas as pd
from config import START_DATE, END_DATE, week_case_sql, WEEK_LABELS

# ============================================================
# Configuration（日期配置统一在 scripts/config.py 维护）
# ============================================================
WEEK_CASE = week_case_sql()

COMMON_FILTERS = """
    AND b.appid < 1000000000000000000
    AND b.appid != 0
    AND appid NOT IN (1023)
"""

# ============================================================
# SQL 1: 展示状态（合计，show_status != 8，含 deleted=0）
# ============================================================
SQL_SHOW_TOTAL = f"""
SELECT
    {WEEK_CASE} AS week_period,
    show_status,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND deleted = 0
  AND show_status != 8
  {COMMON_FILTERS}
GROUP BY 1, 2
"""

# ============================================================
# SQL 2: 审核状态（合计，show_status = 8，不加 deleted=0）
# ============================================================
SQL_AUDIT_TOTAL = f"""
SELECT
    {WEEK_CASE} AS week_period,
    show_status,
    final_audit_result,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND show_status = 8
  {COMMON_FILTERS}
GROUP BY 1, 2, 3
"""

# ============================================================
# SQL 3: 展示状态（分端，show_status != 8，含 deleted=0）
# ============================================================
SQL_SHOW_PLATFORM = f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{START_DATE} 00:00:00'
      AND operation_time < '{END_DATE} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    {WEEK_CASE} AS week_period,
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    show_status,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND deleted = 0
  AND show_status != 8
  {COMMON_FILTERS}
GROUP BY 1, 2, 3
"""

# ============================================================
# SQL 4: 审核状态（分端，show_status = 8，不加 deleted=0）
# ============================================================
SQL_AUDIT_PLATFORM = f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{START_DATE} 00:00:00'
      AND operation_time < '{END_DATE} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    {WEEK_CASE} AS week_period,
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    show_status,
    final_audit_result,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND show_status = 8
  {COMMON_FILTERS}
GROUP BY 1, 2, 3, 4
"""


def compute_metrics_from_data(show_counts, audit_counts):
    """
    Given show_status counts (dict) and final_audit_result counts (dict),
    compute all metrics.
    """
    s1 = show_counts.get(1, 0)
    s2 = show_counts.get(2, 0)
    s3 = show_counts.get(3, 0)
    s4 = show_counts.get(4, 0)
    # s8 comes from audit query total
    s8 = sum(audit_counts.values())

    fa1 = audit_counts.get(1, 0)
    fa2 = audit_counts.get(2, 0)
    fa3 = audit_counts.get(3, 0)
    fa11 = audit_counts.get(11, 0)

    click_num = s2 + s3 + s4 + s8
    click_den = s1 + s2 + s3 + s4 + s8
    click_rate = click_num / click_den if click_den > 0 else 0

    model_num = s3 + s8
    model_den = s3 + s4 + s8
    model_rate = model_num / model_den if model_den > 0 else 0

    adopt_num = s8  # fa1+fa2+fa3+fa11 = total s8
    adopt_den = s3 + s8
    adopt_rate = adopt_num / adopt_den if adopt_den > 0 else 0

    review_num = fa1 + fa2 + fa3
    review_den = fa1 + fa2 + fa3 + fa11
    review_rate = review_num / review_den if review_den > 0 else 0

    overall = click_rate * model_rate * adopt_rate * review_rate

    return {
        "总量": click_den,
        "待美化(1)": s1, "美化中(2)": s2, "美化成功(3)": s3,
        "美化失败(4)": s4, "进入人审(8)": s8,
        "L1通过": fa1, "L2通过": fa2, "L3-1通过": fa3, "渣素材(11)": fa11,
        "美化点击率": click_rate, "点击_分子": click_num, "点击_分母": click_den,
        "模型过审率": model_rate, "模型_分子": model_num, "模型_分母": model_den,
        "客户采纳率": adopt_rate, "采纳_分子": adopt_num, "采纳_分母": adopt_den,
        "人审通过率": review_rate, "人审_分子": review_num, "人审_分母": review_den,
        "综合使用率": overall,
    }


def format_pct(val):
    return f"{val * 100:.2f}%"


def generate_report(total_results, platform_results, raw_data):
    lines = []
    lines.append("# AI 素材美化功能 —— 按周期综合使用率报告")
    lines.append(f"\n> 统计周期：{START_DATE} ~ 2026-03-25，每 7 天一个周期")
    lines.append(f"> 生成时间：{pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}")
    lines.append("> ⚠️ 严格遵循参考 SQL 模式：分 show_status=8(不含deleted=0) / !=8(含deleted=0) 两类查询")
    lines.append("> 含 createtime 过滤条件 + display_type 字段\n")

    # Section 1: 合计
    lines.append("## 一、合计（不区分端）\n")
    lines.append("### 1.1 核心指标\n")
    lines.append("| 周期 | 美化点击率 | 模型过审率 | 客户采纳率 | 人审通过率 | 综合使用率 |")
    lines.append("|------|----------|----------|----------|----------|----------|")
    for week_label, m in total_results.items():
        lines.append(f"| {week_label} | {format_pct(m['美化点击率'])} | {format_pct(m['模型过审率'])} | {format_pct(m['客户采纳率'])} | {format_pct(m['人审通过率'])} | {format_pct(m['综合使用率'])} |")

    lines.append("\n### 1.2 指标公式\n")
    lines.append("| 指标 | 公式 |")
    lines.append("|------|------|")
    lines.append("| 美化点击率 | 分子: show_status∈{2,3,4,8} / 分母: show_status∈{1,2,3,4,8} |")
    lines.append("| 模型过审率 | 分子: show_status∈{3,8} / 分母: show_status∈{3,4,8} |")
    lines.append("| 客户采纳率 | 分子: show_status=8 / 分母: show_status∈{3,8} |")
    lines.append("| 人审通过率 | 分子: final_audit_result∈{1,2,3} / 分母: final_audit_result∈{1,2,3,11} |")
    lines.append("| 综合使用率 | 美化点击率 × 模型过审率 × 客户采纳率 × 人审通过率 |")

    lines.append("\n### 1.3 分子/分母明细\n")
    lines.append("| 周期 | 点击率 | 模型过审率 | 客户采纳率 | 人审通过率 |")
    lines.append("|------|--------|----------|----------|----------|")
    for wl, m in total_results.items():
        lines.append(f"| {wl} | {int(m['点击_分子'])}/{int(m['点击_分母'])} | {int(m['模型_分子'])}/{int(m['模型_分母'])} | {int(m['采纳_分子'])}/{int(m['采纳_分母'])} | {int(m['人审_分子'])}/{int(m['人审_分母'])} |")

    lines.append("\n### 1.4 show_status 分布（deleted=0, show_status!=8 的查询）\n")
    lines.append("| 周期 | 总量 | 待美化(1) | 美化中(2) | 美化成功(3) | 美化失败(4) | 进入人审(8) |")
    lines.append("|------|------|----------|----------|-----------|-----------|-----------|")
    for wl, m in total_results.items():
        lines.append(f"| {wl} | {int(m['总量'])} | {int(m['待美化(1)'])} | {int(m['美化中(2)'])} | {int(m['美化成功(3)'])} | {int(m['美化失败(4)'])} | {int(m['进入人审(8)'])} |")

    lines.append("\n### 1.5 人审结果分布（show_status=8, 不含deleted=0）\n")
    lines.append("| 周期 | 进入人审 | L1通过 | L2通过 | L3-1通过 | 渣素材(11) | 人审通过率 |")
    lines.append("|------|--------|--------|--------|---------|----------|----------|")
    for wl, m in total_results.items():
        lines.append(f"| {wl} | {int(m['进入人审(8)'])} | {int(m['L1通过'])} | {int(m['L2通过'])} | {int(m['L3-1通过'])} | {int(m['渣素材(11)'])} | {format_pct(m['人审通过率'])} |")

    # Section 2: 分端
    if platform_results:
        lines.append("\n## 二、分端统计\n")
        for plat in ["Web端", "API端"]:
            pr = {k: v for k, v in platform_results.items() if k[1] == plat}
            if not pr:
                continue
            lines.append(f"\n### {plat}\n")
            lines.append("| 周期 | 美化点击率 | 模型过审率 | 客户采纳率 | 人审通过率 | 综合使用率 | 总量 | 分子/分母明细 |")
            lines.append("|------|----------|----------|----------|----------|----------|------|------------|")
            for (wl, _), m in pr.items():
                detail = (
                    f"点击{int(m['点击_分子'])}/{int(m['点击_分母'])} "
                    f"模型{int(m['模型_分子'])}/{int(m['模型_分母'])} "
                    f"采纳{int(m['采纳_分子'])}/{int(m['采纳_分母'])} "
                    f"人审{int(m['人审_分子'])}/{int(m['人审_分母'])}"
                )
                lines.append(f"| {wl} | {format_pct(m['美化点击率'])} | {format_pct(m['模型过审率'])} | {format_pct(m['客户采纳率'])} | {format_pct(m['人审通过率'])} | {format_pct(m['综合使用率'])} | {int(m['总量'])} | {detail} |")

            # Also show audit details for this platform
            lines.append(f"\n**{plat} 人审结果:**\n")
            lines.append("| 周期 | 进入人审 | L1通过 | L2通过 | L3-1通过 | 渣素材(11) | 人审通过率 |")
            lines.append("|------|--------|--------|--------|---------|----------|----------|")
            for (wl, _), m in pr.items():
                lines.append(f"| {wl} | {int(m['进入人审(8)'])} | {int(m['L1通过'])} | {int(m['L2通过'])} | {int(m['L3-1通过'])} | {int(m['渣素材(11)'])} | {format_pct(m['人审通过率'])} |")

    # Section 3: Insights
    weeks = list(total_results.keys())
    if len(weeks) >= 2:
        lines.append("\n## 三、数据洞察\n")
        for i in range(1, len(weeks)):
            prev_m = total_results[weeks[i-1]]
            curr_m = total_results[weeks[i]]
            lines.append(f"### {weeks[i-1]} → {weeks[i]}\n")
            for metric in ["美化点击率", "模型过审率", "客户采纳率", "人审通过率", "综合使用率"]:
                d = (curr_m[metric] - prev_m[metric]) * 100
                icon = "📈" if d > 0 else "📉" if d < 0 else "➡️"
                lines.append(f"- **{metric}**: {format_pct(prev_m[metric])} → {format_pct(curr_m[metric])}（{icon} {abs(d):.2f}pp）")
            vol_pct = (curr_m['总量'] - prev_m['总量']) / prev_m['总量'] * 100 if prev_m['总量'] > 0 else 0
            lines.append(f"- **总素材数**: {int(prev_m['总量'])} → {int(curr_m['总量'])}（{'增长' if vol_pct > 0 else '减少'} {abs(vol_pct):.1f}%）\n")

    if total_results:
        latest = list(total_results.values())[-1]
        lines.append("### 关键发现\n")
        mm = {"美化点击率": latest["美化点击率"], "模型过审率": latest["模型过审率"],
              "客户采纳率": latest["客户采纳率"], "人审通过率": latest["人审通过率"]}
        bn = min(mm, key=mm.get)
        lines.append(f"1. 最新周期综合使用率: **{format_pct(latest['综合使用率'])}**")
        lines.append(f"2. 最大瓶颈: **{bn}** ({format_pct(mm[bn])})")
        if latest['人审_分母'] > 0:
            rr = latest['渣素材(11)'] / latest['人审_分母'] * 100
            lines.append(f"3. 渣素材拒审率: **{rr:.1f}%** ({int(latest['渣素材(11)'])}条/{int(latest['人审_分母'])}条)")

    # Appendix
    lines.append("\n\n---\n\n## 附录：原始 SQL 及查询结果\n")
    for label, sql_str, df in raw_data:
        lines.append(f"\n### {label}\n")
        lines.append(f"```sql\n{sql_str.strip()}\n```\n")
        lines.append(f"共 {len(df)} 行：\n")
        if len(df) > 0:
            lines.append(df.to_markdown(index=False))
        else:
            lines.append("*empty*")
        lines.append("")

    return "\n".join(lines)


def main():
    print("=" * 60)
    print("Task 1: 按周期综合使用率（参考 SQL 模式，4 个查询）")
    print("=" * 60)

    reports_dir = Path(__file__).parent.parent / "reports"
    reports_dir.mkdir(exist_ok=True)
    raw_dir = reports_dir / "raw_data"
    raw_dir.mkdir(exist_ok=True)

    raw_data = []

    # ---- Query 1: 展示状态 合计 ----
    print("\n[1/4] 展示状态 合计 (show_status!=8, deleted=0)...")
    df_show_total = query_to_df(SQL_SHOW_TOTAL)
    print(f"  → {len(df_show_total)} 行")
    df_show_total.to_csv(raw_dir / "task1_show_total.csv", index=False, encoding="utf-8-sig")
    raw_data.append(("展示状态 合计 (show_status!=8, deleted=0)", SQL_SHOW_TOTAL, df_show_total))

    # ---- Query 2: 审核状态 合计 ----
    print("\n[2/4] 审核状态 合计 (show_status=8, 不含deleted=0)...")
    df_audit_total = query_to_df(SQL_AUDIT_TOTAL)
    print(f"  → {len(df_audit_total)} 行")
    df_audit_total.to_csv(raw_dir / "task1_audit_total.csv", index=False, encoding="utf-8-sig")
    raw_data.append(("审核状态 合计 (show_status=8, 不含deleted=0)", SQL_AUDIT_TOTAL, df_audit_total))

    # ---- Query 3: 展示状态 分端 ----
    print("\n[3/4] 展示状态 分端 (show_status!=8, deleted=0)...")
    df_show_plat = query_to_df(SQL_SHOW_PLATFORM)
    print(f"  → {len(df_show_plat)} 行")
    df_show_plat.to_csv(raw_dir / "task1_show_platform.csv", index=False, encoding="utf-8-sig")
    raw_data.append(("展示状态 分端 (show_status!=8, deleted=0)", SQL_SHOW_PLATFORM, df_show_plat))

    # ---- Query 4: 审核状态 分端 ----
    print("\n[4/4] 审核状态 分端 (show_status=8, 不含deleted=0)...")
    df_audit_plat = query_to_df(SQL_AUDIT_PLATFORM)
    print(f"  → {len(df_audit_plat)} 行")
    df_audit_plat.to_csv(raw_dir / "task1_audit_platform.csv", index=False, encoding="utf-8-sig")
    raw_data.append(("审核状态 分端 (show_status=8, 不含deleted=0)", SQL_AUDIT_PLATFORM, df_audit_plat))

    # ---- Convert types ----
    for df in [df_show_total, df_audit_total, df_show_plat, df_audit_plat]:
        for col in df.columns:
            if col in ("show_status", "final_audit_result", "cnt"):
                df[col] = pd.to_numeric(df[col], errors="coerce")

    # ---- Compute total metrics (per week) ----
    total_results = {}
    week_labels = WEEK_LABELS
    for wl in week_labels:
        show_df = df_show_total[df_show_total["week_period"] == wl]
        show_counts = show_df.set_index("show_status")["cnt"].to_dict() if len(show_df) > 0 else {}

        audit_df = df_audit_total[df_audit_total["week_period"] == wl]
        audit_counts = audit_df.set_index("final_audit_result")["cnt"].to_dict() if len(audit_df) > 0 else {}

        total_results[wl] = compute_metrics_from_data(show_counts, audit_counts)

    # ---- Compute platform metrics (per week × platform) ----
    platform_results = {}
    for wl in week_labels:
        for plat in ["Web端", "API端"]:
            show_df = df_show_plat[(df_show_plat["week_period"] == wl) & (df_show_plat["platform"] == plat)]
            show_counts = show_df.set_index("show_status")["cnt"].to_dict() if len(show_df) > 0 else {}

            audit_df = df_audit_plat[(df_audit_plat["week_period"] == wl) & (df_audit_plat["platform"] == plat)]
            audit_counts = audit_df.set_index("final_audit_result")["cnt"].to_dict() if len(audit_df) > 0 else {}

            platform_results[(wl, plat)] = compute_metrics_from_data(show_counts, audit_counts)

    # ---- Generate report ----
    report = generate_report(total_results, platform_results, raw_data)

    report_path = reports_dir / "weekly_metrics_report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"\n✅ 报告已保存到: {report_path}")
    print("\n" + report)


if __name__ == "__main__":
    main()
