# AI素材美化功能 —— 数据分析项目 PLAN

> 最后更新: 2026-03-26 19:25

---

## 一、项目概述

自动化查询 AI 素材美化功能的使用数据（通过数据工场 Hive SQL），计算核心指标（点击率、过审率、采纳率、人审通过率），并将结果发布到飞书文档。

---

## 二、基础设施

### 数据查询

- **data-sql skill**: 安装在 `.micode/skills/sql/`，通过 `run_sql.DataWorks` 类执行 Hive SQL
- **Token 配置**: `.micode/skills/sql/scripts/.env` 中配置了 `DATAWORKS_TOKEN_ID`
- **封装层**: `scripts/db_utils.py` — 封装了 `query_to_df()` 函数，返回 DataFrame
- **Kyuubi bugfix**: `run_sql.py` 已修复 Kyuubi 引擎 "Illegal Operation state transition from ERROR to FINISHED" 错误处理，现可正确暴露权限等真实错误

### 飞书 CLI

- **安装**: `@mi/feishu` CLI (v1.1.4) 全局安装
- **Skill 路径**: `/Users/feng/.gemini/antigravity/skills/feishu/`
- **认证**: OAuth 已登录，token 自动管理（refresh_token 有效期至 2026-04-25）
- **注意**: MCP Server 已禁用，所有飞书操作通过 CLI skill
- **已知问题**: `feishu sheet write -f <file>` 会无限挂起，需改用 `cat file.json | xargs -0 feishu sheet write TOKEN RANGE --values` 方式

---

## 三、SQL 查询规范

### 关键规则（来自 `docs/拒审渣的查数sql.txt`）

1. **必须加 `createtime` 过滤**: `miui_ad_info` 表的 `createtime` 分区字段必须加，否则全表扫描超时
2. **`deleted=0` 仅用于 `show_status != 8`**: 进入人审的记录 (`show_status=8`) 不加 `deleted=0`
3. **不限制 `display_type`**: 用户明确要求去掉 displayType 限制
4. **两类 SQL 分开跑**:
   - SQL A: `show_status != 8 AND deleted = 0` — 获取展示状态分布
   - SQL B: `show_status = 8`（不含 deleted=0）— 获取人审结果分布

### 核心表

| 表 | 用途 |
|---|------|
| `mysql_10523_xiaomi_ad.xiaomi_ad.material_generation_record` | 主表：素材生成记录 |
| `hive_zjyprc_hadoop.miuiads.miui_ad_info` | JOIN 表：广告信息（corecompanyname=代理, appid） |
| `hive_zjyprc_hadoop.miuiads.dim_app_info_txt` | 字典表：appid → appname（中文应用名） |
| `mysql_10523_xiaomi_ad.xiaomi_ad.user_operation_record` | 操作记录（operation_platform: 1=Web, 2=API） |

> ⚠️ `hive_zjyprc_hadoop.miuiads.app_info` 没有权限，需使用 `dim_app_info_txt` 替代

### 指标公式

| 指标 | 公式 |
|------|------|
| 美化点击率 | show_status∈{2,3,4,8} / show_status∈{1,2,3,4,8} |
| 模型过审率 | show_status∈{3,8} / show_status∈{3,4,8} |
| 客户采纳率 | show_status=8 / show_status∈{3,8} |
| 人审过审率 | final_audit_result∈{1,2,3} / final_audit_result∈{1,2,3,11} |
| 综合使用率 | 点击率 × 模型过审率 × 采纳率 × 人审过审率 |

---

## 四、已完成 ✅

### 4.1 核心数据查询（by 周）

- [x] 合计指标（W1/W2/W3）：点击率、模型过审率、采纳率、人审过审率
- [x] 分端统计（Web/API）：同上指标
- [x] 展示状态分布（s1~s8）、人审结果分布（fa1/fa2/fa3/fa11）
- [x] 分子分母明细

### 4.2 代理×App 分析

- [x] by 周 × 代理(corecompanyname) × App(appid) 的全量数据查询（2659 条记录）
- [x] 应用名称映射：通过 `dim_app_info_txt` 表关联 appid → 中文应用名（47 个 App）
- [x] 排行榜：素材量 Top15、采纳率 Top/Bottom10、点击率 Top10

### 4.3 飞书文档

- [x] 报告文档创建并多次更新：https://mi.feishu.cn/wiki/XPwhwkkkRijAV0kmQrkcvCACnVb
  - 核心数据表（按用户指定表头格式）
  - 5 条深度数据洞察（代理×App 维度）
  - SQL 附录
