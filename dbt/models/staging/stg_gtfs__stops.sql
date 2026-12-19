select
 stop_id,
 stop_name,
 stop_lat,
 stop_lon,
 parent_station,
 wheelchair_boarding,
 loaded_at
from {{ source('raw', 'stops') }}
