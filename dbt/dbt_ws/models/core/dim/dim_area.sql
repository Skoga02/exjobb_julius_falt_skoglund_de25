with area_stations as (select * from {{ ref('area_stations') }})

select
    area_id,
    area_name,
    station_id,
    station_name,
    latitude,
    longitude
from area_stations
