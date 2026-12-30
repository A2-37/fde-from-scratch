"""Makes a shipment CSV with known faults, and an answer key to check your result.

    python3 generate.py            a small file, about 2 MB
    python3 generate.py --mb 200   the size in the project brief

Needs Python 3.9 or newer and nothing else. The same seed and size always give the same files.
"""
import argparse
import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random
from statistics import median

LANES = {
    "SEA-CHI": ["SEA", "BOI", "SLC", "OMA", "CHI"],
    "LAX-DAL": ["LAX", "PHX", "ELP", "DAL"],
    "CHI-NYC": ["CHI", "CLE", "PIT", "NYC"],
    "ATL-MIA": ["ATL", "JAX", "MIA"],
    "DAL-ATL": ["DAL", "MEM", "ATL"],
}
HEADER = "event_id,shipment_id,lane,leg,scan,event_time"
START = datetime(2026, 3, 1, tzinfo=timezone.utc)
DAYS = 28


def generate(folder, mb=2.0, seed=7):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    # Only random() is used, because its values are the same in every Python version.
    rand = Random(seed).random
    # How long each leg usually takes, in minutes. No two legs are equally slow.
    legs = [(lane, f"{a}-{b}") for lane, stops in LANES.items() for a, b in zip(stops, stops[1:])]
    usual = {leg: 240 + 45 * i + int(rand() * 30) for i, leg in enumerate(sorted(legs, key=lambda _: rand()))}

    target = mb * 1_000_000
    size = event_id = shipment = 0
    rows = malformed = duplicates = one_scan = 0
    minutes = defaultdict(list)

    with open(folder / "shipments.csv", "w", encoding="utf-8", newline="\n") as out:
        def write(line):
            nonlocal size, rows
            out.write(line + "\n")
            size += len(line) + 1
            rows += 1

        out.write(HEADER + "\n")
        while size < target:
            shipment += 1
            lane = list(LANES)[int(rand() * len(LANES))]
            now = START + timedelta(minutes=int(rand() * DAYS * 24 * 60))
            stops = LANES[lane]
            for a, b in zip(stops, stops[1:]):
                leg = f"{a}-{b}"
                now += timedelta(minutes=30 + int(rand() * 240))  # waiting at the stop
                took = int(usual[lane, leg] * (0.6 + rand() * 0.8)) + (int(rand() * 2000) if rand() < 0.05 else 0)
                departed, now = now, now + timedelta(minutes=took)
                lost = rand()  # a scanner missed one end of this leg
                scans = [("departed", departed)] * (lost >= 0.01) + [("arrived", now)] * (not 0.01 <= lost < 0.02)
                if len(scans) == 2:
                    minutes[lane, leg].append(took)
                else:
                    one_scan += 1
                for scan, time in scans:
                    event_id += 1
                    line = f"{event_id},S{shipment:07d},{lane},{leg},{scan},{stamp(time, rand())}"
                    write(line)
                    if rand() < 0.01:
                        write(line)
                        duplicates += 1
                    if rand() < 0.002:
                        write(broken(event_id, shipment, lane, rand()))
                        malformed += 1

    slowest = sorted(((median(values), *leg) for leg, values in minutes.items()), reverse=True)[:5]
    key = {
        "seed": seed,
        "rows_without_header": rows,
        "malformed_rows": malformed,
        "repeated_rows": duplicates,
        "events": event_id,
        "shipments": shipment,
        "legs_with_one_scan": one_scan,
        "slowest_legs": [{"lane": lane, "leg": leg, "median_minutes": value} for value, lane, leg in slowest],
    }
    (folder / "answer-key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    return key


def stamp(time, choice):
    """Three systems wrote this file, each in its own format. All times are UTC."""
    if choice < 0.6:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ")
    if choice < 0.9:
        return time.strftime("%m/%d/%Y %H:%M")
    return str(int(time.timestamp()))


def broken(event_id, shipment, lane, choice):
    """A row that no reader can save: cut off, without a time, or with a column too many."""
    if choice < 0.4:
        return f"{event_id},S{shipment:07d},{lane}"
    if choice < 0.8:
        return f"x{event_id},S{shipment:07d},{lane},,arrived,not recorded"
    return f"{event_id},S{shipment:07d},{lane},,arrived,,see note, call driver"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mb", type=float, default=2, help="size of the CSV in megabytes (default: 2)")
    parser.add_argument("--seed", type=int, default=7, help="another seed gives other data (default: 7)")
    parser.add_argument("--out", default="data", help="folder for the files (default: data)")
    args = parser.parse_args()
    result = generate(args.out, args.mb, args.seed)
    print(f"Wrote {result['rows_without_header']:,} rows to {Path(args.out) / 'shipments.csv'}. The answers are in answer-key.json next to it.")
