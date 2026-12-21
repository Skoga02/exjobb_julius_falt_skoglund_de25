"""Experiment 3: how many injected data errors do the dbt tests catch?

For every error type the script clones the RAW tables into a scratch schema, injects errors,
builds the dbt project into scratch schemas (suffix _exp3) and runs all tests.
The real RAW, SRC, CORE and MARTS schemas are never touched.

Run from the repo root: uv run --package dbt python experiments/exp3_error_detection.py
"""

import csv
import json
import subprocess
import sys
from pathlib import Path

from exp2_materializations import DBT, DBT_DIR, connect

OUT = Path(__file__).resolve().parents[1] / "experiments" / "results" / "exp3_error_detection.csv"
VARS = {"raw_schema": "exp3_raw", "schema_suffix": "_exp3"}
SCHEMAS = ["exp3_raw", "src_exp3", "core_exp3", "marts_exp3"]
TABLES = ["elpris_prices", "smhi_observations"]

P = "exp3_raw.elpris_prices"
W = "exp3_raw.smhi_observations"
# About 20 rows spread evenly over the data: a fixed share of rows chosen by hash
SOME_P = "abs(hash(area, time_start)) % 8000 = 0"
SOME_W = "parameter = 'temperature' and abs(hash(area, observed_at)) % 7000 = 0"
# 20 missing hours in a row for SE3
GAP_P = (
    "area = 'SE3' and time_start >= '2024-06-01 00:00:00' and time_start < '2024-06-01 20:00:00'"
)
GAP_W = (
    "area = 'SE3' and observed_at >= '2024-06-01 00:00:00' and observed_at < '2024-06-01 20:00:00'"
)

SCENARIOS = {
    "baseline": None,
    "null_price": f"update {P} set sek_per_k_wh = null where {SOME_P}",
    "duplicate_rows": f"insert into {P} select * from {P} where {SOME_P}",
    "price_out_of_range": (
        f"update {P} set sek_per_k_wh = 50, eur_per_k_wh = 50 / exr where {SOME_P}"
    ),
    "price_sign_flip": (
        f"update {P} set sek_per_k_wh = -sek_per_k_wh, eur_per_k_wh = -eur_per_k_wh "
        f"where sek_per_k_wh > 0 and {SOME_P}"
    ),
    "missing_price_hours": f"delete from {P} where {GAP_P}",
    "wrong_area_code": f"update {P} set area = 'SE9' where {SOME_P}",
    "future_timestamp": f"update {P} set time_start = dateadd(year, 10, time_start) where {SOME_P}",
    "temperature_out_of_range": f"update {W} set value = 99 where {SOME_W}",
    "missing_weather_hours": f"delete from {W} where {GAP_W}",
}


def dbt(command: str) -> int:
    cmd = [str(DBT), command, "--vars", json.dumps(VARS)]
    proc = subprocess.run(cmd, cwd=DBT_DIR, capture_output=True, text=True)
    if proc.returncode > 1:  # 1 = a model or test failed, 2 = dbt itself crashed
        sys.exit(proc.stdout[-3000:] + proc.stderr[-1000:])
    return proc.returncode


def flagged_tests() -> dict[str, str]:
    """Tests that did not pass, as {test name: 'status, failing rows'}."""
    results = json.loads((DBT_DIR / "target" / "run_results.json").read_text())["results"]
    return {
        r["unique_id"].split(".")[2]: f"{r['status']}, {r.get('failures')}"
        for r in results
        if r["status"] != "pass"
    }


def main() -> None:
    conn = connect()
    cur = conn.cursor()
    rows, baseline = [], {}
    try:
        cur.execute("create schema if not exists exp3_raw")
        dbt("seed")
        for name, injection in SCENARIOS.items():
            print(name, flush=True)
            for table in TABLES:
                cur.execute(f"create or replace table exp3_raw.{table} clone raw.{table}")
            affected = 0
            if injection:
                cur.execute(injection)
                affected = cur.rowcount
            run_ok = dbt("run") == 0
            flagged = {}
            if run_ok:
                dbt("test")
                flagged = flagged_tests()
            if name == "baseline":
                baseline = flagged
            new = {t: s for t, s in flagged.items() if t not in baseline}
            rows.append(
                {
                    "scenario": name,
                    "rows_affected": affected,
                    "detected": bool(new) or not run_ok,
                    "tests_flagged": "; ".join(f"{t} [{s}]" for t, s in new.items()),
                }
            )
    finally:
        for schema in SCHEMAS:
            cur.execute(f"drop schema if exists {schema} cascade")
        conn.close()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    caught = sum(r["detected"] for r in rows[1:])
    print(f"Detected {caught} of {len(rows) - 1} error types. Results in {OUT}")


if __name__ == "__main__":
    main()
