#!/usr/bin/env python3
"""Export the latest PostgreSQL rankings as data/snapshot.json."""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from collect import load_env
from db import connect

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS_PATH = ROOT / "data" / "products.json"
DEFAULT_OUTPUT = ROOT / "data" / "snapshot.json"


def json_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def rows_as_dicts(cursor):
    columns = [column.name for column in cursor.description]
    return [
        {column: json_value(value) for column, value in zip(columns, row)}
        for row in cursor.fetchall()
    ]


def build_snapshot(connection, ranking_date=None):
    master = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8"))

    with connection.cursor() as cursor:
        if ranking_date is None:
            cursor.execute("SELECT max(ranking_date) FROM rankings")
            ranking_date = cursor.fetchone()[0]
        if ranking_date is None:
            raise RuntimeError("No rankings found; keeping the previous snapshot")

        cursor.execute(
            """
            SELECT
                r.product_id,
                r.country_code AS country,
                r.ranking_date AS date,
                r.rank,
                m.trends_score,
                m.ebay_count,
                m.etsy_count,
                m.rakuten_count,
                m.yahoo_count,
                m.ebay_median_price,
                m.review_growth,
                m.favorite_count,
                m.wiki_views,
                r.score
            FROM rankings r
            LEFT JOIN daily_metrics m
              ON m.metric_date = r.ranking_date
             AND m.product_id = r.product_id
             AND m.country_code = r.country_code
            WHERE r.ranking_date = %s
            ORDER BY r.country_code, r.rank
            """,
            (ranking_date,),
        )
        rows = rows_as_dicts(cursor)
        if not rows:
            raise RuntimeError(f"No rankings found for {ranking_date}; keeping the previous snapshot")

        product_ids = sorted({row["product_id"] for row in rows})
        cursor.execute(
            """
            SELECT id, name_ja, name_en, trends_keyword, ebay_keyword,
                   anilist_search, anilist_id, tags
            FROM products
            WHERE id = ANY(%s) AND is_active = true
            ORDER BY id
            """,
            (product_ids,),
        )
        products = rows_as_dicts(cursor)

        for row in rows:
            cursor.execute(
                """
                SELECT metric_date, trends_score
                FROM daily_metrics
                WHERE product_id = %s
                  AND country_code = %s
                  AND metric_date <= %s
                  AND trends_score IS NOT NULL
                ORDER BY metric_date DESC
                LIMIT 14
                """,
                (row["product_id"], row["country"], ranking_date),
            )
            history = list(reversed(rows_as_dicts(cursor)))
            row["history"] = [item["trends_score"] for item in history]
            row["history_dates"] = [item["metric_date"] for item in history]
            row["factor_text"] = ""

        cursor.execute(
            """
            SELECT product_id, country_code AS country, event_date, title,
                   description, source_url
            FROM factors
            WHERE product_id = ANY(%s) AND source_url IS NOT NULL
            ORDER BY event_date DESC NULLS LAST, id DESC
            """,
            (product_ids,),
        )
        factors = rows_as_dicts(cursor)
        for factor in factors:
            if factor["country"] == "GLOBAL":
                factor["country"] = None
            factor["status"] = "verified"

        cursor.execute(
            """
            SELECT product_id, name_ja, name_en, country_code AS country,
                   sources, status
            FROM candidates
            WHERE found_date = %s AND status = 'accepted'
            ORDER BY country_code, normalized_name
            """,
            (ranking_date,),
        )
        candidates = rows_as_dicts(cursor)
        for candidate in candidates:
            if candidate["country"] == "GLOBAL":
                candidate["country"] = None
            candidate["source"] = ", ".join(candidate.pop("sources") or [])
            candidate["signal"] = ""

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "date": ranking_date.isoformat() if hasattr(ranking_date, "isoformat") else str(ranking_date),
        "mode": "api",
        "countries": master["countries"],
        "products": products,
        "rows": rows,
        "factors": factors,
        "candidates": candidates,
        "anilist": {},
    }


def main():
    parser = argparse.ArgumentParser(description="Export TrendWatcher snapshot JSON")
    parser.add_argument("--date", help="Ranking date to export (YYYY-MM-DD)")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JSON path")
    args = parser.parse_args()

    load_env()
    with connect() as connection:
        snapshot = build_snapshot(connection, args.date)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(output_path)
    print(f"Wrote {len(snapshot['rows'])} rows to {output_path}")


if __name__ == "__main__":
    main()
