"""TransitPulse ingestion: daily timetable, 5-minute live feed, hourly load."""
import os
import sys

import pendulum
from airflow.sdk import dag, task

sys.path.insert(0, "/usr/local/airflow/include/ingestion")  # so tasks can import our scripts

SYDNEY = pendulum.timezone("Australia/Sydney")
DEFAULTS = {"retries": 2, "retry_delay": pendulum.duration(minutes=1)}


@dag(schedule="0 4 * * *", start_date=pendulum.datetime(2026, 12, 1, tz=SYDNEY),
     catchup=False, default_args=DEFAULTS, tags=["transitpulse"])
def tp_static_daily():
    """4 am Sydney: reload the bus timetable."""
    @task
    def load_timetable():
        os.chdir("/tmp")
        import static_load
        static_load.main()
    load_timetable()


@dag(schedule="*/5 * * * *", start_date=pendulum.datetime(2026, 12, 1, tz=SYDNEY),
     catchup=False, max_active_runs=1, default_args=DEFAULTS, tags=["transitpulse"])
def tp_realtime_poll():
    """Every 5 minutes: grab the live feed and stage it."""
    @task
    def poll_feed():
        os.chdir("/tmp")
        import realtime_poll
        realtime_poll.main()
    poll_feed()


@dag(schedule="5 * * * *", start_date=pendulum.datetime(2026, 12, 1, tz=SYDNEY),
     catchup=False, max_active_runs=1, default_args=DEFAULTS, tags=["transitpulse"])
def tp_realtime_hourly():
    """5 past every hour: load all staged feed files into RAW.TRIP_UPDATES."""
    @task
    def copy_into_raw():
        import realtime_copy
        realtime_copy.main()
    copy_into_raw()


tp_static_daily()
tp_realtime_poll()
tp_realtime_hourly()
