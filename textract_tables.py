#!/usr/bin/env python3
"""
Extract tables from S3 documents using AWS Textract and convert to Markdown.
"""

import json
import re
import sys
import time
import boto3
from pathlib import Path
from tabulate import tabulate
from textractor.parsers import response_parser

S3_BUCKET = "matey-jack-bedrock-batch"
S3_PREFIX = "EBU"
PILOT_PREFIXES = "001 002 039 114 116 151 163 189 199 215 221 226 231 238".split(" ")
AWS_REGION = "eu-central-1"
AWS_PROFILE = "llm-user"

POLL_INTERVAL_SECONDS = 30
OUTPUT_DIR = Path("output")


def make_clients(region: str, profile: str):
    session = boto3.Session(profile_name=profile, region_name=region)
    s3 = session.client("s3")
    textract = session.client("textract")
    return s3, textract, region


def list_s3_files(s3_client, bucket: str, prefix: str) -> list[str]:
    keys = []
    paginator = s3_client.get_paginator("list_objects_v2")
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            keys.append(obj["Key"])
    return keys


def start_analysis(textract_client, bucket: str, key: str) -> str:
    response = textract_client.start_document_analysis(
        DocumentLocation={"S3Object": {"Bucket": bucket, "Name": key}},
        FeatureTypes=["TABLES"],
    )
    return response["JobId"]


def poll_until_complete(textract_client, job_id: str) -> dict:
    while True:
        response = textract_client.get_document_analysis(JobId=job_id)
        status = response["JobStatus"]
        print(f"  Job {job_id}: {status}")
        if status == "SUCCEEDED":
            return collect_all_pages(textract_client, job_id, response)
        elif status == "FAILED":
            raise RuntimeError(
                f"Textract job {job_id} failed: {response.get('StatusMessage', 'no message')}"
            )
        time.sleep(POLL_INTERVAL_SECONDS)


def collect_all_pages(textract_client, job_id: str, first_response: dict) -> dict:
    """Collect all paginated blocks from a completed job."""
    all_blocks = list(first_response.get("Blocks", []))
    next_token = first_response.get("NextToken")
    while next_token:
        page = textract_client.get_document_analysis(JobId=job_id, NextToken=next_token)
        all_blocks.extend(page.get("Blocks", []))
        next_token = page.get("NextToken")
    result = dict(first_response)
    result["Blocks"] = all_blocks
    result.pop("NextToken", None)
    return result


def convert_to_markdown(json_path: Path, md_path: Path) -> None:
    raw_response = json.loads(json_path.read_text())
    document = response_parser.parse(raw_response)

    lines = []
    for page in document.pages:
        lines.append(f"---\n")
        page_text = re.sub(r"\n{2,}", "\n", page.get_text())
        lines.append(page_text)
        for table in page.tables:
            grid = [[""] * table.column_count for _ in range(table.row_count)]
            for cell in table.children:
                r, c = cell.row_index - 1, cell.col_index - 1
                if 0 <= r < table.row_count and 0 <= c < table.column_count:
                    grid[r][c] = cell.text
            lines.append("\n")
            lines.append(tabulate(grid[1:], headers=grid[0], tablefmt="github"))
            lines.append("\n")

    md_path.write_text("\n".join(lines))
    print(f"  Saved markdown -> {md_path}")


def process_file_via_aws(
    s3_client,
    textract_client,
    bucket: str,
    key: str,
    out_dir: Path,
) -> None:
    safe_name = key.replace("/", "_")
    json_path = out_dir / f"{safe_name}.json"
    md_path = out_dir / f"{safe_name}.md"

    print(f"  Starting Textract job for s3://{bucket}/{key}")
    job_id = start_analysis(textract_client, bucket, key)
    print(f"  Job ID: {job_id}")

    raw_response = poll_until_complete(textract_client, job_id)
    json_path.write_text(json.dumps(raw_response, indent=2, default=str))
    print(f"  Saved raw response -> {json_path}")

    convert_to_markdown(json_path, md_path)


def main():
    if len(sys.argv) == 2:
        json_path = Path(sys.argv[1])
        convert_to_markdown(json_path, json_path.with_suffix(".md"))
        return

    OUTPUT_DIR.mkdir(exist_ok=True)

    # Determine which pilots already have all their JSON results locally.
    pilots_needing_aws = []
    for pilot in PILOT_PREFIXES:
        existing = sorted(OUTPUT_DIR.glob(f"{S3_PREFIX}_{pilot}_*.json"))
        if existing:
            print(f"\nPilot {pilot}: found {len(existing)} local JSON file(s), skipping AWS.")
            for json_path in existing:
                md_path = json_path.with_suffix(".md")
                try:
                    convert_to_markdown(json_path, md_path)
                except Exception as e:
                    print(f"  ERROR converting {json_path.name}: {e}")
        else:
            pilots_needing_aws.append(pilot)

    if not pilots_needing_aws:
        print("\nDone.")
        return

    # Only connect to AWS for pilots that have no local JSON yet.
    print(f"\nConnecting to AWS for pilots: {' '.join(pilots_needing_aws)}")
    s3_client, textract_client, _region = make_clients(AWS_REGION, AWS_PROFILE)

    for pilot in pilots_needing_aws:
        prefix = f"{S3_PREFIX}/{pilot}"
        print(f"\nDiscovering files under s3://{S3_BUCKET}/{prefix}")
        keys = list_s3_files(s3_client, S3_BUCKET, prefix)
        if not keys:
            print(f"  No files found for prefix {prefix}")
            continue
        for key in keys:
            try:
                process_file_via_aws(s3_client, textract_client, S3_BUCKET, key, OUTPUT_DIR)
            except Exception as e:
                print(f"  ERROR processing {key}: {e}")

    print("\nDone.")


if __name__ == "__main__":
    main()
