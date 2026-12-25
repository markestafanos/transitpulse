# TransitPulse: Sydney bus punctuality on Snowflake

![dbt CI](https://github.com/markestafanos/transitpulse/actions/workflows/dbt-ci.yml/badge.svg)

An analytics engineering project that measures how punctual Sydney buses are, using live data from Transport for NSW. Airflow ingests the timetable and the real-time feed into Snowflake, dbt models it into a tested star schema, and GitHub Actions runs every dbt test on every pull request.

**Headline:** on a full weekday (Monday 21 Dec 2026), **84.0% of 1.5 million bus-stop arrivals were on time** (within 5 minutes), with a median delay of **0.83 minutes**.

| | |
|---|---|
| Raw real-time predictions loaded | **46.7M** |
| Bus-stop arrivals measured | **4.35M** over 9 service days |
| dbt data tests | **22**, run in CI on every pull request |
| Data scanned per one-day query | **−96%** (92 MB → 3.5 MB) after incremental models + clustering |

**Stack:** Snowflake · dbt (dbt-core 1.13, dbt-snowflake) · Apache Airflow (Astro CLI, Docker) · Python · GitHub Actions · GTFS / GTFS-Realtime

---

## Architecture

```mermaid
flowchart LR
    A[TfNSW Open Data<br/>GTFS timetable<br/>GTFS-Realtime feed] -->|Airflow DAGs<br/>Python| B[(Snowflake RAW<br/>internal stage + COPY INTO)]
    B --> C[dbt staging<br/>views: clean + type]
    C --> D[dbt intermediate<br/>incremental: latest prediction,<br/>delay per stop]
    C --> S[dbt snapshots<br/>SCD Type 2 routes + stops]
    S --> E
    D --> E[dbt marts<br/>fct_route_punctuality<br/>dim_routes]
    E --> F[Analysis / dashboard]
    G[GitHub Actions CI] -.->|dbt build --target ci<br/>on every pull request| C
```

**Three Airflow DAGs** (Sydney time, `catchup=False`, retries on failure):

| DAG | Schedule | What it does |
|---|---|---|
| `tp_static_daily` | 4:00 am daily | downloads the GTFS timetable and fully reloads ROUTES, STOPS, TRIPS, STOP_TIMES |
| `tp_realtime_poll` | every 5 minutes | fetches the GTFS-Realtime trip updates (protobuf), flattens them and stages a gzipped JSON file |
| `tp_realtime_hourly` | 5 past every hour | `COPY INTO RAW.TRIP_UPDATES` from the stage; Snowflake's load history makes re-runs load 0 duplicate files |

**Security:** Airflow, dbt and CI connect as a Snowflake **service user** with **RSA key-pair auth** (no passwords) and a least-privilege role. Keys live outside the repo; in CI the key is a GitHub secret, written to a file for the run and deleted afterwards. A resource monitor caps warehouse spend.

---

## dbt model

![dbt lineage graph](docs/img/lineage.png)

| Layer | Models | Materialization |
|---|---|---|
| **Staging** | `stg_gtfs__routes`, `stops`, `trips`, `stop_times`, `stg_gtfs_rt__trip_updates` | views |
| **Snapshots** | `snap_routes`, `snap_stops` (SCD Type 2, check strategy) | snapshot tables |
| **Intermediate** | `int_scheduled_stop_times`, `int_stop_arrivals`, `int_stop_delays` | view, **incremental merge**, **incremental merge** |
| **Marts** | `dim_routes` (one row per route version), `fct_route_punctuality` | table, **incremental merge** |

**Grain of the fact table:** one row per route × service day × hour, with arrivals, on-time arrivals, on-time %, average and median delay.

**Key modelling decisions**

- **Latest prediction as arrival.** The feed sends a new prediction for every upcoming stop every snapshot. `int_stop_arrivals` keeps only the latest prediction per service day, trip and stop (`ROW_NUMBER` + `QUALIFY`), and `int_stop_delays` only counts a stop once the bus has passed it.
- **Times past midnight.** GTFS times like `25:10:00` belong to the previous service day, so scheduled times are stored as seconds after the start of the service day and added to the service date.
- **History with SCD Type 2.** Route and stop changes are captured by dbt snapshots. `dim_routes` turns them into non-overlapping `valid_from`/`valid_to` ranges, and the fact table joins the route **as it was on that day**. Tested end to end by renaming a route and watching a new version appear.
- **Ratios done right.** On-time % is computed from summed counts (`sum(on_time) / sum(arrivals)`), never by averaging percentages.
- **One definition of "on time".** Within 5 minutes early or late, set once as the `on_time_threshold_minutes` variable and documented in a dbt doc block that appears in the docs site.

---

## Results

Full numbers in [`docs/results.md`](docs/results.md).

### A typical weekday: Monday 21 Dec 2026

| Bus-stop arrivals | On time (±5 min) | Median delay | Average delay | Implausible matches |
|---|---|---|---|---|
| 1,499,838 | **84.0%** | 0.83 min | 1.45 min | 0 |

The median sits below the average because a small number of very late buses pull the average up.

### Punctuality is worst at midday, not in the peaks

| Time of day | On time |
|---|---|
| Early morning (3–6 am) | 93–96% |
| Morning peak (7–9 am) | 87–91% |
| **Midday (11 am–1 pm)** | **72–76%** (low of 72.2% at noon) |
| Afternoon peak (4–6 pm) | 83–85% |
| Late evening (10–11 pm) | 87–96% |

The same midday dip appeared on 19 Dec. Possible causes (one week of data can't separate them): Christmas-week shopping traffic during school holidays, and timetables that pad peak trips more than midday trips.

### Least punctual routes (21 Dec, routes with 200+ arrivals)

| Route | Name | Arrivals | On time |
|---|---|---|---|
| 795 | Warragamba to Penrith | 1,051 | 49.7% |
| 797 | Penrith to Glenmore Park (Loop) | 2,015 | 52.4% |
| 871 | Campbelltown to Liverpool | 1,203 | 55.1% |
| 784 | Penrith to Cranebrook (Loop) | 334 | 55.1% |
| 889 | Macarthur to Menangle via Menangle Park (Loop) | 635 | 55.4% |
| 71 | Shellharbour to Kiama (Loop) | 849 | 57.5% |
| 770 | Mount Druitt to Penrith via St Marys | 4,825 | 59.4% |
| 671 | Riverstone to Windsor via McGraths Hill | 455 | 59.6% |
| S17 | Narellan to Camden via Spring Farm | 322 | 60.9% |
| 355 | Marrickville Metro to Bondi Junction | 1,899 | 60.9% |

Lateness concentrates around **Penrith** (4 of the 10) and **south-west Sydney**, and in **loop services**, where delays build up over a long circuit. Penrith-area routes also led this list on 19 Dec; the late-or-early check showed these were genuinely late, not early.

---

## Data quality

**22 dbt tests** cover every layer:

- `unique` and `not_null` on keys, and `relationships` across the timetable (every trip has a route, every stop time has a trip and a stop)
- `dbt_utils.unique_combination_of_columns` on composite grains (e.g. route × day × hour, route × `valid_from`)
- `dbt_utils.accepted_range` on on-time % (0–100)
- a **custom generic test**, `delay_within_range`, that flags delays more than 1 hour early or 3 hours late (bad matches, not real buses), with `warn_if` / `error_if` thresholds
- source freshness on the raw feed

Bad matches are flagged with `is_plausible` and never reach the fact table.

### CI on every pull request

`.github/workflows/dbt-ci.yml` runs `dbt build --target ci --full-refresh` on every pull request into `main`: it installs the same dbt versions as development, builds every model and snapshot into separate `CI_*` schemas (never dev or prod), and runs all tests. To keep CI fast and cheap, the `ci` target only reads the last two days of live data (`{% if target.name == 'ci' %}`). `main` is protected: a pull request can't be merged until the `dbt-build` check passes.

| A pull request that breaks a test is blocked | After the fix, the check passes and merging unlocks |
|---|---|
| ![CI blocked](docs/img/ci-blocked.png) | ![CI green](docs/img/ci-green.png) |

### A real bug caught by CI

The first CI run failed: `delay_within_range` found **14,290 impossible delays**, over its error threshold. Grouping them by hour showed that **all of them were almost exactly −24 hours**. Buses running just after midnight were sometimes labelled with the next calendar day, so they were matched to the following night's run of the same trip. The fix corrects any delay more than 12 hours early by adding a day back. Implausible matches went to **0**, CI turned green, and the corrected after-midnight arrivals now count in the results instead of being excluded.

---

## Performance: incremental models and clustering

Measured with the Snowflake Query Profile, before and after.

| Measure | Before: views + full rebuild | After: incremental + clustering |
|---|---|---|
| Raw predictions read per build | all 13.1M, 31 / 31 partitions | only the last 2 days (`feed_ts >= <cutoff>`, passed as a literal so Snowflake can prune) |
| One-day query: partitions scanned | 41 of 58 | **7 of 17** |
| One-day query: data scanned | ~92 MB | **3.49 MB (−96%)** |
| Most expensive step | window function re-sorting all history (33%) | reads a saved, clustered table |
| Clustering on `service_date` | n/a | 15 of 17 micro-partitions hold a single date, average overlap 0.12 |

**An honest finding:** with only 4 days of history, the hourly incremental build (13.7 s) was *slower* than the full rebuild (4.7 s). A 2-day lookback was half the data, and `MERGE` costs more than `CREATE TABLE AS`. Its cost stays flat as history grows, while a full rebuild grows every day; the clear win at this size is on reads.

---

## Run it yourself

**Prerequisites:** a Snowflake account, a free [TfNSW Open Data](https://opendata.transport.nsw.gov.au/) API key, Python 3.10, Docker, and the [Astro CLI](https://www.astronomer.io/docs/astro/cli/install-cli).

```bash
# 1. Snowflake objects: run sql/01_setup.sql in Snowsight (warehouse, database, role, service user, stage)
# 2. Settings
cp .env.example .env            # fill in your account, key path and TfNSW key
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt "dbt-core==1.13.0b1" "dbt-snowflake==1.12.6"

# 3. Ingestion with Airflow
cd airflow && astro dev start   # UI at localhost:8080; turn on the three tp_ DAGs

# 4. Transform and test
cd ../dbt && set -a && source ../.env && set +a
dbt deps
dbt build                       # models + snapshots + 22 tests
dbt docs generate && dbt docs serve --port 8081
```

---

## Known limitations and next steps

- **Predictions, not recorded arrivals.** The arrival time is the last prediction before the bus passed the stop. GTFS-Realtime vehicle positions (GPS) would give a closer measure of actual arrivals.
- **Collection gaps.** Ingestion ran on a laptop, so there are gaps when it was asleep; days are compared only where collection was complete (21 Dec was fully collected, 12 snapshots an hour).
- **After-midnight correction.** Corrected after-midnight arrivals keep the service day they were labelled with, so a small number are counted under the next day.
- **dbt runs on demand today.** Next step: have Airflow trigger `dbt build` after each hourly load, with snapshots after the daily timetable load, so the marts stay fresh automatically.
- **Volume-aware test thresholds.** `delay_within_range` uses a fixed row count; a percentage threshold would scale with data volume.
- **Slim CI.** Build only changed models and their children (`state:modified+` with `--defer`) once the project grows.

---

*Data: Transport for NSW Open Data (GTFS and GTFS-Realtime for buses), used under the TfNSW Open Data licence.*
