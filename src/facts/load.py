"""Plan or execute bounded insert-only Athena merges for F3 JSON Lines."""

import argparse
import json
import re
import sys
import time
from datetime import UTC, datetime
from decimal import Decimal
from itertools import batched

import boto3

from .schema import FIELDS, PROVENANCE


def literal(value, kind):
    if value is None:
        sql_type = "varchar" if kind == "string" else kind
        return f"CAST(NULL AS {sql_type})"
    if not isinstance(value, str):
        raise TypeError("Expected string or null")
    if kind == "timestamp":
        instant = datetime.fromisoformat(value)
        if instant.tzinfo:
            instant = instant.astimezone(UTC).replace(tzinfo=None)
        return f"TIMESTAMP '{instant.isoformat(' ', timespec='milliseconds')}'"
    if kind.startswith("decimal"):
        if not re.fullmatch(r"[0-9]{1,20}(?:\.[0-9]{1,18})?", value):
            raise ValueError("Price does not fit decimal(38,18)")
        return f"CAST('{Decimal(value):f}' AS {kind})"
    return "'" + value.replace("'", "''") + "'"


def project(row):
    row = row.copy()
    kind, value = row.pop("kind"), row.pop("value")
    row.pop("services")  # service associations belong in announcements
    if kind == "release_status":
        row["status"] = value
        return "release_status_statements", row
    if kind == "region_example":
        row.update(region=value, status="region_example")
        return "availability_statements", row
    raise ValueError(f"Unknown announcement claim {kind}")


def merge_sql(table, batch):
    fields = PROVENANCE + FIELDS[table]
    names = [name for name, _ in fields]
    rows = {}
    for row in batch:
        unexpected = row.keys() - set(names)
        if unexpected:
            raise ValueError(f"Unexpected fields for {table}: {sorted(unexpected)}")
        for key in (
            "statement_id",
            "source_url",
            "source_version",
            "content_sha256",
            "observed_at",
        ):
            if not row.get(key):
                raise ValueError(f"Missing {key}")
        rows.setdefault(row["statement_id"], row)
    columns = ", ".join(f'"{name}"' for name in names)
    values = ",\n".join(
        "(" + ", ".join(literal(row.get(name), kind) for name, kind in fields) + ")"
        for row in rows.values()
    )
    refs = ", ".join(f's."{name}"' for name in names)
    sql = (
        f'MERGE INTO "release_radar"."{table}" t USING (VALUES {values}) AS s ({columns}) '
        f"ON t.statement_id = s.statement_id WHEN NOT MATCHED THEN INSERT ({columns}) VALUES ({refs})"
    )
    if len(sql.encode()) > 262144:
        raise ValueError("Athena query exceeds 256 KiB; reduce --batch-size")
    return sql


def run(client, sql, args):
    query = client.start_query_execution(
        QueryString=sql,
        WorkGroup=args.workgroup,
        QueryExecutionContext={"Catalog": args.catalog, "Database": "release_radar"},
    )["QueryExecutionId"]
    print(f"Submitted {query}", file=sys.stderr, flush=True)
    while True:
        status = client.get_query_execution(QueryExecutionId=query)["QueryExecution"][
            "Status"
        ]
        if status["State"] == "SUCCEEDED":
            return
        if status["State"] in {"FAILED", "CANCELLED"}:
            raise RuntimeError(status.get("StateChangeReason", status["State"]))
        time.sleep(2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--table", choices=[*FIELDS, "announcement_claims"], required=True
    )
    parser.add_argument("--batch-size", type=int, default=100)
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--catalog")
    parser.add_argument("--workgroup")
    parser.add_argument("--max-queries", type=int)
    args = parser.parse_args()
    if args.batch_size < 1 or args.batch_size > 500:
        parser.error("batch size must be 1–500")
    if args.execute and not (
        args.catalog and args.workgroup and (args.max_queries or 0) > 0
    ):
        parser.error(
            "--execute requires --catalog, --workgroup and a positive --max-queries"
        )
    client = boto3.client("athena", region_name="us-east-1") if args.execute else None
    count = 0
    for batch in batched(map(json.loads, sys.stdin), args.batch_size):
        groups = {}
        for row in batch:
            table, record = (
                project(row)
                if args.table == "announcement_claims"
                else (args.table, row)
            )
            groups.setdefault(table, []).append(record)
        for table, records in groups.items():
            sql = merge_sql(table, records)
            count += 1
            if args.execute:
                if count > args.max_queries:
                    parser.exit(
                        1, "Query limit reached; earlier batches may have committed\n"
                    )
                run(client, sql, args)
            else:
                print(sql + ";")
    print(
        f"{count} queries {'completed' if args.execute else 'planned'}", file=sys.stderr
    )


if __name__ == "__main__":
    main()
