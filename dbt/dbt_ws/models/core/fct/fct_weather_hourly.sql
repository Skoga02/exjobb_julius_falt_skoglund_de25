with src_observations as (select * from {{ ref('src_smhi') }}),

observations_utc as (
    select
        area,
        date_trunc('hour', convert_timezone('UTC', observed_at)::timestamp_ntz) as hour_utc,
        parameter,
        value,
        quality_flag
    from src_observations
),

-- Only used by experiments/exp2_materializations.py (cutoff var and incremental runs)
filtered as (
    select * from observations_utc
    where 1 = 1
    {% if var('cutoff', none) %}
        and hour_utc <= '{{ var("cutoff") }}'
    {% endif %}
    {% if is_incremental() %}
        and hour_utc > (select max(hour_utc) from {{ this }})
    {% endif %}
)

select
    area as area_id,
    hour_utc,
    max(case when parameter = 'temperature' then value end) as temperature_c,
    max(case when parameter = 'wind_speed' then value end) as wind_speed_ms,
    max(case when quality_flag = 'Y' then 1 else 0 end) = 1 as is_suspect
from filtered
group by area, hour_utc
