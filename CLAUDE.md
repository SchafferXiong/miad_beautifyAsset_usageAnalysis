# CLAUDE.md — 项目最高法则

> Anti_MiDataSQL 项目 AI 系统指令，适用于所有任务。

---

## 一、强制执行规则

### 任务开始前
1. **静默读取 `.docs/MEMORY.md`** — 了解当前已跑通的功能、已知 Bug 和待办状态
2. **静默读取 `.docs/ARCHITECTURE.md`** — 确认分层架构、数据流向规则和技术债务
3. 确认理解后再执行，不得跳过

### 任务执行中
4. **严禁产生未验证的代码** — 写完代码必须调用 Bash 运行，观察实际输出再汇报
5. **严禁修改业务核心逻辑** — 除非用户明确要求，不得修改以下文件的计算逻辑：
   - `scripts/db_utils.py`
   - `scripts/task1_weekly_metrics.py`
   - `scripts/task_agent_weekly.py`
   - `.micode/skills/sql/scripts/run_sql.py`
6. **遵守 SQL 查询红线**（见 ARCHITECTURE.md 第二节），这些是血泪教训：
   - `miui_ad_info` 必须加 `createtime` 分区过滤
   - `show_status != 8` 加 `deleted=0`，`show_status = 8` 不加
   - 不加 `display_type` 限制
   - AppID 过滤：`appid < 1000000000000000000 AND appid != 0`（**不加** `appid NOT IN (1023)`，与原始 Sheet 对齐）
   - 日期范围用 `BETWEEN` 两端闭区间（含两端），与原始 Sheet 手工 SQL 一致
7. **飞书写入禁止用 `-f` 参数**，必须用 `cat file.json | xargs -0 feishu sheet write TOKEN RANGE --values`
8. **写入统计文档时，必须附 SQL 记录文档链接**
   - 写入前先追加 SQL + 时间 + 数据周期 + 写入位置 到 SQL 记录文档（token 见下方「飞书资源」表）
   - 再将文档链接写入对应 Sheet 指定列
9. **严禁修改受保护的 Sheet** — 任何自动化脚本不得写入业务方只读 Sheet

### 任务结束后
8. **主动更新 `.docs/MEMORY.md`** — 记录新跑通的功能、新发现的 Bug、新完成的 TODO
9. 如架构有变化，同步更新 `.docs/ARCHITECTURE.md`

---

## 二、项目关键路径速查

| 目标 | 命令 |
|------|------|
| 执行周指标查询+生成报告 | `python scripts/task1_weekly_metrics.py` |
| 执行代理×App 聚合查询 | `python scripts/task_agent_weekly.py` |
| 查询应用名称映射 | `python scripts/query_app_names.py` |
| 生成飞书表格 JSON | `python scripts/gen_sheet_data.py` |
| 写入飞书 Sheet | `cat /tmp/sheet1.json \| xargs -0 feishu sheet write <SHEET_TOKEN> "Sheet1!A1" --values` |
| 读取飞书报告文档 | `feishu fetch <REPORT_WIKI_URL>` |
| 生成周报 Sheet（统计文档） | `python3 scripts/claude/sheet_publisher.py --mode weekly --sheet-title "X.X-X.X" --prev-sheet "上周名" --start-date YYYY-MM-DD --end-date YYYY-MM-DD` |
| 生成日报 Sheet（统计文档） | `python3 scripts/claude/sheet_publisher.py --mode daily --sheet-title "X.X" --target-date YYYY-MM-DD` |

---

## 三、飞书资源（使用前替换为你自己的 token）

> 在 `scripts/claude/sheet_publisher.py` 和 `publish_agent_sheet.py` 中同步更新对应常量。

| 资源 | Token / 链接 |
|------|-------------|
| 报告文档 | `YOUR_REPORT_DOC_TOKEN` / `YOUR_REPORT_WIKI_URL` |
| 数据明细电子表格 | `YOUR_DETAIL_SHEET_TOKEN` / `YOUR_DETAIL_WIKI_URL` |
| 统计汇总电子表格 | `YOUR_STATS_SHEET_TOKEN` / `YOUR_STATS_WIKI_URL` |
| SQL 查询记录文档 | `YOUR_SQL_LOG_DOC_TOKEN` / `YOUR_SQL_LOG_WIKI_URL` |

---

## 四、首次使用 Checklist

1. 复制 `.micode/skills/sql/scripts/.env.example` 为 `.env`，填入 `DATAWORKS_TOKEN_ID`
2. 替换上方「飞书资源」表中所有 `YOUR_*` 占位符为实际 token
3. 修改 `scripts/config.py` 中的 `START_DATE`、`END_DATE` 和 `WEEKS` 为目标统计周期
4. 运行 `python scripts/task1_weekly_metrics.py` 验证数据查询是否正常
