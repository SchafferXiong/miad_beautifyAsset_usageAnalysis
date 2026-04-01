"""
共享周期配置。换统计周期只改这一个文件。
"""

START_DATE = "2026-03-05"
END_DATE   = "2026-03-26"  # exclusive

# 每周定义：(标签, 开始含, 结束不含)
WEEKS = [
    ("W1(03.05-03.11)", "2026-03-05", "2026-03-12"),
    ("W2(03.12-03.18)", "2026-03-12", "2026-03-19"),
    ("W3(03.19-03.25)", "2026-03-19", "2026-03-26"),
]

WEEK_LABELS = [w[0] for w in WEEKS]


def week_case_sql(table_alias: str = "a") -> str:
    """生成 WEEK CASE WHEN SQL 片段，table_alias 对应 create_time 所在的表别名。"""
    lines = ["CASE"]
    for label, s, e in WEEKS:
        lines.append(
            f"        WHEN {table_alias}.create_time >= '{s} 00:00:00'"
            f" AND {table_alias}.create_time < '{e} 00:00:00' THEN '{label}'"
        )
    lines.append("    END")
    return "\n".join(lines)
