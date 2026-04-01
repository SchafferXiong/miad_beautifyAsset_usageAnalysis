"""
Load and compute weekly metrics from task1_weekly_metrics.py output CSVs.
Returns data in the format expected by gen_sheet_data.py.
"""
import sys
import pandas as pd
from pathlib import Path


def _compute(show_df: pd.DataFrame, audit_df: pd.DataFrame) -> dict:
    """Given pre-filtered show/audit DataFrames, return a metrics dict."""
    show_counts = (
        show_df.groupby("show_status")["cnt"].sum().to_dict()
        if len(show_df) else {}
    )
    audit_counts = (
        audit_df.groupby("final_audit_result")["cnt"].sum().to_dict()
        if len(audit_df) else {}
    )

    s1  = int(show_counts.get(1, 0))
    s2  = int(show_counts.get(2, 0))
    s3  = int(show_counts.get(3, 0))
    s4  = int(show_counts.get(4, 0))
    s8  = int(sum(audit_counts.values()))

    fa1  = int(audit_counts.get(1, 0))
    fa2  = int(audit_counts.get(2, 0))
    fa3  = int(audit_counts.get(3, 0))
    fa11 = int(audit_counts.get(11, 0))

    total    = s1 + s2 + s3 + s4 + s8
    reviewed = fa1 + fa2 + fa3 + fa11
    passed   = fa1 + fa2 + fa3

    cr = f"{(s2+s3+s4+s8)/total*100:.2f}%"     if total               else "0.00%"
    mr = f"{(s3+s8)/(s3+s4+s8)*100:.2f}%"      if (s3+s4+s8)          else "0.00%"
    ar = f"{s8/(s3+s8)*100:.2f}%"               if (s3+s8)             else "0.00%"
    rr = f"{passed/reviewed*100:.2f}%"          if reviewed            else "0.00%"

    return {
        "total": total, "s2": s2, "s3": s3, "s4": s4, "s8": s8,
        "reviewed": reviewed, "passed": passed,
        "cr": cr, "mr": mr, "ar": ar, "rr": rr,
    }


def load_weekly_metrics(raw_dir=None):
    """
    Read task1_*.csv files and return (weeks, totals, web, api) compatible
    with gen_sheet_data.py.
    """
    if raw_dir is None:
        raw_dir = Path(__file__).parent.parent.parent / "reports" / "raw_data"
    raw_dir = Path(raw_dir)

    df_show_total  = pd.read_csv(raw_dir / "task1_show_total.csv")
    df_audit_total = pd.read_csv(raw_dir / "task1_audit_total.csv")
    df_show_plat   = pd.read_csv(raw_dir / "task1_show_platform.csv")
    df_audit_plat  = pd.read_csv(raw_dir / "task1_audit_platform.csv")

    for df in [df_show_total, df_audit_total, df_show_plat, df_audit_plat]:
        for col in ("show_status", "final_audit_result", "cnt"):
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

    # Preserve the canonical week order from config
    _scripts = Path(__file__).parent.parent
    if str(_scripts) not in sys.path:
        sys.path.insert(0, str(_scripts))
    from config import WEEK_LABELS
    available = set(df_show_total["week_period"].dropna().unique())
    weeks = [w for w in WEEK_LABELS if w in available]

    totals, web, api = {}, {}, {}
    for wl in weeks:
        totals[wl] = _compute(
            df_show_total[df_show_total["week_period"] == wl],
            df_audit_total[df_audit_total["week_period"] == wl],
        )
        web[wl] = _compute(
            df_show_plat[(df_show_plat["week_period"] == wl) & (df_show_plat["platform"] == "Web端")],
            df_audit_plat[(df_audit_plat["week_period"] == wl) & (df_audit_plat["platform"] == "Web端")],
        )
        api[wl] = _compute(
            df_show_plat[(df_show_plat["week_period"] == wl) & (df_show_plat["platform"] == "API端")],
            df_audit_plat[(df_audit_plat["week_period"] == wl) & (df_audit_plat["platform"] == "API端")],
        )

    return weeks, totals, web, api
