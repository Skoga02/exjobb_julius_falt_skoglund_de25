"""
Enkel dlt-pipeline: hämtar ALL data (elpris + SMHI) till Snowflake
och ersätter tabellerna varje körning.

  python simple_ingest.py                          # hela perioden (från 2022-11-01)
  python simple_ingest.py --start 2026-10-01       # liten testkörning
  python simple_ingest.py --list-stations Malmö    # hitta SMHI-stationer
"""

import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

import dlt
from dlt.sources.helpers.requests import Client

DEFAULT_START = date(2022, 11, 1)  # elprisetjustnu.se har data från och med 1 nov 2022
AREAS = ["SE1", "SE2", "SE3", "SE4"]
SMHI = "https://opendata-download-metobs.smhi.se/api/version/1.0"
PARAMETERS = {"temperature": 1, "wind_speed": 4}  # verifierat mot SMHI:s parameterlista

# En väderstation per elområde (alla aktiva, hämtade från --list-stations).
STATIONS = {
    "SE1": 162860,  # Luleå-Kallax Flygplats (mätt sedan 1945)
    "SE2": 127310,  # Sundsvall-Timrå Flygplats (mätt sedan 1955)
    "SE3": 97400,  # Stockholm-Arlanda Flygplats (mätt sedan 2008)
    "SE4": 52350,  # Malmö A (mätt sedan 1990, i stan; Sturup 53300 ligger utanför)
}

http = Client(raise_for_status=False, request_max_attempts=5, request_backoff_factor=1.5)


def ts_to_date(ms):
    return datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date()


@dlt.resource(name="elpris_prices", write_disposition="replace")
def elpris_prices(start):
    def fetch(task):
        area, day = task
        r = http.get(
            f"https://www.elprisetjustnu.se/api/v1/prices/{day:%Y}/{day:%m-%d}_{area}.json"
        )
        if r.status_code == 404:  # ej publicerad
            return []
        r.raise_for_status()
        return [{**row, "area": area} for row in r.json()]

    days = (date.today() - start).days + 2  # inkl. imorgon
    tasks = [(a, start + timedelta(d)) for d in range(days) for a in AREAS]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for rows in pool.map(fetch, tasks):
            if rows:
                yield rows


def archive_rows(text):
    """corrected-archive är CSV med metadata före rubrikraden som börjar med 'Datum;'."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("Datum;")) + 1
    for row in csv.reader(lines[start:], delimiter=";"):
        if len(row) >= 4 and row[0]:
            ts = datetime.fromisoformat(f"{row[0]}T{row[1]}").replace(tzinfo=timezone.utc)
            yield ts, (float(row[2]) if row[2] else None), row[3]


def latest_rows(js):
    for v in js.get("value", []):
        ts = datetime.fromtimestamp(v["date"] / 1000, tz=timezone.utc)
        yield (
            ts,
            (float(v["value"]) if v.get("value") not in (None, "") else None),
            v.get("quality", ""),
        )


@dlt.resource(name="smhi_observations", write_disposition="replace")
def smhi_observations(start):
    since = datetime.combine(start, datetime.min.time(), tzinfo=timezone.utc)
    for area, station in STATIONS.items():
        for name, pid in PARAMETERS.items():
            base = f"{SMHI}/parameter/{pid}/station/{station}/period"
            seen = set()
            # Arkivet först (kvalitetskontrollerat, till för ca 3 mån sedan),
            # sedan senaste månaderna
            for period, ext in [("corrected-archive", "csv"), ("latest-months", "json")]:
                r = http.get(f"{base}/{period}/data.{ext}")
                if r.status_code == 404:
                    continue
                r.raise_for_status()
                rows = archive_rows(r.text) if ext == "csv" else latest_rows(r.json())
                batch = []
                for ts, value, quality in rows:
                    if ts < since or ts in seen:
                        continue
                    seen.add(ts)
                    batch.append(
                        {
                            "station_id": station,
                            "area": area,
                            "parameter": name,
                            "observed_at": ts,
                            "value": value,
                            "quality": quality,
                            "period": period,
                        }
                    )
                yield batch
            if not seen:
                print(
                    f"[VARNING] ingen data för {area} {name} (station {station})"
                    " - saknar stationen parametern?"
                )


def list_stations(text):
    """Lista stationer vars namn innehåller text, och vilka av våra parametrar de har."""
    by_param = {
        name: {s["id"]: s for s in http.get(f"{SMHI}/parameter/{pid}.json").json()["station"]}
        for name, pid in PARAMETERS.items()
    }
    for sid, s in by_param["temperature"].items():
        if text.lower() in s["name"].lower():
            has = "  ".join(
                f"{n}={'ja' if sid in stations else 'NEJ'}" for n, stations in by_param.items()
            )
            print(
                f"{sid:>7}  {s['name']:<35} active={s['active']}  "
                f"{ts_to_date(s['from'])} -> {ts_to_date(s['to'])}  {has}"
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument(
        "--start",
        type=date.fromisoformat,
        default=DEFAULT_START,
        help="YYYY-MM-DD (default 2022-11-01)",
    )
    p.add_argument("--list-stations", metavar="NAMN")
    a = p.parse_args()
    if a.list_stations:
        list_stations(a.list_stations)
    else:
        pipeline = dlt.pipeline("elpris_smhi", destination="snowflake", dataset_name="raw")
        print(pipeline.run([elpris_prices(a.start), smhi_observations(a.start)]))
