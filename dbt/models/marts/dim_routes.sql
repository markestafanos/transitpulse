select
    route_id,
    route_short_name,
    route_long_name,
    -- the first version we ever saw counts as valid from the start of the data
    case when row_number() over (partition by route_id order by dbt_valid_from) = 1
         then '1900-01-01'::date
         else dbt_valid_from::date end                                   as valid_from,
    -- ends the day before the next version starts, so two versions never overlap
    coalesce(dateadd(day, -1, dbt_valid_to::date), '9999-12-31'::date)   as valid_to,
    dbt_valid_to is null                                                 as is_current
from {{ ref('snap_routes') }}
