{{ config(severity='warn') }}

-- Warns if fewer than 90 % of the price hours have weather.
-- Expected: about 98 %, since weather has 0.8 % missing hours plus the days after the last load.

select *
from (
    select count_if(has_weather) / count(*) as share_with_weather
    from {{ ref('mart_price_weather') }}
)
where share_with_weather < 0.97