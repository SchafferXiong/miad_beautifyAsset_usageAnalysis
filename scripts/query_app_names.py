#!/usr/bin/env python3
"""Query dim_app_info_txt for appid->appname mapping, then regenerate feishu content."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from db_utils import query_to_df
import pandas as pd

raw_dir = Path(__file__).parent.parent / 'reports/raw_data'
df = pd.read_csv(raw_dir / 'task_agent_weekly.csv')
df['AppID'] = pd.to_numeric(df['AppID'], errors='coerce')

# Get top appids
top_by_vol = df.sort_values('总量', ascending=False).head(60)['AppID'].unique()
top_by_adopt = df[df['总量']>=50].sort_values('客户采纳率', ascending=False).head(20)['AppID'].unique()
top_by_click = df[df['总量']>=50].sort_values('美化点击率', ascending=False).head(20)['AppID'].unique()
low_adopt = df[(df['总量']>=50) & (df['美化成功']>0)].sort_values('客户采纳率', ascending=True).head(20)['AppID'].unique()
all_top = set()
for arr in [top_by_vol, top_by_adopt, top_by_click, low_adopt]:
    for a in arr:
        all_top.add(int(a))
appids_str = ','.join([str(a) for a in all_top])
print(f'Querying {len(all_top)} appids from dim_app_info_txt...')

sql = f"SELECT DISTINCT appid, appname FROM hive_zjyprc_hadoop.miuiads.dim_app_info_txt WHERE appid IN ({appids_str})"
app_df = query_to_df(sql)

# Build name map
name_map = {}
for _, r in app_df.iterrows():
    if pd.notna(r['appid']):
        name_map[int(r['appid'])] = str(r['appname']) if pd.notna(r['appname']) else '未知'

print(f'Mapped {len(name_map)} app names')
pd.DataFrame(list(name_map.items()), columns=['appid','appname']).to_csv(raw_dir / 'app_names.csv', index=False)

for aid in [1363, 666593, 431355, 1565271, 98, 329, 691523, 51733]:
    print(f'  AppID={aid} -> {name_map.get(aid, "未找到")}')

# Apply to df
df['应用名称'] = df['AppID'].map(name_map).fillna('未知')

fp = lambda v: f'{v*100:.2f}%'
weeks = ['W1(03.05-03.11)', 'W2(03.12-03.18)', 'W3(03.19-03.25)']

lines = []
lines.append('---')
lines.append('')
lines.append('## 代理 × App 每周使用分析')
lines.append('')
lines.append('<callout emoji="memo" background-color="pale-gray">')
lines.append('')
lines.append(f'共 {len(df)} 个 代理×App 组合（W1: {len(df[df["周期"]==weeks[0]])}, W2: {len(df[df["周期"]==weeks[1]])}, W3: {len(df[df["周期"]==weeks[2]])}）')
lines.append('')
lines.append('</callout>')
lines.append('')

for wl in weeks:
    wr = df[df['周期']==wl].sort_values('总量', ascending=False).head(15)
    lines.append(f'### {wl} 素材量 Top 15')
    lines.append('')
    lines.append('| 排名 | 代理 | 应用名称 | AppID | 总量 | 待美化 | 美化点击率 | 模型过审率 | 客户采纳率 | 人审过审率 | 已确认 | 通过人审 |')
    lines.append('|------|------|---------|-------|------|--------|----------|----------|----------|----------|--------|---------|')
    for i, (_, r) in enumerate(wr.iterrows(), 1):
        lines.append(f'| {i} | {r["代理"]} | {r["应用名称"]} | {int(r["AppID"])} | {int(r["总量"])} | {int(r["待美化"])} | {fp(r["美化点击率"])} | {fp(r["模型过审率"])} | {fp(r["客户采纳率"])} | {fp(r["人审过审率"])} | {int(r["已确认"])} | {int(r["通过人审"])} |')
    lines.append('')

lines.append('### 客户采纳率 Top 10（总量>=50）')
lines.append('')
lines.append('| 代理 | 应用名称 | AppID | 周期 | 总量 | 客户采纳率 | 美化点击率 | 已确认 | 通过人审 |')
lines.append('|------|---------|-------|------|------|----------|----------|--------|---------|')
for _, r in df[df['总量']>=50].sort_values('客户采纳率', ascending=False).head(10).iterrows():
    lines.append(f'| {r["代理"]} | {r["应用名称"]} | {int(r["AppID"])} | {r["周期"]} | {int(r["总量"])} | {fp(r["客户采纳率"])} | {fp(r["美化点击率"])} | {int(r["已确认"])} | {int(r["通过人审"])} |')
lines.append('')

lines.append('### 客户采纳率最低（总量>=50 且有美化成功）')
lines.append('')
lines.append('| 代理 | 应用名称 | AppID | 周期 | 总量 | 客户采纳率 | 美化点击率 | 美化成功 | 已确认 |')
lines.append('|------|---------|-------|------|------|----------|----------|---------|--------|')
for _, r in df[(df['总量']>=50) & (df['美化成功']>0)].sort_values('客户采纳率', ascending=True).head(10).iterrows():
    lines.append(f'| {r["代理"]} | {r["应用名称"]} | {int(r["AppID"])} | {r["周期"]} | {int(r["总量"])} | {fp(r["客户采纳率"])} | {fp(r["美化点击率"])} | {int(r["美化成功"])} | {int(r["已确认"])} |')
lines.append('')

lines.append('### 美化点击率 Top 10（总量>=50）')
lines.append('')
lines.append('| 代理 | 应用名称 | AppID | 周期 | 总量 | 美化点击率 | 客户采纳率 | 待美化 |')
lines.append('|------|---------|-------|------|------|----------|----------|--------|')
for _, r in df[df['总量']>=50].sort_values('美化点击率', ascending=False).head(10).iterrows():
    lines.append(f'| {r["代理"]} | {r["应用名称"]} | {int(r["AppID"])} | {r["周期"]} | {int(r["总量"])} | {fp(r["美化点击率"])} | {fp(r["客户采纳率"])} | {int(r["待美化"])} |')

content = '\n'.join(lines)
Path('/tmp/feishu_agent_v2.md').write_text(content, encoding='utf-8')
print(f'\n✅ 已生成 feishu 内容（{len(lines)} 行），含应用名称')
