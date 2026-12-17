"""Grab one snapshot of the live bus feed, flatten it, and upload it to the stage."""
import datetime as dt
import gzip
import json
import os
import pathlib

import requests
from google.transit import gtfs_realtime_pb2

from sf import connect

URL = "https://api.transport.nsw.gov.au/v1/gtfs/realtime/buses"
TRIP_REL = gtfs_realtime_pb2.TripDescriptor.ScheduleRelationship
STOP_REL = gtfs_realtime_pb2.TripUpdate.StopTimeUpdate.ScheduleRelationship


def fetch_rows():
    # 1. Download the feed
    resp = requests.get(URL, headers={"Authorization": f"apikey {os.environ['TFNSW_API_KEY']}"}, timeout=60)
    resp.raise_for_status()

    # 2. Decode the protobuf
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.ParseFromString(resp.content)
    feed_ts = feed.header.timestamp              # when TfNSW made this snapshot (seconds since 1970)

    # 3. Flatten: one row per bus per upcoming stop
    rows = []
    for entity in feed.entity:
        if not entity.HasField("trip_update"):
            continue
        tu = entity.trip_update
        for stu in tu.stop_time_update:
            rows.append({
                "feed_ts": feed_ts,
                "trip_id": tu.trip.trip_id,
                "route_id": tu.trip.route_id,
                "start_date": tu.trip.start_date,
                "start_time": tu.trip.start_time,
                "trip_relationship": TRIP_REL.Name(tu.trip.schedule_relationship),
                "vehicle_id": tu.vehicle.id,
                "stop_sequence": stu.stop_sequence,
                "stop_id": stu.stop_id,
                "arrival_delay": stu.arrival.delay if stu.HasField("arrival") else None,
                "arrival_time": stu.arrival.time if stu.HasField("arrival") else None,
                "departure_delay": stu.departure.delay if stu.HasField("departure") else None,
                "departure_time": stu.departure.time if stu.HasField("departure") else None,
                "stop_relationship": STOP_REL.Name(stu.schedule_relationship),
            })
    return feed_ts, rows


def main():
    feed_ts, rows = fetch_rows()

    # 4. Save as gzipped JSON lines, named by the feed timestamp
    day = dt.datetime.fromtimestamp(feed_ts, dt.timezone.utc).date().isoformat()
    folder = pathlib.Path("data/realtime") / day
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"trip_updates_{feed_ts}.json.gz"
    with gzip.open(path, "wt") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")

    # 5. Upload to the stage (already gzipped, so don't compress again)
    with connect() as conn:
        conn.cursor().execute(
            f"PUT file://{path.resolve()} @TP_STAGE/realtime/{day}/ "
            f"AUTO_COMPRESS=FALSE SOURCE_COMPRESSION=GZIP OVERWRITE=TRUE")
    print(f"{len(rows):,} stop updates staged from feed {feed_ts}")


if __name__ == "__main__":
    main()
