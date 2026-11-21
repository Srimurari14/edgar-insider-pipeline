# parse_handler.py
from datetime import date, timedelta
from scripts.parse import parse


def handler(event, context):
    current_date = date.today() - timedelta(days=1)

    if current_date.weekday() >= 5:
        print(f"{current_date.strftime('%Y-%m-%d')}: weekend, no data to parse")
        return {"statusCode": 200, "status": "weekend, skipped"}

    target = current_date.strftime("%Y-%m-%d")
    result = parse(filing_date=target)
    return {"statusCode": 200, **result}