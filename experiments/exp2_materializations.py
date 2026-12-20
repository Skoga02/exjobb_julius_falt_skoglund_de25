"""Experiment 2: dbt materializations (view vs table vs incremental) for the fact models.

For every variant and repetition the script
1. does a full-refresh build with history up to a cutoff (cutoff = latest hour that exists in
both fact tables, minus DAYS days),
2. does a normal "daily update" build with all data (adds the last DAYS days),
3. times a few analytical queries on the resulting fact tables (result cache off).

Run from the repo root:
    uv run --package dbt python experiments/exp2_materializations.py

One row per repetition is written to experiments/results/exp2_materializations.csv
(the file is overwritten on each run).
Credentials are read from the [snowflake] section of .streamlit/secrets.toml in the repo root,
the same file the dashboard uses.
"""

import csv
import json
import subprocess
import sys
import time
from datetime import timedelta
from pathlib import Path

import snowflake.connector
import yaml

ROOT = Path(__file__).resolve().parents[1]
DBT_DIR = ROOT / "dbt" / "dbt_ws"
DBT = Path(sys.executable).parent / "dbt"
OUT = ROOT / "experiments" / "results" / "exp2_materializations.csv"

VARIANTS = ["view", "table", "incremental"]
REPS = 5
DAYS = 7  # days added in the update step
MODELS = ["fct_price_hourly", "fct_weather_hourly", "mart_price_weather"]
QUERIES = {
    "q_monthly_avg": (
        "select area_id, date_trunc('month', hour_utc), avg(price_sek_per_kwh) "
        "from core.fct_price_hourly group by 1, 2"
    ),
    "q_price_weather": (
        "select p.area_id, avg(p.price_sek_per_kwh), avg(w.temperature_c) "
        "from core.fct_price_hourly p "
        "join core.fct_weather_hourly w on p.area_id = w.area_id and p.hour_utc = w.hour_utc "
        "group by 1"
    ),
}


def dbt_run(variables: dict, full_refresh: bool) -> float:
    """Run the models and return the total build time in seconds (from run_results.json)."""
    cmd = [str(DBT), "run", "--select", *MODELS, "--vars", json.dumps(variables)]
    if full_refresh:
        cmd.append("--full-refresh")
    proc = subprocess.run(cmd, cwd=DBT_DIR, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.exit(proc.stdout[-3000:])
    results = json.loads((DBT_DIR / "target" / "run_results.json").read_text())["results"]
    return round(sum(r["execution_time"] for r in results), 2)


def query_ms(cur, sql: str) -> float:
    """Run a query and return Snowflake's TOTAL_ELAPSED_TIME in ms."""
    cur.execute(sql)
    cur.fetchall()
    query_id = cur.sfqid
    time.sleep(2)  
    cur.execute(
        "select total_elapsed_time from table(information_schema.query_history_by_session("
        "result_limit => 100)) where query_id = %s",
        (query_id,),
    )
    return float(cur.fetchone()[0])


def connect():
    """Connect with the same credentials as dbt (profile dbt_ws, default target)."""
    for folder in (DBT_DIR, Path.home() / ".dbt"):
        path = folder / "profiles.yml"
        if path.exists():
            profile = yaml.safe_load(path.read_text())["dbt_ws"]
            cfg = profile["outputs"][profile["target"]]
            keys = ("account", "user", "password", "role", "warehouse", "database")
            return snowflake.connector.connect(**{k: cfg[k] for k in keys if k in cfg})
    sys.exit("profiles.yml not found in dbt/dbt_ws or ~/.dbt")


def scalar(cur, sql: str):
    cur.execute(sql)
    return cur.fetchone()[0]


def main() -> None:
    conn = connect()
    cur = conn.cursor()
    cur.execute("alter session set use_cached_result = false")


    latest = scalar(
        cur,
        "select least((select max(hour_utc) from core.fct_price_hourly), "
        "(select max(hour_utc) from core.fct_weather_hourly))",
    )
    cutoff = (latest - timedelta(days=DAYS)).strftime("%Y-%m-%d %H:%M:%S")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    try:
        with OUT.open("w", newline="", encoding="utf-8") as f:
            writer = None
            for variant in VARIANTS:
                for rep in range(1, REPS + 1):
                    print(f"{variant}: {rep}/{REPS}", flush=True)
                    row = {"variant": variant, "rep": rep}
                    row["initial_build_s"] = dbt_run(
                        {"fct_mat": variant, "cutoff": cutoff}, full_refresh=True
                    )
                    row["update_build_s"] = dbt_run({"fct_mat": variant}, full_refresh=False)
                    row["rows_price"] = scalar(cur, "select count(*) from core.fct_price_hourly")
                    row["rows_weather"] = scalar(
                        cur, "select count(*) from core.fct_weather_hourly"
                    )
                    for name, sql in QUERIES.items():
                        row[f"{name}_ms"] = query_ms(cur, sql)
                    if writer is None:
                        writer = csv.DictWriter(f, fieldnames=list(row))
                        writer.writeheader()
                    writer.writerow(row)
                    f.flush()
    finally:
        print("Restoring default materialization (table)")
        dbt_run({}, full_refresh=True)
        conn.close()


if __name__ == "__main__":
    main()
