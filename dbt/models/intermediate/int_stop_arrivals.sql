{{ config(
    materialized='incremental',
    unique_key='trip_stop_key',
    incremental_strategy='merge',
    cluster_by=['service_date']
) }}

with updates as (
    select *
    from {{ ref('stg_gtfs_rt__trip_updates') }}
    {% if is_incremental() %}
      {% if execute %}
        {% set cutoff = run_query("select max(feed_ts) - 172800 from " ~ this).columns[0].values()[0] %}
      {% else %}
        {% set cutoff = 0 %}
      {% endif %}
    -- only snapshots from the last 2 days: any bus-stop with a newer prediction is in
    -- this window, and its latest prediction replaces the old row in the merge
    where feed_ts >= {{ cutoff }}
    {% endif %}
)

select
    {{ dbt_utils.generate_surrogate_key(['service_date', 'trip_id', 'stop_sequence']) }} as trip_stop_key,
    *
from updates
qualify row_number() over (
    partition by service_date, trip_id, stop_sequence
    order by feed_ts desc
) = 1
