#!/usr/bin/env python3
"""
CREB Monthly Housing Statistics Retriever
==========================================
Automatically downloads the latest monthly housing statistics PDFs
from https://www.creb.com/Housing_Statistics/

Reports downloaded:
  - City of Calgary Monthly Stats Package
  - Calgary Regional Monthly Stats Package
  - Calgary Monthly Short Summary (snapshot)
  - Regional Monthly Stats Package (snapshot)

Usage:
  python creb_monthly_retrieval.py               # Download current month
  python creb_monthly_retrieval.py --month 02 --year 2026   # Specific month
  python creb_monthly_retrieval.py --all-available          # All listed months

Scheduling (run automatically each month):
  - Linux/macOS: Add to crontab — see SCHEDULING section below
  - Windows:     Use Task Scheduler — see SCHEDULING section below
"""

import os
import sys
import argparse
import requests
import logging
from datetime import datetime, date
from pathlib import Path

# ── Configuration ────────────────────────────────────────────────────────────

BASE_URL = "https://www.creb.com/Housing_Statistics/documents"
SNAPSHOT_BASE = "https://www.creb.com/-/media/Public/CREBcom/Housing_Statistics"

# Where downloaded PDFs are saved (change this to your preferred folder)
OUTPUT_DIR = Path("./creb_housing_stats")

# Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)

# ── Report definitions ────────────────────────────────────────────────────────

def build_urls(month: int, year: int) -> list[dict]:
    """Return list of {name, url, filename} dicts for a given month/year."""
    mm = f"{month:02d}"
    yyyy = str(year)

    reports = [
        {
            "name": "Calgary Monthly Stats Package",
            "url": f"{BASE_URL}/{mm}_{yyyy}_Calgary_Monthly_Stats_Package.pdf",
            "filename": f"{yyyy}-{mm}_Calgary_Monthly_Stats_Package.pdf",
        },
        {
            "name": "Regional Monthly Stats Package",
            "url": f"{BASE_URL}/{mm}_{yyyy}_Regional_Monthly_Stats_Package.pdf",
            "filename": f"{yyyy}-{mm}_Regional_Monthly_Stats_Package.pdf",
        },
    ]

    # Snapshots (these are always the current month — no date in URL)
    if month == datetime.now().month and year == datetime.now().year:
        reports += [
            {
                "name": "Calgary Monthly Short Summary (snapshot)",
                "url": f"{SNAPSHOT_BASE}/Calgary_Monthly_Short_Summary.pdf",
                "filename": f"{yyyy}-{mm}_Calgary_Monthly_Short_Summary.pdf",
            },
            {
                "name": "Regional Monthly Stats Snapshot",
                "url": f"{SNAPSHOT_BASE}/Regional_Monthly_Stats_Package.pdf",
                "filename": f"{yyyy}-{mm}_Regional_Monthly_Stats_Snapshot.pdf",
            },
        ]

    return reports


# ── Download logic ────────────────────────────────────────────────────────────

def download_pdf(url: str, dest: Path, overwrite: bool = False) -> bool:
    """Download a PDF from url to dest. Returns True on success."""
    if dest.exists() and not overwrite:
        log.info("  ✓ Already exists, skipping: %s", dest.name)
        return True

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (compatible; CREB-Stats-Retriever/1.0; "
            "+https://github.com/your-org/creb-retriever)"
        )
    }

    try:
        resp = requests.get(url, headers=headers, timeout=30, stream=True)
        if resp.status_code == 404:
            log.warning("  ✗ Not found (404): %s", url)
            return False
        resp.raise_for_status()

        # Confirm it's actually a PDF
        content_type = resp.headers.get("Content-Type", "")
        if "pdf" not in content_type and not url.endswith(".pdf"):
            log.warning("  ✗ Unexpected content type (%s): %s", content_type, url)
            return False

        dest.write_bytes(resp.content)
        size_kb = len(resp.content) / 1024
        log.info("  ✓ Downloaded %.1f KB → %s", size_kb, dest.name)
        return True

    except requests.exceptions.RequestException as exc:
        log.error("  ✗ Request failed: %s — %s", url, exc)
        return False


