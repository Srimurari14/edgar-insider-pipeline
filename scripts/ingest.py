# ingest.py
import os
import time
import urllib.error

from scripts.config import ARCHIVES_BASE, BRONZE_PREFIX, SLEEP
from scripts.storage import exists, write_bytes
from scripts.utils import get

if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
    FAILED_LOG = "/tmp/failed_fetches.txt"
else:
    FAILED_LOG = "failed_fetches.txt"


def _log_failure(filing_date, url, reason):
    """Append a failed fetch to the punch-list. Never raises: a logging
    failure must not crash ingestion."""
    try:
        with open(FAILED_LOG, "a") as f:
            f.write(f"{filing_date}\t{url}\t{reason}\n")
        print(f"LOGGED FAILURE: {url} ({reason})")
    except OSError:
        print(f"FAILURE (unlogged): {url} ({reason})")


def ingest(rows):
    print("Starting ingest...")
    for i, row in rows.iterrows():
        filing_date = str(row["date_filed"]).strip()
        filename = row["filename"]

        url = ARCHIVES_BASE + filename
        accession = os.path.basename(filename)
        file_path = f"{BRONZE_PREFIX}/filing_date={filing_date}/{accession}"

        if exists(file_path):
            continue

        try:
            raw = get(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                continue
            _log_failure(filing_date, url, f"HTTP {e.code}")
            continue
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            _log_failure(filing_date, url, str(e))
            continue

        time.sleep(SLEEP)
        write_bytes(file_path, raw)

    print(f"raw files written to {BRONZE_PREFIX}")
