import streamlit as st
from common import filter_data, load_data

COLUMNS = [
    "area_id",
    "area_name",
    "hour_local",
    "price_sek_per_kwh",
    "price_eur_per_kwh",
    "exchange_rate",
    "source_intervals",
    "temperature_c",
    "wind_speed_ms",
    "is_suspect",
    "has_weather",
]

st.title("Rådata")
st.caption("Timrader från marts.mart_price_weather, en rad per elområde och timme.")

d = filter_data(load_data(), "raw_data")
st.caption(f"{len(d):,} rader")
st.dataframe(
    d.sort_values(["hour_local", "area_id"], ascending=[False, True])[COLUMNS],
    hide_index=True,
    width="stretch",
)
