# Data for the messy-data ingestion pipeline

The exports of three hospitals, with the mess already in them. You need Python 3.9 or newer.

```bash
python3 generate.py             # 5 days
python3 generate.py --days 60   # more data
```

Both commands write three exports and `answer-key.json` to `data/`. The hospitals and numbers are made up. The same `--seed` and number of days always give the same files.

| File | What it is |
| --- | --- |
| `north.json` | The answer of an API, with times in UTC |
| `riverside.csv` | A nightly export with local times in New York, in the order they happened |
| `lakeside.csv` | A spreadsheet that someone fills in by hand, saved as CSV, with local times in New York |

## What to expect

- **North** gives a field a new name halfway. A reading can come back later with the same `id` and a newer `updatedAt`. The newest one counts.
- **Riverside** sometimes writes a whole hour twice, and has numbers that cannot be right, such as more patients than beds. On 1 November 2026 the clocks went back, so the hour from 01:00 to 02:00 really happened twice. Those rows are not repeats.
- **Lakeside** has empty cells that mean "same as above", ward names in several spellings, two date formats, numbers with text in them, and total rows. A reading without a number is missing, not zero.

The answer key has the counts for each source, and the peak occupancy per ward and day. Days there are UTC days.

Finish your own version before you open the answer key.
