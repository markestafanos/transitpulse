{{ config(materialized='table') }}

with delays as (
    select * from {{ ref('int_stop_delays') }}
    where is_plausible                 -- bad matches never reach the dashboard
),

by_hour as (
    select
        route_id,
        service_date,
        hour(scheduled_arrival_at)        as arrival_hour,
        count(*)                          as stop_arrivals,
        count_if(is_on_time)              as on_time_arrivals,
        round(avg(delay_minutes), 2)      as avg_delay_minutes,
        round(median(delay_minutes), 2)   as median_delay_minutes,
        max(loaded_at)                    as last_loaded_at
    from delays
    group by 1, 2, 3
)

select
    b.route_id,
    r.route_short_name,
    r.route_long_name,
    b.service_date,
    b.arrival_hour,
    b.stop_arrivals,
    b.on_time_arrivals,
    round(100 * b.on_time_arrivals / b.stop_arrivals, 1) as on_time_pct,
    b.avg_delay_minutes,
    b.median_delay_minutes,
    b.last_loaded_at
from by_hour b
left join {{ ref('dim_routes') }} r
  on b.route_id = r.route_id
 and b.service_date between r.valid_from and r.valid_to   -- the route as it was that day
