#!/usr/bin/env python3
"""TrendScope data collector.

AniList is available without a key. eBay, Gemini, and Supabase are enabled
only when their environment variables are present. Google Trends is opt-in
because trendspyg's Explore path is rate-limit sensitive.
"""

from __future__ import annotations

import argparse
import base64
import json
import math
import os
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRODUCTS_PATH = ROOT / "data" / "products.json"
CANDIDATES_PATH = ROOT / "data" / "candidates.json"
OUTPUT_PATH = ROOT / "data" / "snapshot.json"
ENV_PATH = ROOT / ".env"

EBAY_MARKETPLACES = {
    "US": "EBAY_US",
    "GB": "EBAY_GB",
    "DE": "EBAY_DE",
    "FR": "EBAY_FR",
    "IT": "EBAY_IT",
    "ES": "EBAY_ES",
    "CA": "EBAY_CA",
    "AU": "EBAY_AU",
    "NL": "EBAY_NL",
    "PL": "EBAY_PL",
    "SG": "EBAY_SG",
    "HK": "EBAY_HK",
}


def load_env() -> None:
    if not ENV_PATH.exists():
        return
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def redact_url(url):
    parts = urllib.parse.urlsplit(url)
    query = []
    for key, value in urllib.parse.parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() in {"api_key", "key", "appid", "applicationid", "client_id", "client_secret", "access_token", "token"}:
            value = "***"
        query.append((key, value))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), ""))


def request_json(url, *, method="GET", headers=None, payload=None, form=None, timeout=30):
    body = None
    request_headers = {"Accept": "application/json", "User-Agent": "TrendWatcher/0.1 (student project)", **(headers or {})}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    elif form is not None:
        body = urllib.parse.urlencode(form).encode("utf-8")
        request_headers["Content-Type"] = "application/x-www-form-urlencoded"

    request = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode("utf-8")
            return json.loads(text) if text else {}
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"HTTP {error.code} from {redact_url(url)}: {detail}") from error


def fetch_anilist(product):
    if not product.get("anilist_id") and not product.get("anilist_search"):
        return None

    if product.get("anilist_id"):
        query = """
        query ($id: Int) {
          Media(id: $id, type: ANIME) {
            id title { romaji native english } popularity averageScore episodes status
            startDate { year month day }
            nextAiringEpisode { airingAt episode }
            coverImage { large }
          }
        }
        """
        variables = {"id": product["anilist_id"]}
    else:
        query = """
        query ($search: String) {
          Media(search: $search, type: ANIME) {
            id title { romaji native english } popularity averageScore episodes status
            startDate { year month day }
            nextAiringEpisode { airingAt episode }
            coverImage { large }
          }
        }
        """
        variables = {"search": product["anilist_search"]}

    result = request_json(
        "https://graphql.anilist.co",
        method="POST",
        payload={"query": query, "variables": variables},
    )
    media = (result.get("data") or {}).get("Media")
    if not media:
        return None
    return {
        "id": media.get("id"),
        "title": media.get("title"),
        "popularity": media.get("popularity"),
        "average_score": media.get("averageScore"),
        "episodes": media.get("episodes"),
        "status": media.get("status"),
        "start_date": media.get("startDate"),
        "next_airing_episode": media.get("nextAiringEpisode"),
        "cover_image": (media.get("coverImage") or {}).get("large"),
    }


def fetch_anilist_trending(limit=20):
    query = """
    query ($page: Int, $perPage: Int) {
      Page(page: $page, perPage: $perPage) {
        media(type: ANIME, sort: TRENDING_DESC) {
          id title { romaji native english } popularity averageScore trending
          coverImage { large }
        }
      }
    }
    """
    result = request_json(
        "https://graphql.anilist.co",
        method="POST",
        payload={"query": query, "variables": {"page": 1, "perPage": limit}},
    )
    media_list = (((result.get("data") or {}).get("Page") or {}).get("media") or [])
    candidates = []
    for media in media_list:
        title = media.get("title") or {}
        name_en = title.get("english") or title.get("romaji") or ""
        candidates.append(
            {
                "product_id": None,
                "name_ja": title.get("native") or name_en,
                "name_en": name_en,
                "country": None,
                "source": "AniList Trending",
                "signal": f"trending {media.get('trending')} / popularity {media.get('popularity')}",
                "status": "candidate",
                "anilist_id": media.get("id"),
                "aliases": [title.get("romaji"), title.get("native"), title.get("english")],
            }
        )
    return candidates


