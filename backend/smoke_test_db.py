#!/usr/bin/env python3
"""Smoke-test PostgreSQL writes without leaving test metrics behind."""

from __future__ import annotations

import json
from pathlib import Path

from collect import load_env
from db import connect, save_collection

ROOT = Path(__file__).resolve().parents[1]
TEST_DATE = "2000-01-01"


def main():
    load_env()
    master = json.loads((ROOT / "data" / "products.json").read_text(encoding="utf-8"))
    product = master["products"][0]
    rows = [
        {
            "product_id": product["id"],
            "country": "JP",
            "date": TEST_DATE,
            "trends_score": 42,
            "ebay_count": 123,
            "ebay_median_price": 2500,
            "etsy_count": None,
            "rakuten_count": None,
            "yahoo_count": None,
            "review_growth": None,
            "favorite_count": None,
            "score": 50.0,
        }
    ]

    result = save_collection([product], rows, [], [], TEST_DATE)
    print(f"save_collection: {result}")

    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT count(*) FROM daily_metrics WHERE metric_date = %s",
                (TEST_DATE,),
            )
            metric_count = cursor.fetchone()[0]
            cursor.execute(
                "SELECT count(*) FROM rankings WHERE ranking_date = %s",
                (TEST_DATE,),
            )
            ranking_count = cursor.fetchone()[0]
            print(f"daily_metrics={metric_count}, rankings={ranking_count}")

            cursor.execute("DELETE FROM rankings WHERE ranking_date = %s", (TEST_DATE,))
            cursor.execute("DELETE FROM daily_metrics WHERE metric_date = %s", (TEST_DATE,))
            cursor.execute("DELETE FROM collection_runs WHERE run_date = %s", (TEST_DATE,))

    if metric_count != 1 or ranking_count != 1:
        raise SystemExit("smoke test failed")
    print("smoke test ok; test rows deleted")


if __name__ == "__main__":
    main()
