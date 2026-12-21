with src_prices as (select * from {{ ref('src_elprices') }}),

prices_utc as (
    select
        area,
        date_trunc('hour', convert_timezone('UTC', time_start)::timestamp_ntz) as hour_utc,
        price_sek_per_kwh,
        price_eur_per_kwh,
        exchange_rate
    from src_prices
),

-- Only used by experiments/exp2_materializations.py (cutoff var and incremental runs)
filtered as (
    select * from prices_utc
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
    avg(price_sek_per_kwh) as price_sek_per_kwh,
    avg(price_eur_per_kwh) as price_eur_per_kwh,
    avg(exchange_rate) as exchange_rate,
    count(*) as source_intervals
from filtered
group by area, hour_utc
