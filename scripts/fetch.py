import json
import math
import os
import time

import pandas as pd

from scripts.config import COLS, DAILY_INDEX_URL, SLEEP, USE_S3
from scripts.utils import get


def discover(dte):
    print(f"Starting fetch for {dte.strftime('%Y-%m-%d')}...")
    year = dte.year
    qtr = math.ceil(dte.month / 3)
    dt_str = dte.strftime("%Y%m%d")

    time.sleep(SLEEP)
    url = DAILY_INDEX_URL.format(year=year, qtr=qtr, date=dt_str)
    raw = get(url).decode("utf-8", errors="replace")
    entries = json.loads(raw)

    form4_rows = []
    for e in entries:
        if e.get("formType") != "4":
            continue
        form4_rows.append([
            e.get("cik", ""),
            e.get("companyName", ""),
            e.get("formType", ""),
            e.get("dateFiled", ""),
            e.get("fileName", ""),
        ])

    print(f"{dt_str}: {len(form4_rows)} Form 4 filings")
    df = pd.DataFrame(form4_rows, columns=COLS)

    if not USE_S3:
        os.makedirs("data/discovery", exist_ok=True)
        out = f"data/discovery/{dt_str}.csv"
        df.to_csv(out, header=True, index=False)
        print(f"data saved to {out}")

    return df
