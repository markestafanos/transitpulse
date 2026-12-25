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

## Day 5 (final): punctuality on a full weekday, Monday 21 Dec 2026
Measured after the after-midnight fix (Day 8), with 21 Dec fully collected (11–13 snapshots every hour).

| Bus-stop arrivals | On time (±5 min) | Median delay | Average delay | Implausible |
|---|---|---|---|---|
| 1,499,838 | 84.0% | 0.83 min | 1.45 min | 0 |

**By hour:** best early morning (93–96%, 3–6 am), morning peak 87–91%, worst at midday (72.2% at 12:00, 72–76% from 11 am to 1 pm), afternoon peak 83–85%, recovering to 87–96% late evening. The same midday dip appeared on 19 Dec.

**Least punctual routes (200+ arrivals):** 795 Warragamba to Penrith 49.7%, 797 Penrith to Glenmore Park (Loop) 52.4%, 871 Campbelltown to Liverpool 55.1%, 784 Penrith to Cranebrook (Loop) 55.1%, 889 Macarthur to Menangle (Loop) 55.4%, 71 Shellharbour to Kiama (Loop) 57.5%, 770 Mount Druitt to Penrith 59.4%, 671 Riverstone to Windsor 59.6%, S17 Narellan to Camden 60.9%, 355 Marrickville Metro to Bondi Junction 60.9%. Penrith-area routes and loop services dominate.

**Project size (25 Dec):** 46,729,743 raw predictions · 4,353,864 bus-stop arrivals · 44,237 fact rows · 9 service days.

## Day 8: CI on every pull request (2026-12-25)
- GitHub Actions runs `dbt build --target ci --full-refresh` on every pull request into main (CI schemas, last 2 days of live data); main requires the `dbt-build` check to pass.
- First run failed: `delay_within_range` found 14,290 implausible delays (error threshold 10,000). All were about −24 hours: after-midnight trips labelled with the next calendar day. Fix: add a day back to any delay more than 12 hours early. Implausible rows went from 5,182 (dev) and 14,290 (CI) to 0; CI passed.
- Proof of protection: a pull request setting the on_time_pct maximum to 50 failed (10,354 rows) and was blocked from merging; restoring 100 turned the check green.
