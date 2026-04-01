#!/usr/bin/env python3
"""
publish_agent_sheet.py — 创建「统计-拒审渣分代理使用情况（by操作端）」飞书表格
- 按周建 Sheet（W1/W2/W3），写各代理×操作端明细 + 素材等级分布 + SQL链接
- 建汇总 Sheet，按代理×操作端×周展示4指标+环比，按待美化倒序
"""
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

# ── 路径 ─────────────────────────────────────────────────
_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(_root / "scripts"))

SQL_DOC_TOKEN = "VIFHd4AeZo3p97xiv6XcERADnXf"
SQL_DOC_URL   = "https://feishu.cn/wiki/CMHfw0eShiAMOmkydkUctkh6nje"

WEEK_LABELS = ["W1(03.05-03.11)", "W2(03.12-03.18)", "W3(03.19-03.25)"]
EXCLUDE_AGENTS = {"玩咖欢聚信息技术（北京）有限公司（返货）",
                  "武汉泰舸网络科技有限公司（返货）",
                  "EMI-核代测试账号-PM专用",
                  "小米广告平台（服务商）测试账号"}

PLATFORMS = ["Web端", "API端"]

# 素材等级：final_audit_result 取值 → 展示标签（L1/L2/L3 为通过，拒审为 11）
GRADE_LABELS = {0: "待定", 1: "L1", 2: "L2", 3: "L3", 11: "拒审"}
GRADE_COLS   = [1, 2, 3, 11]   # 0(待定) 数量极少且无业务含义，不展示


# ═══════════════════════════════════════════════════════
# 飞书工具
# ═══════════════════════════════════════════════════════

def feishu(args: list) -> str:
    cmd = ["feishu"] + args
    print(f"  $ {' '.join(str(a) for a in cmd)}")
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"feishu 失败:\n{r.stderr}")
    return r.stdout.strip()


def create_spreadsheet(title: str) -> str:
    out = feishu(["sheet", "create", title])
    data = json.loads(out)
    token = data.get("spreadsheetToken") or data.get("token")
    if not token:
        raise RuntimeError(f"create 返回中找不到 token: {out}")
    print(f"  新建电子表格: {title} / token={token}")
    return token


def add_sheet(token: str, title: str) -> str:
    out = feishu(["sheet", "add-sheet", token, "--title", title])
    data = json.loads(out)
    sheet_id = data.get("sheetId") or data.get("sheet_id")
    if not sheet_id:
        raise RuntimeError(f"add-sheet 返回中找不到 sheetId: {out}")
    print(f"  新建 Sheet: {title} / sheetId={sheet_id}")
    return sheet_id


def write_range(token: str, sheet_id: str, cell_range: str, values: list):
    def _cell(v):
        if isinstance(v, str) and v.startswith("="):
            return {"type": "formula", "text": v}
        return v
    converted = [[_cell(v) for v in row] for row in values]
    vals_json = json.dumps(converted, ensure_ascii=False)
    feishu(["sheet", "write", token, f"{sheet_id}!{cell_range}", "--values", vals_json])


def append_sql_doc(content: str) -> str:
    feishu(["docx", "append", SQL_DOC_TOKEN, "-c", content])
    print(f"  ✅ SQL 已追加到记录文档")
    return SQL_DOC_URL


def col_letter(n: int) -> str:
    """0-based index → Excel列字母 (0=A, 25=Z, 26=AA...)"""
    result = ""
    n += 1
    while n:
        n, r = divmod(n - 1, 26)
        result = chr(65 + r) + result
    return result


# ═══════════════════════════════════════════════════════
# 数据处理
# ═══════════════════════════════════════════════════════

