# TransitPulse results

## Day 2: timetable load (2026-12-16)
| Table | Rows |
|---|---|
| ROUTES | 5,844 |
| STOPS | 37,759 |
| TRIPS | 91,922 |
| STOP_TIMES | 3,649,727 |

## Day 2: live feed load (2026-12-17)
| Snapshot file | Rows | Active trips |
|---|---|---|
| trip_updates_1797474151.json.gz | 125,127 | 3,452 |
| trip_updates_1797475411.json.gz | 133,232 | 3,765 |
| trip_updates_1797475501.json.gz | 136,608 | 3,887 |
| **Total** | **394,967** | |

Idempotency check: running realtime_copy.py a second time loaded 0 rows (COPY INTO load history skipped the 3 files).

## Day 4: dbt staging and intermediate (2026-12-19)
| Model | Rows | Change |
|---|---|---|
| RAW.TRIP_UPDATES (all predictions) | 8,831,666 | |
| stg_gtfs_rt__trip_updates (scheduled trips and stops only) | 7,039,270 | -20% (added/cancelled trips, skipped stops removed) |
| int_stop_arrivals (latest prediction per trip and stop) | 966,314 | 7.3x fewer than staged |

Deduplication: int_stop_arrivals keeps the last prediction per service day, trip and stop
sequence (ROW_NUMBER + QUALIFY), collapsing the repeated 5-minute snapshots.
