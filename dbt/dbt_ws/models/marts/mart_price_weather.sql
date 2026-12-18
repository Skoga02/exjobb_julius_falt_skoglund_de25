-- One row per price area and hour (UTC): price joined with weather, plus the area and time attributes
-- the dashboard needs. All joins happen here, the core models stay clean.
-- Prices run until tomorrow, weather only until the last load, so has_weather is false for those hours
-- and for hours when the station reported nothing.

with prices as (select * from {{ ref('fct_price_hourly') }}),

weather as (select * from {{ ref('fct_weather_hourly') }}),

areas as (select * from {{ ref('dim_area') }}),

datetimes as (select * from {{ ref('dim_datetime') }})

select
    prices.area_id,
    areas.area_name,
    areas.latitude,
    areas.longitude,
    prices.hour_utc,
    datetimes.hour_local,
    datetimes.date_local,
    datetimes.year,
    datetimes.month,
    datetimes.weekday,
    datetimes.hour_of_day,
    datetimes.is_weekend,
    prices.price_sek_per_kwh,
    prices.price_eur_per_kwh,
    prices.exchange_rate,
    prices.source_intervals,
    weather.temperature_c,
    weather.wind_speed_ms,
    coalesce(weather.is_suspect, false) as is_suspect,
    weather.hour_utc is not null as has_weather
from prices
left join weather
    on prices.area_id = weather.area_id
    and prices.hour_utc = weather.hour_utc
inner join areas
    on prices.area_id = areas.area_id
inner join datetimes
    on prices.hour_utc = datetimes.hour_utc