def load_data() -> pd.DataFrame:
    csv = _root / "reports" / "raw_data" / "task_agent_platform.csv"
    df = pd.read_csv(csv)
    df = df[~df["代理"].isin(EXCLUDE_AGENTS)]
    agg = df.groupby(["周期", "代理", "平台"]).agg(
        总量    =("总量",    "sum"),
        待美化  =("待美化",  "sum"),
        美化中  =("美化中",  "sum"),
        美化成功=("美化成功","sum"),
        美化失败=("美化失败","sum"),
        已确认  =("已确认",  "sum"),
        已审核  =("已审核",  "sum"),
        通过人审=("通过人审","sum"),
    ).reset_index()
    return agg


def load_grade_data() -> pd.DataFrame:
    csv = _root / "reports" / "raw_data" / "task_agent_grade.csv"
    df = pd.read_csv(csv)
    df = df[~df["代理"].isin(EXCLUDE_AGENTS)]
    agg = df.groupby(["周期", "代理", "平台", "等级"])["数量"].sum().reset_index()
    return agg


# ═══════════════════════════════════════════════════════
# 写周 Sheet
# ═══════════════════════════════════════════════════════

def build_week_sheet(token: str, week_label: str, week_df: pd.DataFrame,
                     grade_df: pd.DataFrame, sql_doc_url: str):
    sheet_id = add_sheet(token, week_label)

    # 列顺序：A=代理 B=平台
    #   比率指标：C=美化点击率 D=模型过审率 E=客户采纳率 F=人审过审率
    #   明细数据：G=总量 H=待美化 I=美化中 J=美化成功 K=美化失败
    #             L=已确认 M=已审核 N=通过人审
    #   等级分布：O=L1 P=L2 Q=L3 R=拒审
    #   SQL：S=SQL记录
    header = [
        "代理", "平台",
        "美化点击率", "模型过审率", "客户采纳率", "人审过审率",
        "总量", "待美化", "美化中", "美化成功", "美化失败",
        "已确认", "已审核", "通过人审",
        "L1", "L2", "L3", "拒审",
        "SQL记录",
    ]
    last_col = col_letter(len(header) - 1)
    write_range(token, sheet_id, f"A1:{last_col}1", [header])

    # 按代理×平台排序：代理按 Web端总待美化倒序，平台 Web在前
    agent_order = (
        week_df[week_df["平台"] == "Web端"]
        .groupby("代理")["待美化"].sum()
        .sort_values(ascending=False)
        .index.tolist()
    )
    for a in week_df["代理"].unique():
        if a not in agent_order:
            agent_order.append(a)

    # 预建等级查找表
    week_grade = grade_df[grade_df["周期"] == week_label]
    grade_lookup = {}
    for _, row in week_grade.iterrows():
        grade_lookup[(row["代理"], row["平台"], int(row["等级"]))] = int(row["数量"])

    rows = []
    sql_written = False
    for agent in agent_order:
        for platform in PLATFORMS:
            sub = week_df[(week_df["代理"] == agent) & (week_df["平台"] == platform)]
            if sub.empty:
                continue
            d = sub.iloc[0]
            r = len(rows) + 2  # excel行号

            # 等级数量：GRADE_COLS = [1, 2, 3, 11]
            l1 = grade_lookup.get((agent, platform, 1), 0)
            l2 = grade_lookup.get((agent, platform, 2), 0)
            l3 = grade_lookup.get((agent, platform, 3), 0)
            reject = grade_lookup.get((agent, platform, 11), 0)

            row = [
                agent, platform,
                # 比率公式：原始数在 G(7)~N(14) 列
                # G=总量 H=待美化 I=美化中 J=美化成功 K=美化失败 L=已确认 M=已审核 N=通过人审
                f"=(G{r}-H{r})/G{r}",                          # C 美化点击率
                f"=(J{r}+L{r})/(J{r}+K{r}+L{r})",              # D 模型过审率
                f"=L{r}/(J{r}+L{r})",                          # E 客户采纳率
                f"=N{r}/M{r}",                                  # F 人审过审率
                # 明细数据
                int(d["总量"]), int(d["待美化"]), int(d["美化中"]),
                int(d["美化成功"]), int(d["美化失败"]),
                int(d["已确认"]), int(d["已审核"]), int(d["通过人审"]),
                # 等级分布
                l1, l2, l3, reject,
                # SQL链接（只写一次）
                sql_doc_url if not sql_written else None,
            ]
            sql_written = True
            rows.append(row)

    n = len(rows)
    batch = 20
    for start in range(0, n, batch):
        end = min(start + batch, n)
        write_range(token, sheet_id,
                    f"A{start+2}:{last_col}{end+1}",
                    rows[start:end])
    print(f"  ✅ {week_label} Sheet 写入完成（{n} 行）")
    return sheet_id


