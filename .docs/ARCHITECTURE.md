# ARCHITECTURE.md — 架构红线

> 最后更新：2026-03-29
> 本文件记录系统分层逻辑、数据流向规则和技术债务。

---

## 一、分层架构

```
┌─────────────────────────────────────────────────┐
│  Layer 4: 输出层                                  │
│  feishu CLI → 飞书文档 / 电子表格                  │
└──────────────────┬──────────────────────────────┘
                   │ Markdown / JSON
┌──────────────────▼──────────────────────────────┐
│  Layer 3: 报告生成层                               │
│  task1_weekly_metrics.py → generate_report()     │
│  gen_sheet_data.py → Sheet1/2/3 JSON             │
│  query_app_names.py → feishu_agent_v2.md         │
└──────────────────┬──────────────────────────────┘
                   │ pandas DataFrame / CSV
┌──────────────────▼──────────────────────────────┐
│  Layer 2: 计算层                                   │
│  compute_metrics_from_data()                     │
│  (task1_weekly_metrics.py, task_agent_weekly.py) │
│  指标公式：点击率/模型过审率/采纳率/人审通过率         │
└──────────────────┬──────────────────────────────┘
                   │ query_to_df(sql)
┌──────────────────▼──────────────────────────────┐
│  Layer 1: 数据访问层                               │
│  scripts/db_utils.py → query_to_df()             │
│  .micode/skills/sql/scripts/run_sql.py → DataWorks│
│  → DataWorks Hive (pyhive)                       │
└──────────────────┬──────────────────────────────┘
                   │ Hive SQL
┌──────────────────▼──────────────────────────────┐
│  数据源层                                          │
│  mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record（主表）│
│  hive_zjyprc_hadoop.miuiads.miui_ad_info（广告信息）│
│  hive_zjyprc_hadoop.miuiads.dim_app_info_txt（App字典）│
│  mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record（操作记录）│
└─────────────────────────────────────────────────┘
```

---

## 二、数据流向规则（不可违反）

### SQL 查询规则（血泪教训，不得修改）
1. **`miui_ad_info` 表不是分区表**，不要对其加 `createtime` 过滤（加了无效果，反而影响查询计划）。周期查询在 `material_generation_record`（主表）的 `create_time` 上过滤即可。
2. **两类 SQL 必须分开执行**：
   - SQL A（`show_status != 8`）：必须加 `deleted = 0`
   - SQL B（`show_status = 8`）：**不加** `deleted = 0`
3. **不加 `display_type` 限制**（`task2_daily_agent.py` 有此限制，是其被废弃的原因）
4. **AppID 过滤**：`appid < 1000000000000000000 AND appid != 0`（不加 `appid NOT IN (1023)`，与原始 Sheet 对齐）
5. **禁用表**：`hive_zjyprc_hadoop.miuiads.app_info`（无权限），替换为 `dim_app_info_txt`
6. **日期范围用 `BETWEEN` 闭区间**（含两端），与原始 Sheet 手工 SQL 一致；禁止用 `>= start AND < end` 半开区间

### 指标公式（唯一真相，不得随意修改）
```
美化点击率 = (s2+s3+s4+s8) / (s1+s2+s3+s4+s8)
模型过审率 = (s3+s8) / (s3+s4+s8)
客户采纳率 = s8 / (s3+s8)
人审通过率 = (fa1+fa2+fa3) / (fa1+fa2+fa3+fa11)
综合使用率 = 点击率 × 模型过审率 × 采纳率 × 人审通过率
```

### 飞书写入规则
- **禁止** `feishu sheet write -f <file>`（会无限挂起）
- **必须用**：`cat file.json | xargs -0 feishu sheet write TOKEN RANGE --values`
- `docx update --mode overwrite` 是破坏性操作，非 TTY 必须加 `--force`
- **公式必须用对象格式**：`{"type": "formula", "text": "=..."}` — 直接传 `"=C2/..."` 字符串会被飞书当作纯文本显示
- **`功能使用率` Sheet（sheetId: JZpZsZ，Token: NP7Is2a6Th0p4dtfn4sctJBmnYg）严禁脚本写入** — 汇总引用由用户手动维护

---

## 三、目录结构约定

```
Anti_MiDataSQL/
├── CLAUDE.md                    ← 最高法则（本项目的 AI 系统指令）
├── PLAN.md                      ← 项目进度总览（人工维护）
├── .docs/
│   ├── MEMORY.md                ← 当前状态记忆（AI 维护）
│   └── ARCHITECTURE.md          ← 架构红线（AI 维护）
├── scripts/                     ← 业务脚本（核心代码，轻易不动）
│   ├── db_utils.py              ← 数据访问层（Layer 1 封装）
│   ├── task1_weekly_metrics.py  ← 主力：周指标计算+报告
│   ├── task_agent_weekly.py     ← 主力：代理×App 聚合
│   ├── gen_sheet_data.py        ← 飞书表格 JSON 生成
│   ├── query_app_names.py       ← App 名称映射查询
│   ├── task2_daily_agent.py     ← ⚠️ 已废弃，勿用
│   └── claude/                  ← Claude 创建的脚本（物理隔离，不含业务核心逻辑）
│       └── sheet_publisher.py   ← 周报/日报 Sheet 自动生成（DataWorks查数→飞书写入）
├── reports/
│   ├── raw_data/                ← 原始查询结果 CSV（只增不删）
│   ├── weekly_metrics_report.md ← 最新周指标报告
│   └── daily_agent_report.md    ← 按天×代理报告（task2产出，已旧）
├── docs/                        ← 参考文档（人工整理）
│   ├── 拒审渣的查数sql.txt       ← SQL 规范来源
│   └── 分端.csv
└── .micode/skills/sql/          ← DataWorks 连接 skill（不要修改）
    └── scripts/
        ├── run_sql.py           ← Hive 连接核心
        ├── sql_query_tool.py    ← CLI 工具
        └── .env                 ← Token 配置（敏感，不提交 git）
```

---

## 四、技术债务（亟待解决）

### 🔴 高优先级

**TD-1：`gen_sheet_data.py` 硬编码指标数据** ✅ 已修复
- 新建 `scripts/claude/load_metrics.py`，从 `task1_*.csv` 动态读取
- `gen_sheet_data.py` 改为 `from load_metrics import load_weekly_metrics`

**TD-2：大结果集 CSV 路径散落** ✅ 已修复
- `run_sql.py` 改为绝对路径 `reports/raw_data/tmp/`
- 阈值从 15 → 0，所有结果均走 CSV（TD-5 一并修复）

**TD-3：统计周期硬编码** ✅ 已修复
- 新建 `scripts/config.py`，统一维护 START_DATE/END_DATE/WEEKS/week_case_sql
- W4+ 只需修改 config.py 的 WEEKS 列表

### 🟡 中优先级

**TD-4：`query_app_names.py` 跳过 `db_utils` 封装层** ✅ 已修复
- 改为 `from db_utils import query_to_df`，删除直接 DataWorks() 调用和 CSV 清理逻辑

**TD-5：`db_utils.py` 小结果集解析脆弱** ✅ 已修复
- `run_sql.py` 阈值改为 0，所有结果均走 CSV 路径
- `db_utils.py` 删除 split() 解析，统一 `pd.read_csv()`

### 🟢 低优先级

**TD-6：`task2_daily_agent.py` 残留** ✅ 已修复
- 移入 `scripts/deprecated/`，文件内容改为只含 RuntimeError

**TD-7：无自动化调度**
- 问题：所有脚本都是手动触发，无定时任务
- 修复方向：cron + 飞书推送（TODO 5.3）
