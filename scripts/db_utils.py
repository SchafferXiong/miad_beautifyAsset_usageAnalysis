"""
Database utilities for querying DataWorks and returning DataFrames.
Uses the installed data-sql skill's DataWorks class directly.
"""
import os
import sys
import time
import logging
import pandas as pd
from pathlib import Path
from io import StringIO
from dotenv import load_dotenv

# Load .env from the skill directory
_skill_dir = Path(__file__).parent.parent / ".micode" / "skills" / "sql" / "scripts"
_env_path = _skill_dir / ".env"
if _env_path.exists():
    load_dotenv(_env_path)

# Add skill scripts to path for importing DataWorks
if str(_skill_dir) not in sys.path:
    sys.path.insert(0, str(_skill_dir))

from run_sql import DataWorks

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)


def query_to_df(sql: str, host: str = None) -> pd.DataFrame:
    """
    Execute a SQL query using the skill's DataWorks class and return results as a DataFrame.
    Leverages DataWorks.execute_sql() and parses the output.
    """
    token_id = os.environ.get("DATAWORKS_TOKEN_ID")
    if not token_id:
        raise ValueError("DATAWORKS_TOKEN_ID not set. Check .env file.")

    # Use the skill's DataWorks class directly
    dw = DataWorks(token_id=token_id, host=host)
    logger.info("Executing SQL via DataWorks skill...")
    result = dw.execute_sql(sql)

    # Handle different result types from DataWorks.execute_sql()
    if result.startswith("Error") or result.startswith("SQL Execution Failed"):
        raise RuntimeError(result)

    if result == "SQL executed successfully (no results).":
        logger.info("Query executed successfully (no results).")
        return pd.DataFrame()

    if result == "SQL executed successfully, but result is empty.":
        logger.info("Query returned empty result set.")
        return pd.DataFrame()

    if result.startswith("Result too large"):
        # DataWorks saved to CSV, read it back
        filepath = result.split("Saved to ")[-1].strip()
        logger.info(f"Reading large result from CSV: {filepath}")
        return pd.read_csv(filepath)

    if result == "SQL Execution Canceled.":
        raise RuntimeError("SQL execution was canceled.")

    # Fallback: unrecognized output (e.g. DESCRIBE / LIMIT queries bypassing CSV path)
    logger.warning(f"Unrecognized result format, returning empty DataFrame. Raw: {result[:200]}")
    return pd.DataFrame()
