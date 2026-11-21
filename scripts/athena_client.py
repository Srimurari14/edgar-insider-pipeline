# athena_client.py

import time
import boto3
import os

DATABASE = "edgar_form4"
OUTPUT_LOCATION = "s3://edgar-form4-sri/athena-query-results/"
MAX_WAIT_SECONDS = 60  # give up if a query takes longer than this
MAX_ROWS_RETURNED = 10  # trim results before they enter the agent's conversation

def get_athena_client():
    if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
        return boto3.client("athena", region_name="us-east-1")

    sts = boto3.client("sts")
    assumed = sts.assume_role(
        RoleArn="arn:aws:iam::221082190990:role/edgar-agent-role",
        RoleSessionName="edgar-agent-session",
    )
    creds = assumed["Credentials"]
    return boto3.client(
        "athena",
        region_name="us-east-1",
        aws_access_key_id=creds["AccessKeyId"],
        aws_secret_access_key=creds["SecretAccessKey"],
        aws_session_token=creds["SessionToken"],
    )

def is_read_only(sql: str) -> bool:
    """Rejects anything that isn't a plain SELECT, before it reaches Athena."""
    stripped = sql.strip().upper()
    return stripped.startswith("SELECT") or stripped.startswith("WITH")


def _execute(sql: str, wait_seconds: int = MAX_WAIT_SECONDS) -> dict:
    """Run a statement against Athena and wait for it to finish.
    No read-only check. Internal helper, used by run_query (after its own
    read-only gate) and by run_statement (for trusted DDL like MSCK REPAIR).
    Returns {success, query_id} or {success: False, error}."""
    client = get_athena_client()
    try:
        response = client.start_query_execution(
            QueryString=sql,
            QueryExecutionContext={"Database": DATABASE},
            ResultConfiguration={"OutputLocation": OUTPUT_LOCATION},
        )
    except Exception as e:
        return {"success": False, "error": f"Failed to start query: {e}"}

    query_id = response["QueryExecutionId"]

    waited = 0
    while waited < wait_seconds:
        status = client.get_query_execution(QueryExecutionId=query_id)
        state = status["QueryExecution"]["Status"]["State"]
        if state == "SUCCEEDED":
            return {"success": True, "query_id": query_id, "client": client}
        elif state in ("FAILED", "CANCELLED"):
            reason = status["QueryExecution"]["Status"].get("StateChangeReason", "Unknown error")
            return {"success": False, "error": reason}
        time.sleep(1)
        waited += 1
    return {"success": False, "error": f"Query timed out after {wait_seconds} seconds"}


def run_statement(sql: str, wait_seconds: int = 120) -> dict:
    """Run a trusted non-SELECT statement (e.g. MSCK REPAIR TABLE) with NO
    read-only check. Only for pipeline/backfill code you control, never for
    the agent. MSCK on a large table can take a while, so the default wait is
    longer than a normal query. Returns {success} or {success: False, error}."""
    res = _execute(sql, wait_seconds=wait_seconds)
    if not res.get("success"):
        return res
    return {"success": True}


def run_query(sql: str) -> dict:
    if not is_read_only(sql):
        return {"success": False, "error": "Only SELECT queries are allowed. This query was rejected before execution."}

    res = _execute(sql)
    if not res.get("success"):
        return res

    client = res["client"]
    query_id = res["query_id"]
    try:
        result = client.get_query_results(QueryExecutionId=query_id)
    except Exception as e:
        return {"success": False, "error": f"Failed to fetch results: {e}"}

    rows = result["ResultSet"]["Rows"]
    if not rows:
        return {"success": True, "rows": []}

    headers = [col["VarCharValue"] for col in rows[0]["Data"]]
    data_rows = []
    for row in rows[1:]:
        values = [col.get("VarCharValue", "") for col in row["Data"]]
        data_rows.append(dict(zip(headers, values)))

    if len(data_rows) > MAX_ROWS_RETURNED:
        return {
            "success": True,
            "rows": data_rows[:MAX_ROWS_RETURNED],
            "truncated": True,
            "rows_returned": MAX_ROWS_RETURNED,
        }

    return {"success": True, "rows": data_rows, "truncated": False}