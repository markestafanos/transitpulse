"""Load every new live-feed file from the stage into TRIP_UPDATES (append only)."""
from sf import connect

COPY_SQL = """
COPY INTO TRIP_UPDATES
FROM @TP_STAGE/realtime/
FILE_FORMAT = (FORMAT_NAME = FF_JSON)
MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
INCLUDE_METADATA = (loaded_at = METADATA$START_SCAN_TIME,
                    source_file = METADATA$FILENAME)
"""


def main():
    with connect() as conn:
        results = conn.cursor().execute(COPY_SQL).fetchall()
        loaded = sum(r[3] for r in results if len(r) > 3 and isinstance(r[3], int))
        print(f"{len(results)} files checked, {loaded:,} rows loaded")


if __name__ == "__main__":
    main()