def fetch_google_trends_candidates(countries, limit=20):
    try:
        from trendspyg import download_google_trends_rss
    except ImportError as error:
        raise RuntimeError("trendspyg is not installed. Run: pip install -r backend/requirements.txt") from error

    def _rss_one(country):
        try:
            return country, download_google_trends_rss(geo=country["code"], normalize=True)
        except Exception:
            return country, {}

    candidates = []
    with ThreadPoolExecutor(max_workers=10) as pool:
        rss_results = list(pool.map(_rss_one, countries))
    for country, result in rss_results:
        for trend in (result.get("trends") or [])[:limit]:
            keyword = trend.get("keyword") or ""
            if not keyword:
                continue
            candidates.append(
                {
                    "product_id": None,
                    "name_ja": keyword,
                    "name_en": keyword,
                    "country": country["code"],
                    "source": "Google Trends RSS",
                    "signal": f"rank {trend.get('rank')} / volume {trend.get('volume_text') or trend.get('volume_min')}",
                    "status": "candidate",
                }
            )
    return candidates


def load_approved_candidates():
    if not CANDIDATES_PATH.exists():
        return []
    data = json.loads(CANDIDATES_PATH.read_text(encoding="utf-8"))
    return [item for item in data.get("candidates", []) if item.get("status") == "approved"]


def ebay_token():
    client_id = os.getenv("EBAY_CLIENT_ID")
    client_secret = os.getenv("EBAY_CLIENT_SECRET")
    if not client_id or not client_secret:
        return None

    environment = os.getenv("EBAY_ENV", "production").lower()
    host = "api.sandbox.ebay.com" if environment == "sandbox" else "api.ebay.com"
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    result = request_json(
        f"https://{host}/identity/v1/oauth2/token",
        method="POST",
        headers={"Authorization": f"Basic {credentials}"},
        form={
            "grant_type": "client_credentials",
            "scope": "https://api.ebay.com/oauth/api_scope",
        },
    )
    return result.get("access_token")


def fetch_ebay(token, product, country_code):
    if not token or country_code not in EBAY_MARKETPLACES:
        return {"ebay_count": None, "ebay_median_price": None}

    environment = os.getenv("EBAY_ENV", "production").lower()
    host = "api.sandbox.ebay.com" if environment == "sandbox" else "api.ebay.com"
    keyword = product.get("ebay_keyword") or product.get("name_en") or product["id"]
    if "japan" not in keyword.lower() and len(keyword.split()) <= 3:
        keyword = f'"{keyword}" japan'
    query = urllib.parse.urlencode({"q": keyword, "limit": "50"})
    result = request_json(
        f"https://{host}/buy/browse/v1/item_summary/search?{query}",
        headers={
            "Authorization": f"Bearer {token}",
            "X-EBAY-C-MARKETPLACE-ID": EBAY_MARKETPLACES[country_code],
        },
    )
    prices = []
    for item in result.get("itemSummaries") or []:
        value = (item.get("price") or {}).get("value")
        try:
            prices.append(float(value))
        except (TypeError, ValueError):
            pass
    return {
        "ebay_count": result.get("total"),
        "ebay_median_price": round(statistics.median(prices), 2) if prices else None,
    }


