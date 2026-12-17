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
