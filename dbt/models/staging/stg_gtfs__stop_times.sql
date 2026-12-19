select
 trip_id,
 stop_id,
 stop_sequence,
 arrival_time as scheduled_arrival_text,
 split_part(arrival_time, ':', 1)::int * 3600
 + split_part(arrival_time, ':', 2)::int * 60
 + split_part(arrival_time, ':', 3)::int as scheduled_arrival_secs
from {{ source('raw', 'stop_times') }}
where arrival_time is not null
