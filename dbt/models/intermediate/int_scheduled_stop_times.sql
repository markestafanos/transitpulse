select
 st.trip_id,
 st.stop_id,
 st.stop_sequence,
 st.scheduled_arrival_secs,
 t.route_id,
 t.direction_id,
 t.trip_headsign
from {{ ref('stg_gtfs__stop_times') }} st
join {{ ref('stg_gtfs__trips') }} t
 on st.trip_id = t.trip_id
