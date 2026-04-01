#!/usr/bin/env python3
"""Generate JSON data files for Feishu spreadsheet sheets."""
import json
import sys
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "claude"))
from load_metrics import load_weekly_metrics

raw_dir = Path(__file__).parent.parent / 'reports/raw_data'
df = pd.read_csv(raw_dir / 'task_agent_weekly.csv')
df['AppID'] = pd.to_numeric(df['AppID'], errors='coerce')

# Load app names
app_names = pd.read_csv(raw_dir / 'app_names.csv')
name_map = dict(zip(app_names['appid'].astype(int), app_names['appname']))
df['应用名称'] = df['AppID'].map(name_map).fillna('未知')

fp = lambda v: f'{v*100:.2f}%'
weeks, totals, web, api = load_weekly_metrics(raw_dir)

for label, data_dict in [("合计", totals), ("Web端", web), ("API端", api)]:
    for wl in weeks:
        d = data_dict[wl]
        sheet1.append([label, wl, d['cr'], d['mr'], d['ar'], d['rr'], d['total'], d['s2'], d['s3'], d['s4'], d['s8'], d['reviewed'], d['passed']])

with open('/tmp/sheet1_core.json', 'w') as f:
    json.dump(sheet1, f, ensure_ascii=False)
print(f'Sheet1: {len(sheet1)} rows')

# =========================
# Sheet 2: 代理×App 全量数据
# =========================
header2 = ["周期", "代理", "应用名称", "AppID", "总量", "待美化", "美化中", "美化成功", "美化失败", "已确认", "已审核", "通过人审", "美化点击率", "模型过审率", "客户采纳率", "人审过审率"]
sheet2 = [header2]
for _, r in df.sort_values(['周期', '总量'], ascending=[True, False]).iterrows():
    sheet2.append([
        r['周期'], r['代理'], r['应用名称'], int(r['AppID']), int(r['总量']),
        int(r['待美化']), int(r['美化中']), int(r['美化成功']), int(r['美化失败']),
        int(r['已确认']), int(r['已审核']), int(r['通过人审']),
        fp(r['美化点击率']), fp(r['模型过审率']), fp(r['客户采纳率']), fp(r['人审过审率'])
    ])

with open('/tmp/sheet2_agent_app.json', 'w') as f:
    json.dump(sheet2, f, ensure_ascii=False)
print(f'Sheet2: {len(sheet2)} rows')

# =========================
# Sheet 3: Top排行榜
# =========================
header3 = ["排行类型", "周期", "代理", "应用名称", "AppID", "总量", "美化点击率", "客户采纳率", "人审过审率", "已确认", "通过人审"]
sheet3 = [header3]

# Top 15 by volume per week
for wl in weeks:
    wr = df[df['周期']==wl].sort_values('总量', ascending=False).head(15)
    for _, r in wr.iterrows():
        sheet3.append([f"素材量Top15-{wl}", wl, r['代理'], r['应用名称'], int(r['AppID']), int(r['总量']), fp(r['美化点击率']), fp(r['客户采纳率']), fp(r['人审过审率']), int(r['已确认']), int(r['通过人审'])])

# Top 10 adoption rate
for _, r in df[df['总量']>=50].sort_values('客户采纳率', ascending=False).head(10).iterrows():
    sheet3.append(["采纳率Top10", r['周期'], r['代理'], r['应用名称'], int(r['AppID']), int(r['总量']), fp(r['美化点击率']), fp(r['客户采纳率']), fp(r['人审过审率']), int(r['已确认']), int(r['通过人审'])])

# Bottom 10 adoption rate
for _, r in df[(df['总量']>=50) & (df['美化成功']>0)].sort_values('客户采纳率', ascending=True).head(10).iterrows():
    sheet3.append(["采纳率最低10", r['周期'], r['代理'], r['应用名称'], int(r['AppID']), int(r['总量']), fp(r['美化点击率']), fp(r['客户采纳率']), fp(r['人审过审率']), int(r['已确认']), int(r['通过人审'])])

# Top 10 click rate
for _, r in df[df['总量']>=50].sort_values('美化点击率', ascending=False).head(10).iterrows():
    sheet3.append(["点击率Top10", r['周期'], r['代理'], r['应用名称'], int(r['AppID']), int(r['总量']), fp(r['美化点击率']), fp(r['客户采纳率']), fp(r['人审过审率']), int(r['已确认']), int(r['通过人审'])])

with open('/tmp/sheet3_rankings.json', 'w') as f:
    json.dump(sheet3, f, ensure_ascii=False)
print(f'Sheet3: {len(sheet3)} rows')

print('\n✅ 所有JSON数据文件已生成')
