"""
Builds seeds/area_stations.csv from SMHI's own station list.

"""

import csv
import requests

SMHI = "https://opendata-download-metobs.smhi.se/api/version/1.0"

AREAS = {
    "SE1": ("Luleå", 162860),
    "SE2": ("Sundsvall", 127310),
    "SE3": ("Stockholm", 97400),
    "SE4": ("Malmö", 52350),
}

# Parameter 1 (temperature) lists every station with name and coordinates
stations = {
    s["id"]: s
    for s in requests.get(f"{SMHI}/parameter/1.json", timeout=30).json()["station"]
}

with open("seeds/area_stations.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(
        ["area_id", "area_name", "station_id", "station_name", "latitude", "longitude"]
    )
    for area_id, (area_name, station_id) in AREAS.items():
        s = stations[station_id]
        w.writerow(
            [area_id, area_name, station_id, s["name"], s["latitude"], s["longitude"]]
        )
        print(area_id, station_id, s["name"], s["latitude"], s["longitude"])
