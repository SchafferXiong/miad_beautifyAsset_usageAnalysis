# 美化素材使用率分析 — Claude Skill

> 小米广告平台「一键美化」功能的数据查询、指标计算与飞书报表自动化 skill。

## 功能概览

| 模块 | 说明 |
|------|------|
| **周报** | 按周查询 Web端/API端 的4大指标（美化点击率/模型过审率/客户采纳率/人审过审率），自动写入飞书 |
| **日报** | 每天自动对比昨天与前天数据，写入飞书 Sheet |
| **代理分析** | 按代理 × 操作端 × 周，分析各代理的使用情况及人审素材等级分布 |
| **SQL查询** | 封装 DataWorks 数据工场查询，支持大结果集自动落 CSV |

## 目录结构

```
├── scripts/
│   ├── config.py                  # 统计周期配置（修改这里换统计区间）
│   ├── db_utils.py                # DataWorks 查询封装
│   ├── task1_weekly_metrics.py    # 周指标查询（Web端/API端）
│   ├── task_agent_weekly.py       # 代理×App 聚合查询
│   ├── task_agent_platform.py     # 代理×操作端 聚合查询（含素材等级）
│   ├── query_app_names.py         # AppID → 应用名称映射
│   └── claude/
│       ├── sheet_publisher.py     # 日报/周报飞书写入
│       ├── publish_agent_sheet.py # 代理分析表格写入
│       └── run_daily.py           # 日报定时入口
├── .micode/skills/sql/
│   ├── SKILL.md                   # SQL skill 说明
│   └── scripts/
│       ├── .env.example           # 配置模板（复制为 .env 后填写）
│       ├── requirements.txt
│       ├── run_sql.py             # SQL 执行引擎
│       └── sql_query_tool.py      # CLI 查询工具
└── CLAUDE.md                      # AI 行为规范（Claude Code 读取）
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r .micode/skills/sql/scripts/requirements.txt
# 飞书 CLI（需 Node.js）
npm install -g @mi/feishu@latest --registry https://pkgs.d.xiaomi.net/artifactory/api/npm/mi-npm/
```

### 2. 配置 DataWorks Token

```bash
cp .micode/skills/sql/scripts/.env.example .micode/skills/sql/scripts/.env
# 编辑 .env，填入你的 DATAWORKS_TOKEN_ID
```

### 3. 配置飞书资源 token

编辑 `CLAUDE.md` 第三节和以下脚本中的常量，替换为你自己的飞书文档 token：
- `scripts/claude/sheet_publisher.py` → `SPREADSHEET_TOKEN`, `SQL_DOC_TOKEN`
- `scripts/claude/publish_agent_sheet.py` → `SQL_DOC_TOKEN`

### 4. 设置统计周期

编辑 `scripts/config.py`：

```python
START_DATE = "2026-03-05"
END_DATE   = "2026-03-26"  # exclusive

WEEKS = [
    ("W1(03.05-03.11)", "2026-03-05", "2026-03-12"),
    ("W2(03.12-03.18)", "2026-03-12", "2026-03-19"),
    ("W3(03.19-03.25)", "2026-03-19", "2026-03-26"),
]
```

### 5. 运行

```bash
# 周指标查询（生成 CSV）
python scripts/task1_weekly_metrics.py

# 发布周报到飞书
python3 scripts/claude/sheet_publisher.py \
  --mode weekly \
  --sheet-title "3.5-3.25" \
  --start-date 2026-03-05 \
  --end-date 2026-03-26

# 发布日报到飞书（指定日期）
python3 scripts/claude/sheet_publisher.py \
  --mode daily \
  --sheet-title "4.1" \
  --target-date 2026-03-31

# 代理×操作端 分析（先查数据，再发布表格）
python scripts/task_agent_platform.py
python3 scripts/claude/publish_agent_sheet.py
```

## 核心指标定义

| 指标 | 计算公式 |
|------|---------|
| 美化点击率 | (总量 - 待美化) / 总量 |
| 模型过审率 | (美化成功 + 已确认) / (美化成功 + 美化失败 + 已确认) |
| 客户采纳率 | 已确认 / (美化成功 + 已确认) |
| 人审过审率 | 通过人审 / 已审核 |

## SQL 查询核心规则

- `miui_ad_info` 必须加 `createtime` 分区过滤，否则全表扫描
- `show_status != 8` 时加 `deleted=0`；`show_status = 8` 时不加
- AppID 过滤：`appid < 1000000000000000000 AND appid != 0`
- 跨周查询超时时按周拆分，每周独立查询后合并

## 依赖

- Python 3.9+
- pandas
- pyhive
- feishu CLI >= 1.1.4
- DataWorks 数据工场访问权限
