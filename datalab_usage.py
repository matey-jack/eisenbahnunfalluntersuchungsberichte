#!/usr/bin/env python3
"""Query the DataLab usage API and summarize pages processed and costs."""

import sys
from datetime import datetime, timedelta, timezone

import requests

from datalab_sdk.settings import settings


def fetch_usage(start_date: datetime, end_date: datetime) -> dict:
    url = f"{settings.DATALAB_HOST}/api/v1/usage"
    headers = {
        "X-Api-Key": settings.DATALAB_API_KEY,
        "User-Agent": "datalab-usage-script/1.0",
    }
    params = {
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
    }
    response = requests.get(url, headers=headers, params=params)
    response.raise_for_status()
    return response.json()


def print_usage(data: dict) -> None:
    period = data.get("period", {})
    print(f"Period: {period.get('start')} → {period.get('end')}")
    print()

    # Per-request-type breakdown
    by_type = data.get("by_request_type", {})
    if by_type:
        print(f"{'Request type':<20} {'Successful':>12} {'Failed':>8} {'Pages OK':>10} {'Pages fail':>12} {'Cost':>12}")
        print("-" * 78)

    total_pages = 0
    total_cost = 0.0
    has_cost = False

    for req_type, stats in by_type.items():
        pages = stats.get("successful_pages_processed", 0) or 0
        pages_failed = stats.get("failed_pages_processed", 0) or 0
        cost = stats.get("cost", None)
        total_pages += pages
        if cost is not None:
            total_cost += cost
            has_cost = True
            cost_str = f"${cost:.4f}"
        else:
            cost_str = "N/A"
        print(
            f"{req_type:<20} {stats.get('successful_requests', 0):>12} "
            f"{stats.get('failed_requests', 0):>8} {pages:>10} {pages_failed:>12} {cost_str:>12}"
        )

    # Fall back to summary if no by_type data
    if not by_type:
        summary = data.get("summary", {})
        total_pages = (summary.get("successful_pages_processed", 0) or 0)
        cost = summary.get("cost", None)
        if cost is not None:
            total_cost = cost
            has_cost = True
        print(f"Total requests : {summary.get('total_requests', 'N/A')}")
        print(f"  Successful   : {summary.get('successful_requests', 'N/A')}")
        print(f"  Failed       : {summary.get('failed_requests', 'N/A')}")

    print()
    print(f"Total pages processed : {total_pages:,}")
    if has_cost:
        print(f"Total cost            : ${total_cost:.4f}")
        if total_pages > 0:
            cost_per_1k = (total_cost / total_pages) * 1000
            print(f"Average cost/1k pages : ${cost_per_1k:.4f}")
    else:
        print("Cost data             : not available in API response")


def main() -> None:
    if not settings.DATALAB_API_KEY:
        print("Error: DATALAB_API_KEY is not set.", file=sys.stderr)
        sys.exit(1)

    # Default: last 7 days (max allowed by the API)
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=7)

    print(f"Querying {settings.DATALAB_HOST}/api/v1/usage …")
    print()

    data = fetch_usage(start, end)
    print_usage(data)


if __name__ == "__main__":
    main()
