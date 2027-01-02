"""PostgreSQL storage for TrendWatcher.

The collector writes through this module. The public site never connects to
PostgreSQL directly; it reads the snapshot JSON generated from the database.
"""

from __future__ import annotations

import os
import re
import unicodedata
from collections import defaultdict


def normalize_name(value):
    text = unicodedata.normalize("NFKC", str(value or "")).casefold()
    text = re.sub(r"[^0-9a-zぁ-んァ-ヶ一-龠ー]+", " ", text)
    return " ".join(text.split())


def connect():
    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL is not set")

    try:
        import psycopg
    except ImportError as error:
        raise RuntimeError(
            "psycopg is not installed. Run: pip install -r backend/requirements.txt"
        ) from error

    return psycopg.connect(database_url)


def _upsert_products(cursor, products):
    count = 0
    for product in products:
        product_id = product.get("id")
        if not product_id or not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", product_id):
            continue
        cursor.execute(
            """
            INSERT INTO products (
                id, name_ja, name_en, trends_keyword, ebay_keyword,
                anilist_search, anilist_id, tags, is_active
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, true)
            ON CONFLICT (id) DO UPDATE SET
                name_ja = EXCLUDED.name_ja,
                name_en = EXCLUDED.name_en,
                trends_keyword = EXCLUDED.trends_keyword,
                ebay_keyword = EXCLUDED.ebay_keyword,
                anilist_search = EXCLUDED.anilist_search,
                anilist_id = EXCLUDED.anilist_id,
                tags = EXCLUDED.tags,
                is_active = true,
                updated_at = now()
            """,
            (
                product_id,
                product.get("name_ja") or product.get("name_en") or product_id,
                product.get("name_en") or product.get("name_ja") or product_id,
                product.get("trends_keyword"),
                product.get("ebay_keyword"),
                product.get("anilist_search"),
                product.get("anilist_id"),
                product.get("tags") or [],
            ),
        )
        count += 1
    return count


def _save_candidates(cursor, candidates, run_date, known_product_ids):
    accepted = 0
    saved = 0
    for candidate in candidates:
        name_ja = candidate.get("name_ja")
        name_en = candidate.get("name_en")
        normalized = normalize_name(name_en or name_ja)
        if not normalized:
            continue

        product_id = candidate.get("product_id")
        if product_id not in known_product_ids:
            product_id = None

        is_accepted = candidate.get("status") in ("accepted", "approved") or product_id is not None
        status = "accepted" if is_accepted else "rejected"
        reject_reason = None if is_accepted else "quality gate not passed yet"
        source = candidate.get("source")
        sources = candidate.get("sources") or ([source] if source else [])

        cursor.execute(
            """
            INSERT INTO candidates (
                found_date, normalized_name, name_ja, name_en, product_id,
                country_code, sources, ip_score, status, reject_reason
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (found_date, normalized_name, country_code) DO UPDATE SET
                name_ja = EXCLUDED.name_ja,
                name_en = EXCLUDED.name_en,
                product_id = EXCLUDED.product_id,
                sources = EXCLUDED.sources,
                ip_score = EXCLUDED.ip_score,
                status = EXCLUDED.status,
                reject_reason = EXCLUDED.reject_reason
            """,
            (
                run_date,
                normalized,
                name_ja,
                name_en,
                product_id,
                candidate.get("country") or candidate.get("country_code") or "GLOBAL",
                sources,
                candidate.get("ip_score"),
                status,
                reject_reason,
            ),
        )
        saved += 1
        accepted += int(is_accepted)
    return saved, accepted


