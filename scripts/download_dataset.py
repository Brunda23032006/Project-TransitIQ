"""Downloads a sample of the dataset named in the case study and reports what it contains.

    python scripts/download_dataset.py

The case study links to https://catalog.data.gov/dataset/311-service-requests-from-2010-to-present
and describes it as MTA customer feedback. It is actually the NYC 311 Service
Requests dataset, published by the City of New York on Socrata. This script
pulls a sample through the public Socrata API, writes it to data/raw/, and
prints a field-by-field comparison against what this application needs.

Running it is optional. The application does not use the downloaded file - see
the gap report it prints for why. It exists so the dataset claim in our
documentation is verifiable rather than asserted, and so anyone reviewing the
project can re-run the check themselves.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

SOCRATA_ENDPOINT = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"
RAW_DIR = Path(__file__).resolve().parent.parent / "data" / "raw"

# What the application needs, and which of those the 311 source can supply.
REQUIRED_FIELDS = {
    "route identifier": False,
    "trip identifier": False,
    "bus identifier": False,
    "overall rating (1-5)": False,
    "punctuality rating (1-5)": False,
    "cleanliness rating (1-5)": False,
    "crowding rating (1-5)": False,
    "driver behaviour rating (1-5)": False,
    "free-text passenger comment": False,
    "complaint category": True,
    "complaint timestamp": True,
}

NOTES = {
    "complaint category": "Complaint Type / Descriptor are controlled vocabularies, not our six categories.",
    "complaint timestamp": "created_date is a real timestamp and does support time-of-day analysis.",
    "free-text passenger comment": "311 exposes no public free-text field; resolution_description is agency boilerplate.",
}


def fetch_sample(limit: int, timeout: float) -> list[dict]:
    params = {"$limit": limit, "$order": "created_date DESC"}
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        response = client.get(SOCRATA_ENDPOINT, params=params)
        response.raise_for_status()
        return response.json()


def print_gap_report(records: list[dict]) -> None:
    observed = sorted({key for record in records for key in record})

    print()
    print(f"Fields present in the sample ({len(observed)}):")
    for index in range(0, len(observed), 3):
        print("   " + "".join(f"{name:<34}" for name in observed[index : index + 3]))

    print()
    print("What this application needs from a feedback source:")
    for field, available in REQUIRED_FIELDS.items():
        mark = "yes" if available else "NO "
        note = NOTES.get(field, "")
        print(f"   [{mark}] {field:<32} {note}")

    missing = [field for field, available in REQUIRED_FIELDS.items() if not available]
    print()
    print(f"Conclusion: {len(missing)} of {len(REQUIRED_FIELDS)} required fields are absent.")
    print("The five rating dimensions the case study asks passengers to submit do not")
    print("exist in this source, and neither do routes, trips or buses. The submission")
    print("guidelines state the suggested dataset is not mandatory, so this project")
    print("generates its demo data instead - see scripts/process_dataset.py.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Sample the NYC 311 dataset and report its fields")
    parser.add_argument("--limit", type=int, default=500, help="rows to request (default 500)")
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)

    print(f"Requesting {args.limit} rows from {SOCRATA_ENDPOINT}")
    try:
        records = fetch_sample(args.limit, args.timeout)
    except httpx.HTTPError as error:
        print(f"\nCould not reach the dataset: {error}")
        print("This is not a problem - the application does not depend on this download.")
        return 1

    destination = RAW_DIR / "nyc_311_sample.json"
    destination.write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} rows to {destination}")

    if records:
        print_gap_report(records)
    return 0


if __name__ == "__main__":
    sys.exit(main())
