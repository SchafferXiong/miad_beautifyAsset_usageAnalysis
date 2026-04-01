# MEMORY.md — 项目状态记忆中枢

> 最后更新：2026-03-30（TD-1~TD-6 全部修复完成，端到端验证通过）
> 本文件记录项目的客观现状，供每次任务开始时静默读取。

---

## 一、已跑通的功能

### 1.1 数据查询层
- **`scripts/db_utils.py` → `query_to_df(sql)`**：核心查询封装，已稳定运行。连接小米数据工场（DataWorks Hive），返回 pandas DataFrame。结果均通过 CSV 中转（`reports/raw_data/tmp/`），不再依赖 split() 解析。
- **`run_sql.py` Kyuubi bugfix**：已修复 `Illegal Operation state transition from ERROR to FINISHED` 误报，真实权限错误可正确抛出。
- **DATAWORKS_TOKEN_ID**：已配置在 `.micode/skills/sql/scripts/.env`，token = `3980f9018b3b4d1d99fc31baf9be86ae`。

### 1.2 主力脚本
| 脚本 | 功能 | 状态 |
|------|------|------|
| `scripts/config.py` | 统一周期配置（START_DATE/END_DATE/WEEKS/week_case_sql/WEEK_LABELS），供所有脚本 import | ✅ 已创建 |
| `scripts/task1_weekly_metrics.py` | 按周（W1/W2/W3）计算合计+分端 5 项指标，生成 Markdown 报告 | ✅ 已跑通，结果有效 |
| `scripts/task_agent_weekly.py` | 按周×代理×App 全量聚合，输出 2659 行 CSV | ✅ 已跑通 |
| `scripts/query_app_names.py` | 查询 `dim_app_info_txt` 获取 appid→中文应用名映射，统一使用 query_to_df() | ✅ 已跑通 |
| `scripts/gen_sheet_data.py` | 从 task1_*.csv + task_agent_weekly.csv 动态生成三张飞书表格 JSON | ✅ 已跑通（TD-1修复后不再硬编码） |
| `scripts/claude/load_metrics.py` | 从 task1_*.csv 动态计算合计/Web/API 指标，供 gen_sheet_data.py 使用 | ✅ 已创建 |
| `scripts/claude/sheet_publisher.py` | 从 DataWorks 查数 → 新建飞书 Sheet → 写入数字+公式+SQL记录链接（日报写N1/N2，周报写F列） | ✅ 已跑通；3.30(Claude日报) sheetId: 4pG60E |
| `scripts/claude/run_daily.py` | 定时日报入口，自动计算前一天日期，Sheet命名格式 M.D(Claude日报) | ✅ 已跑通 |
| `scripts/deprecated/task2_daily_agent.py` | 旧版按天×代理脚本 | ⚠️ **已废弃**（displayType 过滤不符业务标准，运行直接报错） |

### 1.3 飞书输出
- **报告文档**：https://mi.feishu.cn/wiki/XPwhwkkkRijAV0kmQrkcvCACnVb（含核心数据表、5 条洞察、SQL 附录）
- **电子表格**：https://mi.feishu.cn/wiki/XEbtwzXjAiLYe6kpVXYcUs9cnJb
  - Sheet1「核心指标」✅ 10 rows（完整）
  - Sheet2「代理×App全量」⚠️ **约 350 行未写入**（API 限流导致，缺 rows 702-901, 1602-1701, 2602-2660）
  - Sheet3「排行榜」✅ 76 rows（完整）
- 电子表格 Token：`LkJgsNPzShUoxvtA0ayc0ChinPg`
- 报告文档 Token：`BYXpdyx8GoH35CxmR72cjkG6nSd`
- **统计-拒审美化功能使用率 电子表格**：`NP7Is2a6Th0p4dtfn4sctJBmnYg` / https://mi.feishu.cn/wiki/YBnEwVhvHiJSEHkA3IecNTeUnUh
  - `功能使用率` Sheet（sheetId: JZpZsZ）：汇总 Sheet，**禁止脚本写入**，由用户手动维护
  - `3.19-3.25Claude副本`（sheetId: sNiXS）：Claude 生成的第一个周报，数据已与原始 Sheet 对齐
- **Claude SQL 查询记录文档**：`VIFHd4AeZo3p97xiv6XcERADnXf` / https://feishu.cn/wiki/CMHfw0eShiAMOmkydkUctkh6nje（每次写 Sheet 前先追加记录，再把链接写到 F 列）

### 1.4 核心数据结论（截至 W3：2026-03-19 ~ 2026-03-25）
| 指标 | W1 | W2 | W3 |
|------|-----|-----|-----|
| 综合使用率 | 7.91% | 1.74% | 1.18% |
| 美化点击率 | 20.56% | 12.13% | 7.68% |
| 模型过审率 | 95.83% | 96.36% | 94.69% |
| 客户采纳率 | 53.12% | 24.22% | 18.34% |
| 人审通过率 | 75.62% | 61.32% | 88.79% |
| 总素材量 | 46328 | 47409 | 60210 |

---

## 二、核心依赖

| 依赖 | 版本/路径 | 说明 |
|------|----------|------|
| Python | 3.x | 项目运行环境 |
| pandas | - | 数据处理 |
| pyhive | - | Hive 连接（在 run_sql.py 中） |
| python-dotenv | - | 读取 .env |
| `@mi/feishu` CLI | v1.1.4 | 飞书操作，全局安装 |
| DataWorks Token | `3980f9018b3b4d1d99fc31baf9be86ae` | 数据工场访问凭据 |
| feishu OAuth | 有效至 2026-04-25 | refresh_token 到期需重新登录 |

---

## 三、已知 Bug / 待办

### Bug / 陷阱
1. **`feishu sheet write -f <file>` 无限挂起**：必须改用 `cat file.json | xargs -0 feishu sheet write TOKEN RANGE --values`
2. **飞书 Sheet 公式必须用对象格式**：`{"type": "formula", "text": "=..."}` — 直接传 `"=C2/..."` 字符串会被飞书当作纯文本显示。已在 `sheet_publisher.py` 的 `_cell()` 函数中修复。
3. **`功能使用率` Sheet 被误改风险**：`sheet_publisher.py` 早期版本有 `update_summary_sheet()` 调用，已从周报流程移除。任何脚本不得写入 JZpZsZ。
4. **run_sql.py DESCRIBE/LIMIT 查询不走 CSV**：阈值改为 0 后，DESCRIBE 和 LIMIT 查询仍返回 to_string() 字符串，db_utils.py 会返回空 DataFrame。生产脚本均不使用此类查询，暂无影响。

### 待办（TODO）
1. **Sheet2 补写 ~350 行缺失数据**：rows 702-901, 1602-1701, 2602-2660，完整数据在 `reports/raw_data/task_agent_weekly.csv`
2. **分端×代理×App 细分查询**（by 周 × Web/API × 代理 × App）：需 3 表 JOIN，容易超时，考虑分周查询
3. **每日自动化仪表盘**：定时 9:00 推送 HTML/ECharts，含指标自动告警
4. **渣素材深度分析**：`final_audit_result=11` 的具体素材，UC浏览器(AppID=1363) 专项（人审通过率仅 47%）
5. **更新统计周期（W4+）**：只需修改 `scripts/config.py` 的 WEEKS 列表，其余文件自动跟随
