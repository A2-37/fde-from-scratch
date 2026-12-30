# Data for the 4-hour data explorer

The customer's CSV, with the mess already in it. You need Python 3.9 or newer.

```bash
python3 generate.py            # a small file, about 2 MB
python3 generate.py --mb 200   # the size in the project brief
```

Both commands write `data/shipments.csv` and `data/answer-key.json`. The data is made up. The same `--seed` and size always give the same files.

| Column | Meaning |
| --- | --- |
| `event_id` | One number per scan |
| `shipment_id`, `lane` | The shipment and its route, such as `SEA-CHI` |
| `leg` | One part of the route, such as `SEA-BOI` |
| `scan` | `departed` or `arrived` |
| `event_time` | When it was scanned, always in UTC |

## What to expect

- Some rows are broken. They have too few or too many columns, or no time that can be read.
- `event_time` has three formats: `2026-03-01T08:15:00Z`, `03/01/2026 08:15` (month first) and seconds since 1970.
- Some rows are in the file twice.
- Some legs have only one of their two scans.

For the five slowest legs, use the time from `departed` to `arrived` as the time a leg takes. Take the median per lane and leg, and leave out legs with only one scan.

Finish your own version before you open the answer key.