def _save_metrics(cursor, rows):
    count = 0
    for row in rows:
        trends_score = row.get("trends_score")
        if trends_score is not None:
            trends_score = round(float(trends_score))
        cursor.execute(
            """
            INSERT INTO daily_metrics (
                metric_date, product_id, country_code, trends_score,
                ebay_count, etsy_count, rakuten_count, yahoo_count,
                ebay_median_price, review_growth, favorite_count, wiki_views, score,
                collected_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
            ON CONFLICT (metric_date, product_id, country_code) DO UPDATE SET
                trends_score = EXCLUDED.trends_score,
                ebay_count = EXCLUDED.ebay_count,
                etsy_count = EXCLUDED.etsy_count,
                rakuten_count = EXCLUDED.rakuten_count,
                yahoo_count = EXCLUDED.yahoo_count,
                ebay_median_price = EXCLUDED.ebay_median_price,
                review_growth = EXCLUDED.review_growth,
                favorite_count = EXCLUDED.favorite_count,
                wiki_views = EXCLUDED.wiki_views,
                score = EXCLUDED.score,
                collected_at = now()
            """,
            (
                row["date"],
                row["product_id"],
                row["country"],
                trends_score,
                row.get("ebay_count"),
                row.get("etsy_count"),
                row.get("rakuten_count"),
                row.get("yahoo_count"),
                row.get("ebay_median_price"),
                row.get("review_growth"),
                row.get("favorite_count"),
                row.get("wiki_views"),
                row.get("score"),
            ),
        )
        count += 1
    return count


def _save_rankings(cursor, rows, run_date):
    by_country = defaultdict(list)
    for row in rows:
        by_country[row["country"]].append(row)

    count = 0
    for country_code, country_rows in by_country.items():
        cursor.execute(
            "DELETE FROM rankings WHERE ranking_date = %s AND country_code = %s",
            (run_date, country_code),
        )
        ranked = sorted(
            country_rows,
            key=lambda row: (
                -(row.get("score") or 0),
                -(row.get("wiki_views") or 0),
                -(row.get("trends_score") or 0),
                row["product_id"],
            ),
        )[:10]
        for rank, row in enumerate(ranked, start=1):
            cursor.execute(
                """
                INSERT INTO rankings (ranking_date, country_code, product_id, rank, score)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (run_date, country_code, row["product_id"], rank, row.get("score") or 0),
            )
            count += 1
    return count


def _save_factors(cursor, factors, known_product_ids):
    count = 0
    for factor in factors:
        product_id = factor.get("product_id")
        source_url = (factor.get("source_url") or "").strip()
        if product_id not in known_product_ids or not source_url:
            continue
        country_code = factor.get("country") or factor.get("country_code") or "GLOBAL"
        event_date = factor.get("event_date")
        title = factor.get("title") or "要因"
        cursor.execute(
            """
            DELETE FROM factors
            WHERE product_id = %s
              AND country_code = %s
              AND event_date IS NOT DISTINCT FROM %s
              AND title = %s
            """,
            (product_id, country_code, event_date, title),
        )
        cursor.execute(
            """
            INSERT INTO factors (
                product_id, country_code, event_date, title, description, source_url
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                product_id,
                country_code,
                event_date,
                title,
                factor.get("description") or "",
                source_url,
            ),
        )
        count += 1
    return count


def save_collection(products, rows, candidates, factors, run_date, error_summary=None):
    """Save one collector run and return counts for logging."""
    with connect() as connection:
        with connection.cursor() as cursor:
            _upsert_products(cursor, products)
            known_product_ids = {product["id"] for product in products if product.get("id")}
            candidate_count, accepted_count = _save_candidates(
                cursor, candidates, run_date, known_product_ids
            )
            metric_count = _save_metrics(cursor, rows)
            ranking_count = _save_rankings(cursor, rows, run_date) if rows else 0
            factor_count = _save_factors(cursor, factors, known_product_ids)

            if error_summary:
                status = "failed" if metric_count == 0 else "partial"
            else:
                status = "succeeded" if metric_count else "partial"

            cursor.execute(
                """
                INSERT INTO collection_runs (
                    run_date, finished_at, status, candidate_count,
                    accepted_count, metric_count, error_summary
                )
                VALUES (%s, now(), %s, %s, %s, %s, %s)
                """,
                (
                    run_date,
                    status,
                    candidate_count,
                    accepted_count,
                    metric_count,
                    error_summary,
                ),
            )

    return {
        "candidates": candidate_count,
        "accepted": accepted_count,
        "metrics": metric_count,
        "rankings": ranking_count,
        "factors": factor_count,
        "status": status,
    }


def load_products(limit=50):
    """Load active products already accepted into the database."""
    with connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name_ja, name_en, trends_keyword, ebay_keyword,
                       anilist_search, anilist_id, tags
                FROM products
                WHERE is_active = true
                ORDER BY updated_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            columns = [column.name for column in cursor.description]
            return [dict(zip(columns, row)) for row in cursor.fetchall()]
