{% docs on_time %}
A stop arrival is **on time** when the bus arrives within 5 minutes of its
scheduled time, early or late (absolute delay of 5 minutes or less).
Early arrivals outside 5 minutes count as not on time, because passengers
miss early buses. The threshold is the `on_time_threshold_minutes` variable
in dbt_project.yml, so changing the definition changes every model at once.
Arrivals more than 1 hour early or 3 hours late are treated as bad matches
and excluded (see the delay_within_range test).
{% enddocs %}
