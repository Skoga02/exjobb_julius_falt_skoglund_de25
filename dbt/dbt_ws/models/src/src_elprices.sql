with raw_prices as (select * from {{ source('raw', 'elpris_prices') }})

select
    area,
    time_start,
    sek_per_k_wh as price_sek_per_kwh,
    eur_per_k_wh as price_eur_per_kwh,
    exr as exchange_rate,
    _dlt_load_id
from raw_prices