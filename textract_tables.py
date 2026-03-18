#!/usr/bin/env python3
"""
Extract tables from S3 documents using AWS Textract and convert to Markdown.
"""

import json
import time
import boto3
from pathlib import Path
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


def process_file(
    s3_client,
    textract_client,
    region: str,
    bucket: str,
    key: str,
    out_dir: Path,
) -> None:
    safe_name = key.replace("/", "_")
    json_path = out_dir / f"{safe_name}.json"
    md_path = out_dir / f"{safe_name}.md"

    if json_path.exists():
        print(f"  JSON already exists, skipping AWS calls -> {json_path}")
        raw_response = json.loads(json_path.read_text())
    else:
        print(f"  Starting Textract job for s3://{bucket}/{key}")
        job_id = start_analysis(textract_client, bucket, key)
        print(f"  Job ID: {job_id}")

        raw_response = poll_until_complete(textract_client, job_id)

        json_path.write_text(json.dumps(raw_response, indent=2, default=str))
        print(f"  Saved raw response -> {json_path}")

    document = response_parser.parse(raw_response)
    markdown = document.get_text_and_words(config=None)  # fallback

    # Build markdown with tables rendered
    lines = []
    for page in document.pages:
        lines.append(f"## Page {page.id}\n")
        lines.append(page.get_text())
        for table in page.tables:
            lines.append("\n")
            lines.append(table.to_markdown())
            lines.append("\n")
    markdown = "\n".join(lines)

    md_path.write_text(markdown)
    print(f"  Saved markdown -> {md_path}")


def main():
    OUTPUT_DIR.mkdir(exist_ok=True)
    s3_client, textract_client, region = make_clients(AWS_REGION, AWS_PROFILE)

    for pilot in PILOT_PREFIXES:
        prefix = f"{S3_PREFIX}/{pilot}"
        print(f"\nDiscovering files under s3://{S3_BUCKET}/{prefix}")
        keys = list_s3_files(s3_client, S3_BUCKET, prefix)
        if not keys:
            print(f"  No files found for prefix {prefix}")
            continue
        for key in keys:
            try:
                process_file(s3_client, textract_client, region, S3_BUCKET, key, OUTPUT_DIR)
            except Exception as e:
                print(f"  ERROR processing {key}: {e}")

    print("\nDone.")


if __name__ == "__main__":
    main()
