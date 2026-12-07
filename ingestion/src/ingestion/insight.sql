USE ROLE ENGINEER;
USE WAREHOUSE ELEC_WH;
USE DATABASE ELEC_DB;

select area, station_id, parameter,
       count(*) as n, min(observed_at) as first_obs, max(observed_at) as last_obs
from raw.smhi_observations
group by 1, 2, 3
order by 1, 3;

select area, count(*) as n, min(time_start) as first_ts, max(time_start) as last_ts
from raw.elpris_prices
group by 1;


-- Controlling if all data was extracted

select area, count(*) as n, min(time_start) as first_ts, max(time_start) as last_ts
from raw.elpris_prices group by 1 order by 1;

select rows_per_day, count(*) as antal_dagar
from (select area, to_date(convert_timezone('Europe/Stockholm', time_start)) as dag, count(*) as rows_per_day
      from raw.elpris_prices group by 1, 2)
group by 1 order by 1;

select area, station_id, parameter, count(*) as n, min(observed_at) as first_obs, max(observed_at) as last_obs
from raw.smhi_observations group by 1, 2, 3 order by 1, 3;