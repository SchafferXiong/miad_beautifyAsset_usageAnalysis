#!/usr/bin/env python3
"""
by 周 × 代理 × 操作端（Web端/API端） 美化功能各指标
输出:
  reports/raw_data/task_agent_platform.csv      — 聚合指标（周×代理×平台）
  reports/raw_data/task_agent_grade.csv         — 人审等级分布（周×代理×平台×等级）
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from db_utils import query_to_df
import pandas as pd
from config import WEEKS as WEEK_DEFS, WEEK_LABELS


def make_sql_show(label: str, wstart: str, wend: str) -> str:
    return f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{wstart} 00:00:00'
      AND operation_time < '{wend} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    '{label}' AS week_period,
    b.corecompanyname,
    b.appid,
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    a.show_status,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time >= '{wstart} 00:00:00'
  AND a.create_time < '{wend} 00:00:00'
  AND createtime >= '{wstart} 00:00:00'
  AND createtime < '{wend} 00:00:00'
  AND deleted = 0
  AND show_status != 8
  AND b.appid < 1000000000000000000
  AND b.appid != 0
  AND appid NOT IN (1023)
GROUP BY 1, 2, 3, 4, 5
"""


def make_sql_audit(label: str, wstart: str, wend: str) -> str:
    return f"""
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{wstart} 00:00:00'
      AND operation_time < '{wend} 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    '{label}' AS week_period,
    b.corecompanyname,
    b.appid,
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端'
    END AS platform,
    a.final_audit_result,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time >= '{wstart} 00:00:00'
  AND a.create_time < '{wend} 00:00:00'
  AND createtime >= '{wstart} 00:00:00'
  AND createtime < '{wend} 00:00:00'
  AND show_status = 8
  AND b.appid < 1000000000000000000
  AND b.appid != 0
  AND appid NOT IN (1023)
GROUP BY 1, 2, 3, 4, 5
"""


def build_platform_csv(df_show: pd.DataFrame, df_audit: pd.DataFrame) -> pd.DataFrame:
    """按 周×代理×平台 汇总指标，返回 DataFrame，并保存 CSV。"""
    rows = []
    for wl in WEEK_LABELS:
        ws = df_show[df_show['week_period'] == wl]
        wa = df_audit[df_audit['week_period'] == wl]
        for platform in ['Web端', 'API端']:
            wsp = ws[ws['platform'] == platform]
            wap = wa[wa['platform'] == platform]

            combos_s = set(zip(wsp['corecompanyname'], wsp['appid'])) if len(wsp) else set()
            combos_a = set(zip(wap['corecompanyname'], wap['appid'])) if len(wap) else set()
            combos = combos_s | combos_a

            for (agent, appid) in combos:
                sg = wsp[(wsp['corecompanyname'] == agent) & (wsp['appid'] == appid)]
                sc = sg.set_index('show_status')['cnt'].to_dict() if len(sg) else {}

                ag = wap[(wap['corecompanyname'] == agent) & (wap['appid'] == appid)]
                ac = ag.set_index('final_audit_result')['cnt'].to_dict() if len(ag) else {}

                s1, s2, s3, s4 = int(sc.get(1, 0)), int(sc.get(2, 0)), int(sc.get(3, 0)), int(sc.get(4, 0))
                s8 = int(sum(ac.values()))
                rr_d = s8  # 人审素材总数
                # 通过人审：final_audit_result 非 11（拒审）且非 0（系统待处理）
                passed = int(sum(v for k, v in ac.items() if k not in (0, 11)))
                total = s1 + s2 + s3 + s4 + s8

                rows.append({
                    '周期': wl, '代理': agent, 'AppID': int(appid), '平台': platform, '总量': total,
                    '待美化': s1, '美化中': s2, '美化成功': s3, '美化失败': s4,
                    '已确认': s8, '已审核': rr_d, '通过人审': passed,
                })

    df = pd.DataFrame(rows)
    df = df.sort_values(['周期', '平台', '总量'], ascending=[True, True, False])
    return df


def build_grade_csv(df_audit: pd.DataFrame) -> pd.DataFrame:
    """按 周×代理×平台 汇总人审等级分布，返回 DataFrame，并保存 CSV。"""
    agg = (
        df_audit
        .groupby(['week_period', 'corecompanyname', 'platform', 'final_audit_result'])['cnt']
        .sum()
        .reset_index()
        .rename(columns={
            'week_period': '周期',
            'corecompanyname': '代理',
            'platform': '平台',
            'final_audit_result': '等级',
            'cnt': '数量',
        })
    )
    # 按代理×平台×等级汇总（跨 AppID）
    agg = agg.groupby(['周期', '代理', '平台', '等级'])['数量'].sum().reset_index()
    return agg


def main():
    print("=" * 60)
    print("按周 × 代理 × 操作端 美化使用分析（按周分批查询）")
    print("=" * 60)

    raw_dir = Path("reports/raw_data")
    raw_dir.mkdir(parents=True, exist_ok=True)

    all_show, all_audit = [], []

    for label, wstart, wend in WEEK_DEFS:
        print(f"\n[{label}] 展示状态 (show_status!=8)...")
        df_s = query_to_df(make_sql_show(label, wstart, wend))
        for c in ['show_status', 'cnt']:
            df_s[c] = pd.to_numeric(df_s[c], errors='coerce')
        print(f"  → {len(df_s)} 行")
        all_show.append(df_s)

        print(f"[{label}] 审核状态 (show_status=8)...")
        df_a = query_to_df(make_sql_audit(label, wstart, wend))
        for c in ['final_audit_result', 'cnt']:
            df_a[c] = pd.to_numeric(df_a[c], errors='coerce')
        print(f"  → {len(df_a)} 行")
        all_audit.append(df_a)

    df_show = pd.concat(all_show, ignore_index=True)
    df_audit = pd.concat(all_audit, ignore_index=True)
    df_show.to_csv(raw_dir / "task_agent_platform_show.csv", index=False)
    df_audit.to_csv(raw_dir / "task_agent_platform_audit.csv", index=False)

    print("\n汇总指标...")
    platform_df = build_platform_csv(df_show, df_audit)
    platform_df.to_csv(raw_dir / "task_agent_platform.csv", index=False)
    print(f"  → {len(platform_df)} 条（周×代理×平台），保存到 task_agent_platform.csv")

    print("\n人审等级分布...")
    grade_df = build_grade_csv(df_audit)
    grade_df.to_csv(raw_dir / "task_agent_grade.csv", index=False)
    print(f"  → {len(grade_df)} 条，保存到 task_agent_grade.csv")
    print("\n等级分布汇总:")
    print(grade_df.groupby('等级')['数量'].sum().sort_index())


if __name__ == "__main__":
    main()