# ═══════════════════════════════════════════════════════
# 写汇总 Sheet
# ═══════════════════════════════════════════════════════

def build_summary_sheet(token: str, agg: pd.DataFrame, sheet_id: str = None):
    """
    每代理×操作端 各 5 行（W1 / W2 / 环比 / W3 / 环比）
    列：A=代理 B=操作端 C=周期
        D=美化点击率 E=模型过审率 F=客户采纳率 G=人审过审率
        H=待美化 I=美化中 J=美化成功 K=美化失败 L=已确认 M=已审核 N=通过人审
    每行 A/B 列都填值，方便按代理/操作端筛选
    """
    if sheet_id is None:
        sheet_id = add_sheet(token, "汇总-代理×操作端×周")

    # 按 W3 Web端待美化倒序排代理
    w3_web = agg[(agg["周期"] == WEEK_LABELS[2]) & (agg["平台"] == "Web端")][["代理", "待美化"]]
    all_agents = agg["代理"].unique()
    agent_order = pd.DataFrame({"代理": all_agents})
    agent_order = agent_order.merge(w3_web.rename(columns={"待美化": "w3_sort"}), on="代理", how="left")
    agent_order["w3_sort"] = agent_order["w3_sort"].fillna(0)
    agent_order = agent_order.sort_values("w3_sort", ascending=False)["代理"].tolist()

    pivot = agg.set_index(["代理", "平台", "周期"])

    def get_int(agent, platform, week, col):
        try:
            v = pivot.loc[(agent, platform, week), col]
            return int(v) if not (isinstance(v, float) and pd.isna(v)) else 0
        except KeyError:
            return 0

    header = ["代理", "操作端", "周期",
              "美化点击率", "模型过审率", "客户采纳率", "人审过审率",
              "待美化", "美化中", "美化成功", "美化失败", "已确认", "已审核", "通过人审"]
    write_range(token, sheet_id, "A1:N1", [header])

    all_rows = []
    cur_excel_row = 2

    for agent in agent_order:
        for platform in PLATFORMS:
            has_data = any(
                (agent, platform, wl) in pivot.index
                for wl in WEEK_LABELS
            )
            if not has_data:
                continue

            data_row_nums = {}

            for wi, wl in enumerate(WEEK_LABELS):
                r = cur_excel_row

                h = get_int(agent, platform, wl, "待美化")
                i_ = get_int(agent, platform, wl, "美化中")
                j = get_int(agent, platform, wl, "美化成功")
                k = get_int(agent, platform, wl, "美化失败")
                l_ = get_int(agent, platform, wl, "已确认")
                m = get_int(agent, platform, wl, "已审核")
                n = get_int(agent, platform, wl, "通过人审")
                wlabel = wl.split("(")[0]

                # A/B/C 列每行都填值，方便筛选
                data_row = [
                    agent,
                    platform,
                    wlabel,
                    f"=(I{r}+J{r}+K{r}+L{r})/(H{r}+I{r}+J{r}+K{r}+L{r})",
                    f"=(J{r}+L{r})/(J{r}+K{r}+L{r})",
                    f"=L{r}/(J{r}+L{r})",
                    f"=N{r}/M{r}",
                    h, i_, j, k, l_, m, n,
                ]
                all_rows.append(data_row)
                data_row_nums[wl] = r
                cur_excel_row += 1

                if wi > 0:
                    prev_wl = WEEK_LABELS[wi - 1]
                    prev_r = data_row_nums[prev_wl]
                    env_row = [
                        agent,      # A：筛选用
                        platform,   # B：筛选用
                        "环比",
                        f"=D{r}-D{prev_r}",
                        f"=E{r}-E{prev_r}",
                        f"=F{r}-F{prev_r}",
                        f"=G{r}-G{prev_r}",
                        None, None, None, None, None, None, None,
                    ]
                    all_rows.append(env_row)
                    cur_excel_row += 1

    batch = 20
    for start in range(0, len(all_rows), batch):
        end = min(start + batch, len(all_rows))
        excel_start = start + 2
        write_range(token, sheet_id,
                    f"A{excel_start}:N{excel_start + (end - start) - 1}",
                    all_rows[start:end])

    print(f"  ✅ 汇总 Sheet 写入完成（{len(all_rows)} 行）")
    return sheet_id


