with hours as (
    {{ dbt_utils.date_spine(
        datepart="hour",
        start_date="to_timestamp_ntz('2022-10-31 00:00:00')",
        end_date="dateadd(day, 3, current_date())"
    ) }}
),

with_local as (
    select
        date_hour as hour_utc,
        convert_timezone('UTC', 'Europe/Stockholm', date_hour) as hour_local
    from hours
)

select
    hour_utc,
    hour_local,
    hour_local::date as date_local,
    year(hour_local) as year,
    month(hour_local) as month,
    dayofweekiso(hour_local) - 1 as weekday,   -- 0 = Monday
    hour(hour_local) as hour_of_day,           -- local hour
    dayofweekiso(hour_local) >= 6 as is_weekend
from with_local