def retrieve_month(month: int, year: int, output_dir: Path, overwrite: bool = False):
    """Download all reports for the given month/year."""
    month_dir = output_dir / f"{year}" / f"{month:02d}"
    month_dir.mkdir(parents=True, exist_ok=True)

    log.info("━━━  %s %d  ━━━", date(year, month, 1).strftime("%B"), year)

    reports = build_urls(month, year)
    results = {"ok": 0, "skip": 0, "fail": 0}

    for report in reports:
        log.info("Fetching: %s", report["name"])
        dest = month_dir / report["filename"]
        ok = download_pdf(report["url"], dest, overwrite=overwrite)
        if ok:
            if dest.stat().st_size > 0:
                results["ok"] += 1
            else:
                results["skip"] += 1
        else:
            results["fail"] += 1

    log.info(
        "Done: %d downloaded, %d skipped, %d failed",
        results["ok"], results["skip"], results["fail"],
    )
    return results


# ── CLI ───────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="Download CREB monthly housing statistics PDFs."
    )
    parser.add_argument(
        "--month", type=int, default=None,
        help="Month number (1-12). Defaults to current month.",
    )
    parser.add_argument(
        "--year", type=int, default=None,
        help="4-digit year. Defaults to current year.",
    )
    parser.add_argument(
        "--all-available", action="store_true",
        help="Download all months listed on the CREB website (2025–present).",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=OUTPUT_DIR,
        help=f"Directory to save PDFs (default: {OUTPUT_DIR}).",
    )
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Re-download even if the file already exists.",
    )
    return parser.parse_args()


def main():
    args = parse_args()
    now = datetime.now()

    if args.all_available:
        # All months from Jan 2025 through current month
        start = date(2025, 1, 1)
        end = date(now.year, now.month, 1)
        current = start
        while current <= end:
            retrieve_month(current.month, current.year, args.output_dir, args.overwrite)
            # Advance one month
            if current.month == 12:
                current = date(current.year + 1, 1, 1)
            else:
                current = date(current.year, current.month + 1, 1)
    else:
        month = args.month or now.month
        year = args.year or now.year
        retrieve_month(month, year, args.output_dir, args.overwrite)

    log.info("All done. Files saved to: %s", args.output_dir.resolve())


if __name__ == "__main__":
    main()


# ═══════════════════════════════════════════════════════════════════════════════
# SCHEDULING — Run this script automatically every month
# ═══════════════════════════════════════════════════════════════════════════════
#
# ── Linux / macOS (crontab) ──────────────────────────────────────────────────
#
#   Open your crontab:
#       crontab -e
#
#   Add this line to run on the 2nd of every month at 9:00 AM
#   (CREB typically publishes on the first business day of the month):
#
#       0 9 2 * * /usr/bin/python3 /path/to/creb_monthly_retrieval.py >> /path/to/creb_retrieval.log 2>&1
#
#   Tip: Replace /path/to/ with the actual path to this script and log file.
#
# ── Windows (Task Scheduler) ────────────────────────────────────────────────
#
#   1. Open Task Scheduler → Create Basic Task
#   2. Trigger: Monthly → Day 2 of every month, at 9:00 AM
#   3. Action: Start a program
#        Program:   C:\Python312\python.exe
#        Arguments: C:\path\to\creb_monthly_retrieval.py
#   4. Finish and enable the task.
#
# ── GitHub Actions (cloud, free) ────────────────────────────────────────────
#
#   Create .github/workflows/creb_stats.yml in your repo:
#
#     name: CREB Monthly Stats
#     on:
#       schedule:
#         - cron: "0 15 2 * *"   # 2nd of month at 9 AM MT (UTC-6)
#       workflow_dispatch:        # Allow manual runs
#     jobs:
#       download:
#         runs-on: ubuntu-latest
#         steps:
#           - uses: actions/checkout@v4
#           - uses: actions/setup-python@v5
#             with: { python-version: "3.12" }
#           - run: pip install requests
#           - run: python creb_monthly_retrieval.py
#           - uses: actions/upload-artifact@v4
#             with:
#               name: creb-stats-${{ github.run_id }}
#               path: creb_housing_stats/
#
# ═══════════════════════════════════════════════════════════════════════════════
