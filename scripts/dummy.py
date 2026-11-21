import urllib.error
from datetime import date, timedelta
from scripts.fetch import discover
from scripts.ingest import ingest
from scripts.parse import parse
from scripts.athena_client import run_statement

START = date(2026, 1, 1)
END   = date(2026, 1, 31)

def daterange(start, end):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)

for d in daterange(START, END):
    try:
        df = discover(d)
        ingest(df)
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            print(f"No index for {d} (weekend/holiday), skipping")
            continue
        raise

parse()

print("Repairing partitions...")
res = run_statement("MSCK REPAIR TABLE silver_form4_transactions")
print("Repair result:", res.get("success"))
if not res.get("success"):
    print(" Repair did not run")