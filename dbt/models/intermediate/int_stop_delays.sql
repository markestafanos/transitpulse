{{ config(
    materialized='incremental',
    unique_key='trip_stop_key',
    incremental_strategy='merge',
    cluster_by=['service_date']
) }}

with arrivals as (
    -- only stops the bus has already passed: their latest prediction is older
    -- than the newest snapshot, so the stop has dropped out of the feed
    select *
    from {{ ref('int_stop_arrivals') }}
    where feed_ts < (select max(feed_ts) from {{ ref('int_stop_arrivals') }})
    {% if is_incremental() %}
      -- only yesterday and today can still change: a bus after midnight still
      -- belongs to yesterday's service, and stops only count once the bus has passed
      and service_date >= (select dateadd(day, -1, max(service_date)) from {{ this }})
    {% endif %}
),

matched as (
    select
        a.trip_stop_key,
        a.service_date,
        a.trip_id,
        s.route_id,
        a.stop_id,
        a.stop_sequence,
        -- schedule = midnight of the service day + seconds (handles times past 24:00)
        dateadd(second, s.scheduled_arrival_secs, a.service_date::timestamp_ntz) as scheduled_arrival_at,
        a.predicted_arrival_at,
        a.reported_delay_secs,
        a.loaded_at
    from arrivals a
    join {{ ref('int_scheduled_stop_times') }} s
      on a.trip_id = s.trip_id
     and a.stop_sequence = s.stop_sequence
),

delays as (
    select
        *,
        -- use the arrival time if the feed sent one, otherwise the feed's own delay
        coalesce(datediff(second, scheduled_arrival_at, predicted_arrival_at),
                 reported_delay_secs) as delay_secs
    from matched
)

select
    trip_stop_key,
    service_date,
    trip_id,
    route_id,
    stop_id,
    stop_sequence,
    scheduled_arrival_at,
    predicted_arrival_at,
    delay_secs,
    delay_secs / 60.0                                                     as delay_minutes,
    abs(delay_secs / 60.0) <= {{ var('on_time_threshold_minutes') }}       as is_on_time,
    delay_secs / 60.0 between -60 and 180                                 as is_plausible,
    loaded_at
from delays