- [x] 电子表格创建：https://mi.feishu.cn/wiki/XEbtwzXjAiLYe6kpVXYcUs9cnJb
  - Sheet1「核心指标」✅ 10 rows
  - Sheet2「代理×App全量」⚠️ 约 2300/2660 rows（因 API 限流约 350 行未写入）
  - Sheet3「排行榜」✅ 76 rows

### 4.4 代码/脚本

| 文件 | 状态 | 说明 |
|------|------|------|
| `scripts/db_utils.py` | ✅ | DataWorks 查询封装（query_to_df） |
| `scripts/task1_weekly_metrics.py` | ✅ | 按周计算合计+分端指标 |
| `scripts/task_agent_weekly.py` | ✅ | 按周×代理×App 查询 |
| `scripts/query_app_names.py` | ✅ | 查询 dim_app_info_txt 获取应用名并生成飞书内容 |
| `scripts/gen_sheet_data.py` | ✅ | 生成电子表格 JSON 数据文件 |
| `scripts/task2_daily_agent.py` | ⚠️ | 旧版按天×代理脚本，有 displayType 限制（已被 task_agent_weekly.py 替代） |

### 4.5 原始数据

| 文件 | 说明 |
|------|------|
| `reports/raw_data/task_agent_show.csv` | 代理×App 展示状态原始数据 (3125 行) |
| `reports/raw_data/task_agent_audit.csv` | 代理×App 审核状态原始数据 (158 行) |
| `reports/raw_data/task_agent_weekly.csv` | 代理×App 聚合指标 (2659 行) |
| `reports/raw_data/app_names.csv` | AppID → 应用名称映射 (47 条) |
| `reports/weekly_metrics_report.md` | 本地 Markdown 版报告 |

---

## 五、TODO / 未完成 📋

### 5.1 电子表格数据补全

- [ ] **Sheet2 缺失行补写**: rows 702-901, 1602-1701, 2602-2660 (约 350 行) 因飞书 API 限流未写入
  - 可能需要换账号或等待限流恢复后重试
  - 完整数据在本地 `reports/raw_data/task_agent_weekly.csv`
  - 写入方式: `python3 /tmp/retry_final.py` 或用 `cat JSON | xargs -0 feishu sheet write TOKEN RANGE --values`

### 5.2 分端展示状态查询

- [ ] by 周 × 端(Web/API) × 代理 × App 的细分数据（需 3 表 JOIN `user_operation_record`）
  - 之前的 SQL 容易超时（DataWorks 250s 限制）
  - 可以考虑分周单独查询以减少数据量

### 5.3 自动化 & 仪表盘

- [ ] 每日自动化仪表盘（HTML/ECharts），定时 9:00 推送
- [ ] 指标自动告警（综合使用率跌破阈值）

### 5.4 质量分析

- [ ] 渣素材 (final_audit_result=11) 深度分析：具体是哪些素材、什么原因被判定为渣
- [ ] UC浏览器 (AppID=1363) 专项分析：渣素材最大来源，人审通过率仅 47%

### 5.5 飞书文档优化

- [ ] 根据用户反馈调整文档结构和内容
- [ ] 考虑用飞书多维表格 (bitable) 替代电子表格（更强的筛选/看板能力）

---

## 六、关键数据结论（截至 W3）

1. **综合使用率持续下降**: W1 7.91% → W2 1.74% → W3 1.18%
2. **点击率是最大瓶颈**: W3 仅 7.68%，92% 素材未被触发美化
3. **采纳率两极分化**: UC浏览器 100% vs 美团/千问 0%
4. **渣素材 100% 来自 Web 端**: API 端几乎无渣素材
5. **人审通过率 W3 回暖**: 88.79%（W2 仅 61.32%）
6. **素材量快速增长**: W3 总量 60210，较 W1 增长 30%

---

## 七、飞书资源链接

| 资源 | 链接 |
|------|------|
| 报告文档 | https://mi.feishu.cn/wiki/XPwhwkkkRijAV0kmQrkcvCACnVb |
| 数据明细电子表格 | https://mi.feishu.cn/wiki/XEbtwzXjAiLYe6kpVXYcUs9cnJb |
| 电子表格 Token | `LkJgsNPzShUoxvtA0ayc0ChinPg` |
| 报告文档 Token | `BYXpdyx8GoH35CxmR72cjkG6nSd` |