# ═══════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════

def main():
    print("\n[1/4] 加载数据...")
    agg = load_data()
    grade_df = load_grade_data()
    print(f"  指标数据：{len(agg)} 条（周×代理×平台）")
    print(f"  等级分布：{len(grade_df)} 条")

    print("\n[2/4] 新建飞书电子表格...")
    token = create_spreadsheet("统计-拒审渣分代理使用情况（by操作端）")

    print("\n[3/4] 追加 SQL 到记录文档...")
    from config import START_DATE, END_DATE
    sql_record = f"""## 分代理×操作端使用情况 — task_agent_platform 数据导出

**生成时间**: {__import__('datetime').datetime.now().strftime('%Y-%m-%d %H:%M')}
**数据来源**: reports/raw_data/task_agent_platform.csv + task_agent_grade.csv（由 task_agent_platform.py 生成）
**写入位置**: {token} / 表格:统计-拒审渣分代理使用情况（by操作端）

### SQL A — 展示状态（每周独立查询，以 W1 为例）
```sql
WITH platform_ops AS (
    SELECT DISTINCT ad_creative_id, operation_platform
    FROM mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record
    WHERE operation_type = 4001
      AND operation_time >= '{START_DATE} 00:00:00'
      AND operation_time < '<week_end> 00:00:00'
      AND operation_platform IN (1, 2)
)
SELECT
    '<week_label>' AS week_period,
    b.corecompanyname, b.appid,
    CASE WHEN c.operation_platform = 1 THEN 'Web端'
         WHEN c.operation_platform = 2 THEN 'API端' END AS platform,
    a.show_status, COUNT(1) AS cnt
FROM mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record a
INNER JOIN hive_zjyprc_hadoop.miuiads.miui_ad_info b ON a.ad_report_id = b.adid
INNER JOIN platform_ops c ON a.ad_report_id = c.ad_creative_id
WHERE a.create_time >= '{START_DATE} 00:00:00'
  AND a.create_time < '<week_end> 00:00:00'
  AND createtime >= '{START_DATE} 00:00:00'
  AND createtime < '<week_end> 00:00:00'
  AND deleted = 0
  AND show_status != 8
  AND b.appid < 1000000000000000000 AND b.appid != 0 AND appid NOT IN (1023)
GROUP BY 1,2,3,4,5
```

### SQL B — 审核状态（同结构，show_status=8，final_audit_result 代替 show_status，不加 deleted 过滤）

完整 SQL 见 scripts/task_agent_platform.py（三周各跑一次）
"""
    sql_doc_url = append_sql_doc(sql_record)

    print("\n[4/4] 写入各 Sheet...")
    for wl in WEEK_LABELS:
        week_data = agg[agg["周期"] == wl].copy()
        build_week_sheet(token, wl, week_data, grade_df, sql_doc_url)

    build_summary_sheet(token, agg)

    print(f"\n✅ 完成！")
    print(f"   表格 token: {token}")
    print(f"   飞书链接（需在飞书内打开）: https://mi.feishu.cn/sheets/{token}")


if __name__ == "__main__":
    main()
