"""Solves both starters without looking at how they were made, and compares with their answer keys.

    python3 -m unittest discover -s starter
"""
import csv
import json
import tempfile
import unittest
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from statistics import median

HERE = Path(__file__).parent


def load(name):
    spec = spec_from_file_location(name.replace("-", "_"), HERE / name / "generate.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def files_of(module, *args):
    with tempfile.TemporaryDirectory() as folder:
        module.generate(folder, *args)
        return {path.name: path.read_bytes() for path in Path(folder).iterdir()}


class Starter(unittest.TestCase):
    def check_same_seed(self, module, size):
        first = files_of(module, size, 3)
        self.assertEqual(first, files_of(module, size, 3))
        self.assertNotEqual(first, files_of(module, size, 4))
        for data in first.values():
            self.assertNotIn(b"\r", data)


class Explorer(Starter):
    module = load("p-explorer")

    def test_same_seed_same_files(self):
        self.check_same_seed(self.module, 0.2)

    def test_size(self):
        for mb in (0.2, 1):
            self.assertAlmostEqual(len(files_of(self.module, mb)["shipments.csv"]) / 1e6, mb, delta=0.01)

    def test_answer_key(self):
        for seed in (7, 8, 9):
            files = files_of(self.module, 2, seed)
            key = json.loads(files["answer-key.json"])
            rows = list(csv.reader(files["shipments.csv"].decode().splitlines()))[1:]
            good, bad, repeated, formats = {}, 0, 0, set()
            for row in rows:
                try:
                    event, shipment, lane, leg, scan, text = row
                    time, form = self.read_time(text)
                except ValueError:
                    bad += 1
                    continue
                formats.add(form)
                if event in good:
                    self.assertEqual(good[event], (shipment, lane, leg, scan, time))
                    repeated += 1
                good[event] = (shipment, lane, leg, scan, time)
            legs = defaultdict(dict)
            for shipment, lane, leg, scan, time in good.values():
                legs[shipment, lane, leg][scan] = time
            took = defaultdict(list)
            for (_, lane, leg), scans in legs.items():
                if len(scans) == 2:
                    took[lane, leg].append((scans["arrived"] - scans["departed"]).total_seconds() / 60)
            slowest = sorted(((median(v), *k) for k, v in took.items()), reverse=True)[:5]
            self.assertEqual(formats, {"iso", "us", "epoch"})
            self.assertEqual(key["rows_without_header"], len(rows))
            self.assertEqual(key["malformed_rows"], bad)
            self.assertEqual(key["repeated_rows"], repeated)
            self.assertEqual(key["events"], len(good))
            self.assertEqual(key["shipments"], len({s for s, *_ in good.values()}))
            self.assertEqual(key["legs_with_one_scan"], sum(len(scans) == 1 for scans in legs.values()))
            self.assertEqual([(x["median_minutes"], x["lane"], x["leg"]) for x in key["slowest_legs"]], slowest)
            for name in ("malformed_rows", "repeated_rows", "legs_with_one_scan"):
                self.assertGreater(key[name], 0)

    @staticmethod
    def read_time(text):
        if text.isdigit():
            return datetime.fromtimestamp(int(text), timezone.utc), "epoch"
        if "T" in text:
            return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc), "iso"
        return datetime.strptime(text, "%m/%d/%Y %H:%M").replace(tzinfo=timezone.utc), "us"


class Ingest(Starter):
    module = load("p-ingest")

    def test_same_seed_same_files(self):
        self.check_same_seed(self.module, 5)

    def test_answer_key(self):
        for days, seed in ((5, 7), (3, 8), (40, 9)):
            files = files_of(self.module, days, seed)
            self.key = json.loads(files["answer-key.json"])
            self.peaks = {}
            self.check_north(json.loads(files["north.json"]))
            self.check_riverside(files["riverside.csv"].decode().splitlines())
            self.check_lakeside(files["lakeside.csv"].decode().splitlines())
            self.assertEqual(self.key["peak_occupancy_per_ward_and_utc_day"], dict(sorted(self.peaks.items())))

    def add(self, hospital, ward, time, taken):
        name = f"{hospital}/{ward}/{time:%Y-%m-%d}"
        self.peaks[name] = max(self.peaks.get(name, 0), taken)

    def check_north(self, records):
        latest = {}
        for record in records:
            if record["id"] not in latest or record["updatedAt"] > latest[record["id"]]["updatedAt"]:
                latest[record["id"]] = record
        self.assertEqual({k for r in records for k in r} & {"occupied", "bedsOccupied"}, {"occupied", "bedsOccupied"})
        missing = 0
        for record in latest.values():
            taken = record.get("occupied", record.get("bedsOccupied"))
            if taken is None:
                missing += 1
            else:
                self.add("North", record["ward"], datetime.strptime(record["takenAt"], "%Y-%m-%dT%H:%M:%SZ"), taken)
        self.assertEqual(self.key["sources"]["north.json"], {
            "records": len(records), "readings": len(latest),
            "replaced_by_a_correction": len(records) - len(latest), "readings_without_a_number": missing})

    def check_riverside(self, lines):
        rows = list(csv.DictReader(lines))
        # Rows are in the order they happened. The same hour and ward again is a repeat,
        # except from 01:00 to 02:00 on 1 November, where the second time is an hour later.
        seen, impossible, repeated = defaultdict(int), 0, 0
        for row in rows:
            text, ward, taken = row["local_time"], row["ward"], int(row["occupied"])
            seen[text, ward] += 1
            time = datetime.strptime(text, "%Y-%m-%d %H:%M")
            twice = text == "2026-11-01 01:00"
            if seen[text, ward] == 2 and not twice:
                repeated += 1
            if not 0 <= taken <= int(row["beds"]):
                impossible += 1
                continue
            summer = time < datetime(2026, 11, 1, 1) or (twice and seen[text, ward] == 1)
            self.add("Riverside", ward, time + timedelta(hours=4 if summer else 5), taken)
        self.assertEqual({seen["2026-11-01 01:00", ward] for ward in ("ICU", "Surgery", "Maternity")}, {2})
        self.assertEqual(self.key["sources"]["riverside.csv"], {
            "rows": len(rows), "rows_with_an_impossible_number": impossible, "repeated_rows": repeated})

    def check_lakeside(self, lines):
        rows = list(csv.DictReader(lines))
        wards = {"i": "ICU", "s": "Surgery", "m": "Maternity"}
        start, totals, blank = None, 0, 0
        for row in rows:
            if row["Ward"] == "TOTAL":
                totals += 1
                continue
            if row["Date"]:
                form = "%m/%d/%Y %H:%M" if "/" in row["Date"] else "%Y-%m-%d %H:%M"
                start = datetime.strptime(row["Date"] + " " + row["Shift start"], form)
            taken = row["Taken"].replace(" beds", "")
            if not taken:
                blank += 1
                continue
            summer = start < datetime(2026, 11, 1, 2)
            self.add("Lakeside", wards[row["Ward"][0].lower()], start + timedelta(hours=4 if summer else 5), int(taken))
        self.assertEqual(self.key["sources"]["lakeside.csv"], {
            "rows": len(rows), "readings": len(rows) - totals, "readings_without_a_number": blank, "total_rows_to_skip": totals})


if __name__ == "__main__":
    unittest.main()
