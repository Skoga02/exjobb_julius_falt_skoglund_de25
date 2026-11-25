with raw_observations as (select * from {{ source('raw', 'smhi_observations') }})

select
    area,
    station_id,
    parameter,
    observed_at,
    value,
    quality as quality_flag,
    period as source_period,
    _dlt_load_id
from raw_observations