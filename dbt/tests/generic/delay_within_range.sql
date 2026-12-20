{% test delay_within_range(model, column_name, min_minutes=-60, max_minutes=180) %}

-- Returns every row whose delay is impossible for a real bus.
-- These are almost always matching problems, not real events.
select *
from {{ model }}
where {{ column_name }} < {{ min_minutes }}
   or {{ column_name }} > {{ max_minutes }}

{% endtest %}
