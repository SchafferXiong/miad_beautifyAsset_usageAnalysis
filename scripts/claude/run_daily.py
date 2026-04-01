#!/usr/bin/env python3
"""
run_daily.py — 每日定时日报入口
由 Claude Code cron 在每天 09:20 自动调用，无需传参。
Sheet 命名规则：M.D(Claude日报)，例如 "3.31(Claude日报)"
"""
import sys
import argparse
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from sheet_publisher import run_daily

def main():
    today = datetime.now()
    yesterday = today - timedelta(days=1)
    target_date = yesterday.strftime("%Y-%m-%d")       # 昨天数据作为"昨天"
    sheet_title = today.strftime("%-m.%-d") + "(Claude日报)"  # Sheet以今天命名

    print(f"[run_daily] today={today.strftime('%Y-%m-%d')}, target={target_date}, sheet='{sheet_title}'")
    args = argparse.Namespace(
        target_date=target_date,
        sheet_title=sheet_title,
        dry_run=False,
    )
    run_daily(args)

if __name__ == "__main__":
    main()
