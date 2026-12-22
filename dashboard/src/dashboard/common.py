import datetime as dt
import os

import pandas as pd
import snowflake.connector
import streamlit as st

NUMERIC = [
    "latitude",
    "longitude",
    "hour_of_day",
    "weekday",
    "price_sek_per_kwh",
    "temperature_c",
    "wind_speed_ms",
]


# One fixed color per price area, used in every chart (colorblind-safe palette by Paul Tol)
AREA_COLORS = {"SE1": "#0077BB", "SE2": "#33BBEE", "SE3": "#EE7733", "SE4": "#CC3311"}


def snowflake_params() -> dict:
    # Azure: SNOWFLAKE_* env vars. Local: .streamlit/secrets.toml
    env = {k[10:].lower(): v for k, v in os.environ.items() if k.startswith("SNOWFLAKE_")}
    return env or dict(st.secrets["snowflake"])


@st.cache_data(ttl=3600, show_spinner="Hämtar data från Snowflake...")
def load_data() -> pd.DataFrame:
    with snowflake.connector.connect(**snowflake_params()) as conn:
        df = conn.cursor().execute("select * from marts.mart_price_weather").fetch_pandas_all()
    df.columns = df.columns.str.lower()
    df[NUMERIC] = df[NUMERIC].apply(pd.to_numeric)  # Snowflake can return Decimal
    df["hour_local"] = pd.to_datetime(df["hour_local"])
    df["date_local"] = pd.to_datetime(df["date_local"])
    df["has_weather"] = df["has_weather"].astype(bool)
    return df


def filter_data(df: pd.DataFrame, key: str) -> pd.DataFrame:
    """Area and period filters at the top of the page. `key` keeps each page's widgets apart."""
    names = df.drop_duplicates("area_id").set_index("area_id")["area_name"].sort_index()
    first_day, last_day = df["date_local"].min().date(), df["date_local"].max().date()
    start = max(first_day, last_day - dt.timedelta(days=365))

    left, right = st.columns(2)
    areas = left.multiselect(
        "Elområde",
        list(names.index),
        list(names.index),
        format_func=lambda a: f"{a} {names[a]}",
        key=f"{key}_areas",
    )
    period = right.date_input(
        "Period",
        (start, last_day),
        min_value=first_day,
        max_value=last_day,
        key=f"{key}_period",
    )

    if len(period) != 2:  # only the first date is picked so far
        st.stop()
    in_period = df["date_local"].between(pd.Timestamp(period[0]), pd.Timestamp(period[1]))
    d = df[df["area_id"].isin(areas) & in_period]
    if d.empty:
        st.stop()
    return d
