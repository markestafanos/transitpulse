select
 {{ dbt_utils.generate_surrogate_key(['service_date', 'trip_id', 'stop_sequence']) }} as
trip_stop_key,
 *
from {{ ref('stg_gtfs_rt__trip_updates') }}
qualify row_number() over (
 partition by service_date, trip_id, stop_sequence
 order by feed_ts desc
) = 1