def fetch_trends(products, countries, delay_seconds):
    """Return {(product_id, country): score} using shared-scale comparisons.

    Products are compared in groups of five. The first product is included in
    every group as an anchor so later groups can be rescaled to the first one.
    """
    try:
        from trendspyg import download_google_trends_comparison
    except ImportError as error:
        raise RuntimeError("trendspyg is not installed. Run: pip install -r backend/requirements.txt") from error

    scores = {}
    anchor = products[0]
    groups = [products[:5]]
    rest = products[5:]
    while rest:
        groups.append([anchor, *rest[:4]])
        rest = rest[4:]

    first_call = True
    for country in countries:
        anchor_average = None
        for group in groups:
            if not first_call and delay_seconds > 0:
                print(f"Waiting {delay_seconds}s before the next Trends call...")
                time.sleep(delay_seconds)
            first_call = False

            keywords = [product["trends_keyword"] for product in group]
            print(f"Trends {country['code']}: {', '.join(keywords)}")
            try:
                result = download_google_trends_comparison(
                    keywords,
                    geo=country["code"],
                    timeframe="today 3-m",
                    cache="disk",
                    cookies="disk",
                )
            except Exception as error:
                print(f"Trends skipped for {country['code']}: {error}", file=sys.stderr)
                if "429" in str(error):
                    print("Google Trends rate limit reached; stopping Trends collection.", file=sys.stderr)
                    return scores
                continue
            averages = result.get("averages") or {}
            if anchor_average is None:
                anchor_average = max(float(averages.get(anchor["trends_keyword"]) or 0), 1.0)
                scale = 1.0
            else:
                group_anchor = max(float(averages.get(anchor["trends_keyword"]) or 0), 1.0)
                scale = anchor_average / group_anchor

            for product in group:
                value = averages.get(product["trends_keyword"])
                if value is not None:
                    scores[(product["id"], country["code"])] = round(min(100.0, float(value) * scale), 1)
    return scores


def fetch_factor_candidates(products, limit):
    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")
    if not api_key or not model:
        return []

    factors = []
    for product in products[:limit]:
        prompt = (
            f"{product['name_en']} が海外で話題になっている要因候補を1つだけ、"
            "日本語で簡潔に答えてください。断定せず、確認すべき出典の種類も含めてください。"
        )
        result = request_json(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            method="POST",
            headers={"x-goog-api-key": api_key},
            payload={"contents": [{"parts": [{"text": prompt}]}]},
        )
        try:
            text = result["candidates"][0]["content"]["parts"][0]["text"].strip()
        except (KeyError, IndexError, TypeError):
            continue
        factors.append(
            {
                "product_id": product["id"],
                "country": None,
                "event_date": date.today().isoformat(),
                "title": f"{product['name_ja']}の要因候補",
                "description": text,
                "source_url": "",
                "status": "candidate",
            }
        )
    return factors


def calculate_score(trends_score, market_count, country_boost=0):
    search_part = (trends_score or 0) * 0.58
    market_score = min(100.0, math.log10((market_count or 0) + 1) * 28)
    market_part = market_score * 0.24
    return round(min(100.0, search_part + market_part + country_boost), 1)


def upsert_supabase(rows):
    base_url = os.getenv("SUPABASE_URL", "").rstrip("/")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    table = os.getenv("SUPABASE_SNAPSHOT_TABLE", "daily_snapshots")
    if not base_url or not service_key:
        return False

    payload = [
        {
            "snapshot_date": row["date"],
            "product_id": row["product_id"],
            "country_code": row["country"],
            "trends_score": row["trends_score"],
            "ebay_listing_count": row["ebay_count"],
            "ebay_median_price": row["ebay_median_price"],
            "score": row["score"],
            "factor_text": row["factor_text"],
        }
        for row in rows
    ]
    request_json(
        f"{base_url}/rest/v1/{table}?on_conflict=snapshot_date,product_id,country_code",
        method="POST",
        headers={
            "apikey": service_key,
            "Authorization": f"Bearer {service_key}",
            "Prefer": "resolution=merge-duplicates,return=minimal",
        },
        payload=payload,
    )
    return True


