"""Experiment 1: full load (replace) vs incremental load (merge) with dlt.

Loads into the scratch schemas EXP1_FULL and EXP1_INC, never into RAW.
  full:        replace load of the whole period, timed.
  incremental: the full result is cloned, the last DAYS days are deleted, and a merge load
               starting from the latest loaded day is timed (a daily update).

Run from anywhere: uv run --package ingestion python experiments/exp1_load_strategies.py
"""

import csv
import os
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "experiments" / "results" / "exp1_load_strategies.csv"
# dlt reads credentials from .dlt in the working directory, so this must run before dlt is imported
os.chdir(ROOT / "ingestion" / "src" / "ingestion")

import dlt  # noqa: E402

from ingestion import simple_ingest as si  # noqa: E402

START = si.DEFAULT_START  # use a recent date for a quick trial run
REPS = 3
DAYS = 7  # days added in the incremental update
FULL, INC = "exp1_full", "exp1_inc"
# table: (time column, primary key)
TABLES = {
    "elpris_prices": ("time_start", ["area", "time_start"]),
    "smhi_observations": ("observed_at", ["station_id", "parameter", "observed_at"]),
}

requests_made = [0]
lock = threading.Lock()
original_get = si.http.get


def counted_get(*args, **kwargs):
    with lock:
        requests_made[0] += 1
    return original_get(*args, **kwargs)


si.http.get = counted_get


def load(pipeline, start_prices, start_smhi, merge: bool) -> tuple[float, int]:
    """Run the pipeline and return (seconds, number of API requests)."""
    prices, smhi = si.elpris_prices(start_prices), si.smhi_observations(start_smhi)
    if merge:
        prices.apply_hints(write_disposition="merge", primary_key=TABLES["elpris_prices"][1])
        smhi.apply_hints(write_disposition="merge", primary_key=TABLES["smhi_observations"][1])
    requests_made[0] = 0
    start = time.perf_counter()
    pipeline.run([prices, smhi])
    return round(time.perf_counter() - start, 1), requests_made[0]


def table_counts(client, dataset: str) -> list[int]:
    return [client.execute_sql(f"select count(*) from {dataset}.{t}")[0][0] for t in TABLES]


def key_differences(client) -> int:
    """Keys that exist in only one of the two datasets (should be close to 0)."""
    total = 0
    for table, (_, keys) in TABLES.items():
        cols = ", ".join(keys)
        for a, b in ((FULL, INC), (INC, FULL)):
            sql = f"select {cols} from {a}.{table} except select {cols} from {b}.{table}"
            total += client.execute_sql(f"select count(*) from ({sql})")[0][0]
    return total


def result(variant, rep, seconds, n_requests, counts, differences="") -> dict:
    return {
        "variant": variant,
        "rep": rep,
        "seconds": seconds,
        "requests": n_requests,
        "rows_price": counts[0],
        "rows_smhi": counts[1],
        "key_differences": differences,
    }


def main() -> None:
    rows = []
    for rep in range(1, REPS + 1):
        print(f"repetition {rep}/{REPS}: full load", flush=True)
        full = dlt.pipeline("exp1_full", destination="snowflake", dataset_name=FULL)
        seconds, n_requests = load(full, START, START, merge=False)
        with full.sql_client() as client:
            counts = table_counts(client, FULL)
        rows.append(result("full", rep, seconds, n_requests, counts))

        print(f"repetition {rep}/{REPS}: incremental load", flush=True)
        inc = dlt.pipeline("exp1_inc", destination="snowflake", dataset_name=INC)
        with inc.sql_client() as client:
            starts = []
            for table, (column, _) in TABLES.items():
                inc_table = f"{INC}.{table}"
                client.execute_sql(f"create or replace table {inc_table} clone {FULL}.{table}")
                cutoff = f"dateadd(day, -{DAYS}, current_date())"
                client.execute_sql(f"delete from {inc_table} where {column} >= {cutoff}")
                latest = client.execute_sql(f"select max({column})::date from {inc_table}")
                starts.append(latest[0][0])
        seconds, n_requests = load(inc, starts[0], starts[1], merge=True)
        with inc.sql_client() as client:
            counts = table_counts(client, INC)
            differences = key_differences(client)
        rows.append(result("incremental", rep, seconds, n_requests, counts, differences))

        OUT.parent.mkdir(parents=True, exist_ok=True)
        with OUT.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
    print(f"Done. Results in {OUT}. Drop the schemas {FULL} and {INC} when you are finished.")


if __name__ == "__main__":
    main()
