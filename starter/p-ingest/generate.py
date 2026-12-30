"""Makes the exports of three hospitals with known faults, and an answer key to check your result.

    python3 generate.py            5 days around the end of daylight saving time
    python3 generate.py --days 60  more data, with the same faults

Needs Python 3.9 or newer and nothing else. The same seed and size always give the same files.
"""
import argparse
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from random import Random

UTC = timezone.utc
# In New York, clocks went from 02:00 back to 01:00 on 1 November 2026, which was 06:00 UTC.
CLOCK_CHANGE = datetime(2026, 11, 1, 6, tzinfo=UTC)
WARDS = {"ICU": 20, "Surgery": 36, "Maternity": 18}


def local(time):
    """Local time in New York, without the zone, as the exports of two hospitals have it."""
    return (time - timedelta(hours=4 if time < CLOCK_CHANGE else 5)).replace(tzinfo=None)


def generate(folder, days=5, seed=7):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    rand = Random(seed).random  # the only call used, because its values are the same in every Python version
    first = datetime(2026, 11, 1, tzinfo=UTC) - timedelta(days=days // 2)
    hours = [first + timedelta(hours=h) for h in range(days * 24)]
    peaks = {}

    def beds_taken(ward, share=0.0):
        return int(WARDS[ward] * min(1, 0.45 + rand() * 0.5 + share))

    def count(hospital, ward, time, taken):
        key = f"{hospital}/{ward}/{time.date()}"
        peaks[key] = max(peaks.get(key, 0), taken)

    sources = {
        "north.json": north(folder, hours, rand, beds_taken, count),
        "riverside.csv": riverside(folder, hours, rand, beds_taken, count),
        "lakeside.csv": lakeside(folder, hours, rand, beds_taken, count),
    }
    key = {"seed": seed, "sources": sources, "peak_occupancy_per_ward_and_utc_day": dict(sorted(peaks.items()))}
    (folder / "answer-key.json").write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    return key


def north(folder, hours, rand, beds_taken, count):
    """The answer of an API. A field gets a new name halfway, and some readings are corrected later."""
    records, corrections, missing = [], [], 0
    reading = 0
    for n, time in enumerate(hours):
        field = "occupied" if n < len(hours) // 2 else "bedsOccupied"
        for ward, beds in WARDS.items():
            reading += 1
            taken = beds_taken(ward)
            record = {"id": f"N{reading}", "ward": ward, "beds": beds, field: taken,
                      "takenAt": time.strftime("%Y-%m-%dT%H:%M:%SZ"), "updatedAt": time.strftime("%Y-%m-%dT%H:%M:%SZ")}
            chance = rand()
            if chance < 0.03:
                record[field] = None
                missing += 1
            elif chance < 0.06:
                taken = beds_taken(ward)
                corrections.append({**record, field: taken, "updatedAt": (time + timedelta(hours=2)).strftime("%Y-%m-%dT%H:%M:%SZ")})
            records.append(record)
            if record[field] is not None:
                count("North", ward, time, taken)
    everything = records + corrections
    (folder / "north.json").write_text(json.dumps(everything, indent=1) + "\n", encoding="utf-8")
    return {"records": len(everything), "readings": reading, "replaced_by_a_correction": len(corrections), "readings_without_a_number": missing}


def riverside(folder, hours, rand, beds_taken, count):
    """A nightly CSV in local time. The hour from 01:00 to 02:00 on 1 November is in it twice."""
    rows = rejected = repeated = 0
    with open(folder / "riverside.csv", "w", encoding="utf-8", newline="\n") as out:
        out.write("local_time,ward,beds,occupied\n")
        for time in hours:
            lines = []
            for ward, beds in WARDS.items():
                taken = beds_taken(ward)
                chance = rand()
                if chance < 0.02:
                    lines.append(f"{local(time):%Y-%m-%d %H:%M},{ward},{beds},{beds + 1 + int(rand() * 9)}")
                    rejected += 1
                    continue
                if chance < 0.03:
                    lines.append(f"{local(time):%Y-%m-%d %H:%M},{ward},{beds},-1")
                    rejected += 1
                    continue
                lines.append(f"{local(time):%Y-%m-%d %H:%M},{ward},{beds},{taken}")
                count("Riverside", ward, time, taken)
            # The export sometimes writes a whole hour again, right after the first time.
            again = 2 if rand() < 0.04 and local(time).hour != 1 else 1
            repeated += len(lines) * (again - 1)
            rejected += sum(1 for line in lines if not 0 <= int(line.rsplit(",", 1)[1]) <= int(line.rsplit(",", 2)[1])) * (again - 1)
            for line in lines * again:
                out.write(line + "\n")
                rows += 1
    return {"rows": rows, "rows_with_an_impossible_number": rejected, "repeated_rows": repeated}


def lakeside(folder, hours, rand, beds_taken, count):
    """The spreadsheet that someone fills in by hand, saved as CSV. Three shifts a day, in local time."""
    names = {"ICU": ["ICU", "icu", "I.C.U.", "ICU "], "Surgery": ["Surgery", "surgery", "Surg."], "Maternity": ["Maternity", "maternity ", "Mat."]}
    readings = totals = blanks = 0
    with open(folder / "lakeside.csv", "w", encoding="utf-8", newline="\n") as out:
        out.write("Date,Shift start,Ward,Beds,Taken\n")
        for time in hours:
            at = local(time)
            if at.hour not in (6, 14, 22):
                continue
            total = 0
            for n, (ward, beds) in enumerate(WARDS.items()):
                taken = beds_taken(ward)
                # The date and the shift are typed once and left empty below, like merged cells.
                date = (f"{at:%Y-%m-%d}" if rand() < 0.7 else f"{at.month}/{at.day}/{at.year}") if n == 0 else ""
                shift = f"{at.hour}:00" if n == 0 else ""
                chance = rand()
                shown = "" if chance < 0.05 else f"{taken} beds" if chance < 0.15 else str(taken)
                out.write(f"{date},{shift},{names[ward][int(rand() * len(names[ward]))]},{beds},{shown}\n")
                readings += 1
                if shown:
                    count("Lakeside", ward, time, taken)
                    total += taken
                else:
                    blanks += 1
            if at.hour == 22:
                out.write(f",,TOTAL,{sum(WARDS.values())},{total}\n")
                totals += 1
    return {"rows": readings + totals, "readings": readings, "readings_without_a_number": blanks, "total_rows_to_skip": totals}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--days", type=int, default=5, help="number of days, with 1 November 2026 in the middle (default: 5)")
    parser.add_argument("--seed", type=int, default=7, help="another seed gives other data (default: 7)")
    parser.add_argument("--out", default="data", help="folder for the files (default: data)")
    args = parser.parse_args()
    if args.days < 3:
        parser.error("--days needs at least 3, so the clock change is in the data")
    generate(args.out, args.days, args.seed)
    print(f"Wrote north.json, riverside.csv and lakeside.csv to {args.out}. The answers are in answer-key.json next to them.")
