-- Fails if any area is missing hours between its first and last hour (UTC).
-- Works on UTC, so daylight saving days (23/25 hours) are not a problem.

select
    area_id,
    count(*) as actual_hours,
    datediff(hour, min(hour_utc), max(hour_utc)) + 1 as expected_hours
from {{ ref('fct_price_hourly') }}
group by area_id
having count(*) != datediff(hour, min(hour_utc), max(hour_utc)) + 1