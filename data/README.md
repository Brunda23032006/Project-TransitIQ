# Data

```
data/
├── raw/          sample of the public dataset (optional, gitignored)
└── processed/    the generated demo dataset the app is seeded from
```

## processed/

| File | Rows | What it is |
|---|---|---|
| `routes.csv` | 10 | Route number, name, origin, destination, active flag |
| `stops.csv` | 46 | Ordered stops per route |
| `buses.csv` | 22 | The fleet: registration, model, capacity |
| `trips.csv` | ~24,000 | Scheduled and actual times per run, status |
| `feedback.csv` | ~10,000 | Five 1–5 ratings, category, comment, timestamp — 180 days |
| `manifest.json` | — | Seed, generation time, row counts, provenance note |
| `training_comments.csv` | 360 | Hand-written labelled comments (60 per category) used to train the classifier |

**Every row in these files is synthetic.** `scripts/process_dataset.py` generates
them deterministically (seed `20260916`); `scripts/seed_database.py` loads them,
deriving severity with the same rule the API uses, and shifts every timestamp
forward by whole days so the 180-day history ends on the seeding date (the
analytics measure "the last 30 days" against the clock; `--no-shift` disables
this). Rows carry `data_source = generated` in the database so they can never
be mistaken for real passenger feedback.

The comment pool used by the generator is deliberately separate from
`training_comments.csv`, so the classifier is never measured on its own
training sentences.

Regenerate with:

```bash
python scripts/process_dataset.py          # writes processed/*.csv + manifest.json
python scripts/seed_database.py --reset    # loads them into the database
```

## raw/

The case study names the NYC 311 Service Requests dataset
(<https://catalog.data.gov/dataset/311-service-requests-from-2010-to-present>).
`python scripts/download_dataset.py` pulls a sample into `raw/` and prints a
field-by-field comparison against what this application needs. Nine of the
eleven required fields (route, trip, bus, the five ratings, free-text comment)
are absent, which is why the demo data is generated instead. The download is
optional and the application never reads it.
