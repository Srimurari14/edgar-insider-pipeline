import urllib.error
from datetime import date, timedelta

from scripts.fetch import discover
from scripts.ingest import ingest
from scripts.parse import parse
from scripts.athena_client import run_statement

START = date(2026, 12, 5)
END   = date(2026, 12, 11)


def daterange(start, end):
    d = start
    while d <= end:
        if d.weekday() < 5:
            yield d
        d += timedelta(days=1)


for d in daterange(START, END):
    day_str = d.strftime("%Y-%m-%d")
    try:
        df = discover(d)
        ingest(df)
    except urllib.error.HTTPError as e:
        if e.code in (403, 404):
            print(f"No index for {day_str} (weekend/holiday), skipping")
            continue
        raise
    parse(filing_date=day_str)

print("Repairing partitions...")
res = run_statement("MSCK REPAIR TABLE silver_form4_transactions")
print("Repair result:", res.get("success"))
if not res.get("success"):
    print(" Repair did not run")