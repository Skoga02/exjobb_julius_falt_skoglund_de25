with src_observations as (select * from {{ ref('src_smhi') }}),

observations_utc as (
    select
        area,
        date_trunc('hour', convert_timezone('UTC', observed_at)::timestamp_ntz) as hour_utc,
        parameter,
        value,
        quality_flag
    from src_observations
)

select
    area as area_id,
    hour_utc,
    max(case when parameter = 'temperature' then value end) as temperature_c,
    max(case when parameter = 'wind_speed' then value end) as wind_speed_ms,
    max(case when quality_flag = 'Y' then 1 else 0 end) = 1 as is_suspect
from observations_utc
group by area, hour_utc