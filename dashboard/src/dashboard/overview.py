import pandas as pd
import streamlit as st
from common import AREA_COLORS, filter_data, load_data

GRANULARITY = {"Timme": "h", "Dag": "D", "Vecka": "W", "Månad": "MS"}
WEEKDAYS = ["Mån", "Tis", "Ons", "Tors", "Fre", "Lör", "Sön"]


def price_to_color(values: pd.Series) -> list[str]:
    """Green (cheap) to red (expensive) as hex colors, relative to the selected areas."""
    low, high = values.min(), values.max()
    share = (values - low) / (high - low) if high > low else values * 0 + 0.5
    start, end = (46, 125, 50), (198, 40, 40)

    def blend(s: float) -> str:
        return "#" + "".join(f"{round(start[i] + (end[i] - start[i]) * s):02x}" for i in range(3))

    return [blend(s) for s in share]


df = load_data()

st.title("Elpriser och väder")
st.caption("Timpriser (SEK/kWh) och väder per elområde. Väder från en SMHI-station per område.")

d = filter_data(df, "overview")

# Key figures
price = d["price_sek_per_kwh"]
k1, k2, k3, k4 = st.columns(4)
k1.metric("Genomsnittspris", f"{price.mean():.2f} kr/kWh")
k2.metric("Högsta timpris", f"{price.max():.2f} kr/kWh")
k3.metric("Lägsta timpris", f"{price.min():.2f} kr/kWh")
k4.metric("Timmar med negativt pris", f"{(price < 0).mean():.1%}")

# Price over time
st.subheader("Pris över tid")
granularity = st.radio("Upplösning", list(GRANULARITY), index=1, horizontal=True)
over_time = d.groupby(["area_id", pd.Grouper(key="hour_local", freq=GRANULARITY[granularity])])
prices = over_time["price_sek_per_kwh"].mean().unstack("area_id")
st.line_chart(prices, color=[AREA_COLORS[a] for a in prices.columns], y_label="kr/kWh")

# Map and table
st.subheader("Karta")
stations = d.groupby(["area_id", "area_name", "latitude", "longitude"], as_index=False).agg(
    avg_price=("price_sek_per_kwh", "mean"), avg_temp=("temperature_c", "mean")
)
top = stations["avg_price"].max()
stations["size"] = 30000 + 90000 * (stations["avg_price"] / top if top > 0 else 0)
color_by = st.radio("Färg på kartan", ["Elområde", "Pris"], horizontal=True)
if color_by == "Elområde":
    stations["color"] = stations["area_id"].map(AREA_COLORS)
else:
    stations["color"] = price_to_color(stations["avg_price"])

map_col, table_col = st.columns([2, 1])
map_col.map(stations, latitude="latitude", longitude="longitude", size="size", color="color")
table_col.dataframe(
    stations[["area_id", "area_name", "avg_price", "avg_temp"]].rename(
        columns={
            "area_id": "Område",
            "area_name": "Station",
            "avg_price": "Snittpris (kr/kWh)",
            "avg_temp": "Snitt temp (°C)",
        }
    ),
    hide_index=True,
    column_config={
        "Snittpris (kr/kWh)": st.column_config.NumberColumn(format="%.2f"),
        "Snitt temp (°C)": st.column_config.NumberColumn(format="%.1f"),
    },
)
table_col.caption(
    "Cirkelns storlek visar snittpriset. "
    + ("Färgen visar elområde." if color_by == "Elområde" else "Grönt är billigt och rött dyrt.")
)

# Patterns over the day and week
st.subheader("Mönster")
left, right = st.columns(2)
by_hour = d.groupby(["hour_of_day", "area_id"])["price_sek_per_kwh"].mean().unstack()
left.caption("Snittpris per timme på dygnet (lokal tid)")
left.line_chart(
    by_hour, color=[AREA_COLORS[a] for a in by_hour.columns], x_label="timme", y_label="kr/kWh"
)

by_weekday = d.groupby(["weekday", "area_id"])["price_sek_per_kwh"].mean().unstack()
by_weekday.index = [WEEKDAYS[int(i)] for i in by_weekday.index]
right.caption("Snittpris per veckodag")
right.bar_chart(
    by_weekday, color=[AREA_COLORS[a] for a in by_weekday.columns], y_label="kr/kWh", stack=False
)

# Price vs temperature (daily averages)
st.subheader("Pris och temperatur")
daily = (
    d[d["has_weather"]]
    .groupby(["area_id", "date_local"], as_index=False)
    .agg(price=("price_sek_per_kwh", "mean"), temperature=("temperature_c", "mean"))
    .dropna()
)
area_ids = sorted(daily["area_id"].unique())
wide = daily.assign(**{a: daily["price"].where(daily["area_id"] == a) for a in area_ids})
st.scatter_chart(
    wide,
    x="temperature",
    y=area_ids,
    color=[AREA_COLORS[a] for a in area_ids],
    x_label="Dygnsmedel temperatur (°C)",
    y_label="Dygnsmedel pris (kr/kWh)",
)
corr = {a: g["temperature"].corr(g["price"]) for a, g in daily.groupby("area_id")}
st.caption(
    "Korrelation mellan dygnsmedel för temperatur och pris: "
    + ", ".join(f"{a} {c:.2f}" for a, c in corr.items())
)

# Freshness
latest_price = df["hour_local"].max()
latest_weather = df.loc[df["has_weather"], "hour_local"].max()
st.caption(
    f"Senaste pris: {latest_price:%Y-%m-%d %H:%M}. "
    f"Senaste väder: {latest_weather:%Y-%m-%d %H:%M}. Data cachas i en timme."
)
