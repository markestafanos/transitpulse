"""Download the GTFS bus timetable and fully reload the 4 raw timetable tables."""
import datetime as dt
import os
import pathlib
import zipfile

import requests

from sf import connect

URL = "https://api.transport.nsw.gov.au/v1/gtfs/schedule/buses"
TABLES = {"routes": "ROUTES", "stops": "STOPS", "trips": "TRIPS", "stop_times": "STOP_TIMES"}


def main():
    # 1. Make a folder for today's download
    today = dt.date.today().isoformat()
    folder = pathlib.Path("data/static") / today
    folder.mkdir(parents=True, exist_ok=True)

    # 2. Download the timetable zip
    resp = requests.get(URL, headers={"Authorization": f"apikey {os.environ['TFNSW_API_KEY']}"}, timeout=300)
    resp.raise_for_status()
    zip_path = folder / "buses.zip"
    zip_path.write_bytes(resp.content)

    # 3. Unzip only the 4 files we use
    with zipfile.ZipFile(zip_path) as z:
        for name in TABLES:
            z.extract(f"{name}.txt", folder)

    # 4. Log in to Snowflake
    with connect() as conn:
        cur = conn.cursor()

        # 5. For each file: upload, empty the table, load, count
        for name, table in TABLES.items():
            cur.execute(f"PUT file://{(folder / f'{name}.txt').resolve()} "
                        f"@TP_STAGE/static/{today}/ AUTO_COMPRESS=TRUE OVERWRITE=TRUE")
            cur.execute(f"TRUNCATE TABLE {table}")
            cur.execute(f"""
                COPY INTO {table}
                FROM @TP_STAGE/static/{today}/
                FILES = ('{name}.txt.gz')
                FILE_FORMAT = (FORMAT_NAME = FF_GTFS_CSV)
                MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
                INCLUDE_METADATA = (loaded_at = METADATA$START_SCAN_TIME,
                                    source_file = METADATA$FILENAME)
            """)
            rows = cur.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table}: {rows:,} rows")


if __name__ == "__main__":
    main()
