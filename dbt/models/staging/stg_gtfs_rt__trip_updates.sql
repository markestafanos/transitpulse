select
 trip_id,
 route_id,
 vehicle_id,
 try_to_date(start_date, 'YYYYMMDD') as service_date,
 stop_sequence,
 stop_id,
 feed_ts,
 convert_timezone('UTC', 'Australia/Sydney', to_timestamp_ntz(feed_ts)) as feed_at,
 case when arrival_time > 0
 then convert_timezone('UTC', 'Australia/Sydney', to_timestamp_ntz(arrival_time))
 end as predicted_arrival_at,
 arrival_delay as reported_delay_secs,
 loaded_at
from {{ source('raw', 'trip_updates') }}
where trip_relationship = 'SCHEDULED' -- skip ADDED and CANCELED trips
 and stop_relationship = 'SCHEDULED' -- skip SKIPPED and NO_DATA stops
{% if target.name == 'ci' %}
 and start_date >= to_char(current_date - 1, 'YYYYMMDD') -- CI: last 2 days only
{% endif %}
