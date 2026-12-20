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

## Day 7: performance, before and after

| Measure | v1 (views + full rebuild) | v2 (incremental + clustering) |
|---|---|---|
| Hourly build | 4.73 s (fct only, on views) | 13.69 s (3 incremental models, 2-day lookback) |
| RAW.TRIP_UPDATES read per build | all 13.1M rows, 31/31 partitions | only snapshots after the cutoff (`feed_ts >= <2 days ago>`) |
| One-day dashboard query: partitions | 41 of 58 | **7 of 17** |
| One-day dashboard query: bytes | ~92 MB | **3.49 MB (−96%)** |
| Most expensive node | WindowFunction (33%) re-sorting all history | n/a (reads saved table) |
| Clustering on service_date | n/a | 15 of 17 partitions hold a single date, avg overlap 0.12 |

**Finding:** with only 4 days of data, the incremental build was slower than a full rebuild, because a 2-day lookback is half the history and MERGE has overhead. Its cost stays flat as history grows, while a full rebuild grows every day. The clear win is on reads: clustering on service_date cut a one-day query from ~92 MB to 3.5 MB.
