#!/usr/bin/env python3
"""Create Airtable tables using pyairtable.

Reads a schema JSON file and creates the table. Skips if it already exists.

Usage:
    # Create the Competitor Ads table:
    python3 setup_table.py --base-id appXXXXXXXXXXXXXXX

    # Create the UGC Briefs table:
    python3 setup_table.py --base-id appXXXXXXXXXXXXXXX --schema briefs_schema.json

    # Create both tables:
    python3 setup_table.py --base-id appXXXXXXXXXXXXXXX --all
"""
import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

REPO_ROOT = Path(__file__).parent


def create_table_from_schema(api, base, schema_path: Path) -> None:
    with open(schema_path) as f:
        schema_def = json.load(f)

    table_name = schema_def["table_name"]
    fields = schema_def["fields"]
    description = schema_def.get("description", "")

    # Check if table already exists
    try:
        schema = base.schema()
        for t in schema.tables:
            if t.name == table_name:
                print(f"Table '{table_name}' already exists (id: {t.id}). Skipping.")
                print(f"Fields: {', '.join(f.name for f in t.fields)}")
                return
    except Exception as e:
        print(f"Warning: could not read base schema ({e}). Attempting table creation anyway.")

    print(f"Creating table '{table_name}' with {len(fields)} fields...")

    try:
        table = base.create_table(
            table_name,
            fields=fields,
            description=description,
        )
        print(f"Created! Table ID: {table.id}")
        print(f"Fields: {', '.join(f['name'] for f in fields)}")
    except Exception as e:
        sys.exit(f"Failed to create table '{table_name}': {e}")


def main():
    parser = argparse.ArgumentParser(description="Create Airtable tables for UGC Brief Builder")
    parser.add_argument("--base-id", required=True, help="Airtable base ID (starts with app...)")
    parser.add_argument("--schema", default="schema.json", help="Schema JSON file to use (default: schema.json)")
    parser.add_argument("--all", action="store_true", help="Create all tables (Competitor Ads + UGC Briefs)")
    args = parser.parse_args()

    pat = os.getenv("AIRTABLE_PAT")
    if not pat:
        sys.exit("AIRTABLE_PAT not set in .env — add it and try again.")

    from pyairtable import Api

    api = Api(pat)
    base = api.base(args.base_id)

    if args.all:
        for schema_file in ["schema.json", "briefs_schema.json"]:
            schema_path = REPO_ROOT / schema_file
            if schema_path.exists():
                create_table_from_schema(api, base, schema_path)
            else:
                print(f"Schema file not found: {schema_path}")
    else:
        schema_path = REPO_ROOT / args.schema
        if not schema_path.exists():
            sys.exit(f"Schema file not found: {schema_path}")
        create_table_from_schema(api, base, schema_path)


if __name__ == "__main__":
    main()
