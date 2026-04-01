#!/usr/bin/env python3
"""
Task: by周 × 代理 × App 的美化功能各指标
两个 SQL: show_status!=8 (含deleted=0) + show_status=8 (不含deleted=0)
"""
import os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from db_utils import query_to_df
import pandas as pd
from config import START_DATE, END_DATE, week_case_sql, WEEK_LABELS

WEEKS = week_case_sql()

SQL_SHOW = f"""
SELECT
    {WEEKS} AS week_period,
    b.corecompanyname,
    b.appid,
    a.show_status,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND deleted = 0
  AND show_status != 8
  AND b.appid < 1000000000000000000
  AND b.appid != 0
  AND appid NOT IN (1023)
GROUP BY 1, 2, 3, 4
"""

SQL_AUDIT = f"""
SELECT
    {WEEKS} AS week_period,
    b.corecompanyname,
    b.appid,
    a.show_status,
    a.final_audit_result,
    COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '{END_DATE} 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '{END_DATE} 00:00:00'
  AND show_status = 8
  AND b.appid < 1000000000000000000
  AND b.appid != 0
  AND appid NOT IN (1023)
GROUP BY 1, 2, 3, 4, 5
"""

def main():
    print("=" * 60)
    print("按周 × 代理 × App 美化使用分析")
    print("=" * 60)

    print("\n[1/2] 展示状态 (show_status!=8, deleted=0)...")
    df_show = query_to_df(SQL_SHOW)
    print(f"  → {len(df_show)} 行")

    print("\n[2/2] 审核状态 (show_status=8, 不含deleted=0)...")
    df_audit = query_to_df(SQL_AUDIT)
    print(f"  → {len(df_audit)} 行")

    # Save raw
    raw_dir = Path("reports/raw_data")
    raw_dir.mkdir(parents=True, exist_ok=True)
    df_show.to_csv(raw_dir / "task_agent_show.csv", index=False)
    df_audit.to_csv(raw_dir / "task_agent_audit.csv", index=False)

    # Ensure numeric
    for df in [df_show, df_audit]:
        for c in ['show_status', 'cnt']:
            if c in df.columns:
                df[c] = pd.to_numeric(df[c], errors='coerce')
        if 'final_audit_result' in df.columns:
            df['final_audit_result'] = pd.to_numeric(df['final_audit_result'], errors='coerce')

    weeks = WEEK_LABELS
    fp = lambda v: f'{v*100:.2f}%'

    rows = []
    for wl in weeks:
        ws = df_show[df_show['week_period'] == wl]
        wa = df_audit[df_audit['week_period'] == wl]

        # Get all agent×app combos
        combos_s = set()
        if len(ws):
            for _, r in ws.iterrows():
                combos_s.add((r['corecompanyname'], r['appid']))
        combos_a = set()
        if len(wa):
            for _, r in wa.iterrows():
                combos_a.add((r['corecompanyname'], r['appid']))
        combos = combos_s | combos_a

        for (agent, appid) in combos:
            sg = ws[(ws['corecompanyname'] == agent) & (ws['appid'] == appid)]
            sc = sg.set_index('show_status')['cnt'].to_dict() if len(sg) else {}

            ag = wa[(wa['corecompanyname'] == agent) & (wa['appid'] == appid)]
            ac = ag.set_index('final_audit_result')['cnt'].to_dict() if len(ag) else {}

            s1, s2, s3, s4 = int(sc.get(1, 0)), int(sc.get(2, 0)), int(sc.get(3, 0)), int(sc.get(4, 0))
            s8 = int(sum(ac.values()))
            fa1, fa2, fa3, fa11 = int(ac.get(1, 0)), int(ac.get(2, 0)), int(ac.get(3, 0)), int(ac.get(11, 0))
            total = s1 + s2 + s3 + s4 + s8

            cr = (s2+s3+s4+s8)/total if total else 0
            mr = (s3+s8)/(s3+s4+s8) if (s3+s4+s8) else 0
            ar = s8/(s3+s8) if (s3+s8) else 0
            rr_d = fa1+fa2+fa3+fa11
            rr = (fa1+fa2+fa3)/rr_d if rr_d else 0

            rows.append({
                '周期': wl, '代理': agent, 'AppID': int(appid), '总量': total,
                '待美化': s1, '美化中': s2, '美化成功': s3, '美化失败': s4,
                '已确认': s8, '已审核': rr_d, '通过人审': fa1+fa2+fa3,
                '美化点击率': cr, '模型过审率': mr, '客户采纳率': ar, '人审过审率': rr,
            })

    result = pd.DataFrame(rows)
    result = result.sort_values(['周期', '总量'], ascending=[True, False])
    result.to_csv(raw_dir / "task_agent_weekly.csv", index=False)

    print(f"\n✅ 共 {len(result)} 条 代理×App 记录")
    print(f"   保存到 reports/raw_data/task_agent_weekly.csv")

    # Print summary stats
    for wl in weeks:
        wr = result[result['周期'] == wl]
        print(f"\n{'='*50}")
        print(f"{wl}: 共 {len(wr)} 个 代理×App 组合")
        print(f"  总素材量 Top 5:")
        top5 = wr.nlargest(5, '总量')
        for _, r in top5.iterrows():
            print(f"    {r['代理']} | AppID={int(r['AppID'])} | 总量={int(r['总量'])} | 点击率={fp(r['美化点击率'])} | 采纳率={fp(r['客户采纳率'])}")

if __name__ == "__main__":
    main()