def main():
    parser = argparse.ArgumentParser(description="Collect TrendScope data")
    parser.add_argument("--countries", default="US,GB,DE,FR,IT,ES,CA,AU,NL,PL,SG,HK,KR,TW,TH,ID,PH,BR,MX,JP", help="Comma-separated country codes")
    parser.add_argument("--limit", type=int, default=10, help="Maximum products to collect")
    parser.add_argument("--discover", action="store_true", help="Discover current trend candidates first")
    parser.add_argument("--trends", action="store_true", help="Enable Google Trends via trendspyg")
    parser.add_argument("--wiki", action="store_true", help="Enable Wikipedia pageviews as the daily search-interest proxy")
    parser.add_argument("--trends-delay", type=int, default=65, help="Seconds between Trends calls")
    parser.add_argument("--factors", action="store_true", help="Enable Gemini factor candidates")
    parser.add_argument("--supabase", action="store_true", help="Upsert rows to Supabase")
    parser.add_argument("--postgres", action="store_true", help="Save rows to the home PostgreSQL database")
    parser.add_argument("--output", default=str(OUTPUT_PATH), help="Output JSON path")
    args = parser.parse_args()

    load_env()
    master = json.loads(PRODUCTS_PATH.read_text(encoding="utf-8"))
    selected_codes = [code.strip().upper() for code in args.countries.split(",") if code.strip()]
    countries = [country for country in master["countries"] if country["code"] in selected_codes]
    approved_candidates = load_approved_candidates()
    known_ids = {product["id"] for product in master["products"]}
    products = master["products"] + [
        candidate for candidate in approved_candidates if candidate.get("id") not in known_ids
    ]
    if args.postgres:
        try:
            from db import load_products

            known_ids = {product["id"] for product in products}
            products.extend(
                product for product in load_products() if product["id"] not in known_ids
            )
            print(f"PostgreSQL products: {len(products)} tracked")
        except Exception as error:
            print(f"PostgreSQL products skipped: {error}", file=sys.stderr)
    products = products[: args.limit]
    today = date.today().isoformat()

    discovered_candidates = []
    if args.discover:
        print("Discovering current trend candidates...")
        try:
            discovered_candidates.extend(fetch_anilist_trending())
            print("  AniList Trending: done")
        except Exception as error:
            print(f"  AniList Trending skipped: {error}", file=sys.stderr)
        try:
            discovered_candidates.extend(fetch_google_trends_candidates(countries))
            print("  Google Trends RSS: done")
        except Exception as error:
            print(f"  Google Trends RSS skipped: {error}", file=sys.stderr)

        try:
            from sources import (
                fetch_jikan_top,
                fetch_kitsu_trending,
                fetch_mangadex_popular,
                fetch_rawg_popular,
                fetch_tmdb_trending,
                fetch_wikipedia_top,
            )

            extra_sources = [
                ("Jikan / MyAnimeList", fetch_jikan_top),
                ("Kitsu", fetch_kitsu_trending),
                ("MangaDex", fetch_mangadex_popular),
                ("TMDB", fetch_tmdb_trending),
                ("RAWG", fetch_rawg_popular),
            ]
            def _extra_one(item):
                name, fetcher = item
                try:
                    values = fetcher()
                    print(f"  {name}: {len(values)} candidates")
                    return values
                except Exception as error:
                    print(f"  {name} skipped: {error}", file=sys.stderr)
                    return []

            with ThreadPoolExecutor(max_workers=5) as pool:
                for values in pool.map(_extra_one, extra_sources):
                    discovered_candidates.extend(values)

            def _wiki_top_one(country):
                try:
                    return fetch_wikipedia_top(country["code"])
                except Exception as error:
                    print(f"  Wikipedia Pageviews {country['code']} skipped: {error}", file=sys.stderr)
                    return []

            with ThreadPoolExecutor(max_workers=10) as pool:
                for values in pool.map(_wiki_top_one, countries):
                    discovered_candidates.extend(values)
            print("  Wikipedia Pageviews: done")
        except Exception as error:
            print(f"  Extra sources skipped: {error}", file=sys.stderr)

    if discovered_candidates:
        from candidates import process_candidates

        discovered_candidates, accepted_products = process_candidates(discovered_candidates, products)
        known_product_ids = {product["id"] for product in products}
        products = (products + [p for p in accepted_products if p["id"] not in known_product_ids])[: args.limit]
        accepted_count = sum(1 for c in discovered_candidates if c["status"] == "accepted")
        print(f"Candidates: {len(discovered_candidates)} merged, {accepted_count} accepted")

    country_boosts = {}
    for candidate in discovered_candidates:
        product_id = candidate.get("product_id")
        country_code = candidate.get("country")
        if not product_id or not country_code:
            continue
        boost = 0
        signal = candidate.get("signal") or ""
        rank_match = __import__("re").search(r"rank\s+(\d+)", signal)
        rank = int(rank_match.group(1)) if rank_match else 20
        if "Google Trends RSS" in (candidate.get("sources") or []):
            boost = max(boost, max(4, 19 - rank))
        if "Wikipedia Pageviews" in (candidate.get("sources") or []):
            boost = max(boost, max(2, 13 - rank // 2))
        key = (product_id, country_code)
        country_boosts[key] = max(country_boosts.get(key, 0), boost)

    print("Fetching AniList...")
    anilist = {}

    def _anilist_one(product):
        try:
            return product["id"], fetch_anilist(product)
        except Exception as error:
            print(f"  AniList skipped for {product['id']}: {error}", file=sys.stderr)
            return product["id"], None

    with ThreadPoolExecutor(max_workers=8) as pool:
        for product_id, value in pool.map(_anilist_one, products):
            if value:
                anilist[product_id] = value
    print(f"  AniList OK: {len(anilist)} products")

    token = None
    try:
        token = ebay_token()
        print("eBay: enabled" if token else "eBay: skipped (EBAY_CLIENT_ID / EBAY_CLIENT_SECRET not set)")
    except Exception as error:
        print(f"eBay token failed: {error}", file=sys.stderr)

    trends_scores = {}
    if args.trends:
        trends_scores = fetch_trends(products, countries, args.trends_delay)
    else:
        print("Google Trends: skipped (add --trends to enable)")

    wiki_views = {}
    wiki_scores = {}
    if args.wiki:
        from sources import fetch_wikipedia_views

        print("Fetching Wikipedia pageviews...")
        wiki_views, wiki_fallback_keys = fetch_wikipedia_views(products, countries)
        for country in countries:
            # Absolute log scale (5,000 daily views = 100) instead of
            # normalizing by each country's maximum: max-normalization
            # made the single resolved local article jump to 100 while
            # everything else sat at fallback level, and including English
            # fallback views in the maximum copied the English ranking
            # into non-English countries. Fallback views are discounted
            # to 10% because they measure English-language interest, not
            # this country's.
            for product in products:
                views = wiki_views.get((product["id"], country["code"]))
                if views is None:
                    continue
                is_fallback = (product["id"], country["code"]) in wiki_fallback_keys
                effective = views * 0.1 if is_fallback else views
                score = 100 * math.log10(effective + 1) / math.log10(5000)
                if is_fallback and score > 30.0:
                    # No local article at all: compress above 30 so
                    # English-language buzz cannot top a country's ranking
                    # over products with real local attention (even a
                    # small local article, ~30 views, scores ~41), while
                    # still preserving order among fallback products (a
                    # hard cap made whole countries tie at one score).
                    score = 30.0 + (score - 30.0) * 0.1
                wiki_scores[(product["id"], country["code"])] = round(min(100.0, score), 1)
        print(f"Wikipedia pageviews: {len(wiki_views)} rows")

    market_counts = {}
    try:
        from sources import fetch_etsy_count, fetch_rakuten_count, fetch_yahoo_shopping_count

        for product in products:
            keyword = product.get("ebay_keyword") or product.get("name_en") or product["id"]
            jp_keyword = product.get("name_ja") or keyword
            counts = {}
            for name, fetcher, query in [
                ("etsy_count", fetch_etsy_count, keyword),
                ("rakuten_count", fetch_rakuten_count, jp_keyword),
                ("yahoo_count", fetch_yahoo_shopping_count, jp_keyword),
            ]:
                try:
                    result = fetcher(query)
                    counts[name] = result.get("count") if result else None
                except Exception as error:
                    print(f"{name} skipped for {product['id']}: {error}", file=sys.stderr)
                    counts[name] = None
            market_counts[product["id"]] = counts
    except Exception as error:
        print(f"Market sources skipped: {error}", file=sys.stderr)

    ebay_results = {}
    if token:
        def _ebay_one(pair):
            product, country = pair
            try:
                return (product["id"], country["code"]), fetch_ebay(token, product, country["code"])
            except Exception as error:
                print(f"eBay skipped for {product['id']} {country['code']}: {error}", file=sys.stderr)
                return (product["id"], country["code"]), {"ebay_count": None, "ebay_median_price": None}

        pairs = [(product, country) for country in countries for product in products]
        with ThreadPoolExecutor(max_workers=6) as pool:
            ebay_results = dict(pool.map(_ebay_one, pairs))
        print(f"eBay: {len(ebay_results)} country-product pairs")

    rows = []
    for country in countries:
        for product in products:
            ebay = ebay_results.get(
                (product["id"], country["code"]),
                {"ebay_count": None, "ebay_median_price": None},
            )

            trends_score = trends_scores.get((product["id"], country["code"]))
            if trends_score is None:
                trends_score = wiki_scores.get((product["id"], country["code"]))
            rows.append(
                {
                    "product_id": product["id"],
                    "country": country["code"],
                    "date": today,
                    "trends_score": trends_score,
                    "ebay_count": ebay["ebay_count"],
                    "ebay_median_price": ebay["ebay_median_price"],
                    "etsy_count": market_counts.get(product["id"], {}).get("etsy_count"),
                    "rakuten_count": market_counts.get(product["id"], {}).get("rakuten_count") if country["code"] == "JP" else None,
                    "yahoo_count": market_counts.get(product["id"], {}).get("yahoo_count") if country["code"] == "JP" else None,
                    "review_growth": None,
                    "favorite_count": None,
                    "wiki_views": wiki_views.get((product["id"], country["code"])),
                    "history": [],
                    "country_boost": country_boosts.get((product["id"], country["code"]), 0),
                    "score": calculate_score(
                        trends_score,
                        max(
                            [
                                value
                                for value in [
                                    ebay["ebay_count"],
                                    market_counts.get(product["id"], {}).get("etsy_count"),
                                    market_counts.get(product["id"], {}).get("rakuten_count") if country["code"] == "JP" else None,
                                    market_counts.get(product["id"], {}).get("yahoo_count") if country["code"] == "JP" else None,
                                ]
                                if value is not None
                            ],
                            default=None,
                        ),
                        country_boosts.get((product["id"], country["code"]), 0),
                    ),
                    "factor_text": "",
                }
            )

    factors = fetch_factor_candidates(products, args.limit) if args.factors else []
    output = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "date": today,
        "mode": "api",
        "countries": countries,
        "products": products,
        "rows": rows,
        "candidates": discovered_candidates,
        "factors": factors,
        "anilist": anilist,
    }

    # Market counts saturate on an absolute log scale (ONE PIECE has millions
    # of listings), so rescore market strength relative to each country.
    market_max_by_country = {}
    for row in rows:
        counts = [
            value
            for value in [row.get("ebay_count"), row.get("etsy_count"), row.get("rakuten_count"), row.get("yahoo_count")]
            if value is not None
        ]
        row["market_count"] = max(counts) if counts else None
        if row["market_count"] is not None:
            code = row["country"]
            market_max_by_country[code] = max(market_max_by_country.get(code, 0), row["market_count"])
    for row in rows:
        max_count = market_max_by_country.get(row["country"], 0)
        if row.get("market_count") is not None and max_count > 0:
            market_score = 100 * math.log10(row["market_count"] + 1) / math.log10(max_count + 1)
        else:
            market_score = 0
        row["market_score"] = round(market_score, 1)
        raw_score = (row.get("trends_score") or 0) * 0.58 + market_score * 0.24 + row.get("country_boost", 0)
        if max_count == 0:
            # No market data for this country (e.g. no eBay/Yahoo coverage):
            # rescale the remaining components to a 100-point scale so the
            # decision thresholds stay reachable and comparable.
            raw_score = raw_score / 0.76
        row["score"] = round(min(100.0, raw_score), 1)

    usable_rows = [
        row for row in rows
        if row["trends_score"] is not None or row["ebay_count"] is not None or row.get("wiki_views") is not None
    ]
    if not usable_rows:
        print("No usable metrics collected; keeping the previous snapshot.", file=sys.stderr)
        if args.postgres:
            from db import save_collection

            result = save_collection(
                products,
                [],
                discovered_candidates,
                factors,
                today,
                error_summary="No usable metrics collected",
            )
            print(f"PostgreSQL run recorded: {result}")
        return

    if args.postgres:
        from db import save_collection

        result = save_collection(products, usable_rows, discovered_candidates, factors, today)
        print(f"PostgreSQL save: {result}")

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = output_path.with_suffix(output_path.suffix + ".tmp")
    tmp_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(output_path)
    print(f"Wrote {len(rows)} rows to {output_path}")

    if args.supabase:
        if upsert_supabase(rows):
            print("Supabase upsert: done")
        else:
            print("Supabase upsert: skipped (SUPABASE_URL / SUPABASE_SERVICE_ROLE_KEY not set)")


if __name__ == "__main__":
    main()
