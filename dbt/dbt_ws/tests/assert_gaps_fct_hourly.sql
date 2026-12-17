{{ config(severity='warn') }}

-- Warns if more than 2 % of the hours between an area's first and last observation are missing.
-- EDA showed 0.8 % missing hours overall, concentrated in a few station outages.

select
    area_id,
    count(*) as actual_hours,
    datediff(hour, min(hour_utc), max(hour_utc)) + 1 as expected_hours
from {{ ref('fct_weather_hourly') }}
group by area_id
having (expected_hours - actual_hours) / expected_hours > 0.02