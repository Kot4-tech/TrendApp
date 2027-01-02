"""Additional trend-source adapters.

These functions are intentionally small and return candidate dictionaries in
the same shape as collect.py. Key-required sources return an empty list when
their environment variables are not configured.
"""

from __future__ import annotations

import os
import time
import urllib.parse
from datetime import date, timedelta

from collect import request_json


def candidate(name_ja, name_en, source, signal, country=None, **extra):
    return {
        "product_id": None,
        "name_ja": name_ja or name_en,
        "name_en": name_en or name_ja,
        "country": country,
        "source": source,
        "signal": signal,
        "status": "candidate",
        **extra,
    }


def fetch_jikan_top(limit=20):
    # Jikan often times out; one short attempt so discovery is not blocked
    # for two minutes waiting on a dead source.
    result = request_json(f"https://api.jikan.moe/v4/top/anime?limit={limit}&sfw=true&filter=airing", timeout=15)
    rows = []
    for item in result.get("data") or []:
        rows.append(candidate(
            item.get("title_japanese"),
            item.get("title_english") or item.get("title"),
            "Jikan / MyAnimeList",
            f"rank {item.get('rank')} / score {item.get('score')} / members {item.get('members')}",
            mal_id=item.get("mal_id"),
            aliases=[item.get("title"), item.get("title_english"), item.get("title_japanese")],
        ))
    return rows


def fetch_kitsu_trending(limit=20):
    query = urllib.parse.urlencode({"limit": limit})
    result = request_json(
        f"https://kitsu.app/api/edge/trending/anime?{query}",
        headers={"Accept": "application/vnd.api+json"},
    )
    rows = []
    for item in result.get("data") or []:
        attrs = item.get("attributes") or {}
        titles = attrs.get("titles") or {}
        rows.append(candidate(
            titles.get("ja_jp"),
            titles.get("en") or attrs.get("canonicalTitle"),
            "Kitsu",
            f"userCount {attrs.get('userCount')} / rating {attrs.get('averageRating')}",
            kitsu_id=item.get("id"),
            aliases=[titles.get("en"), titles.get("en_jp"), titles.get("ja_jp"), attrs.get("canonicalTitle")],
        ))
    return rows


def fetch_mangadex_popular(limit=20):
    query = urllib.parse.urlencode({
        "limit": limit,
        "order[followedCount]": "desc",
        "includes[]": "cover_art",
    })
    result = request_json(f"https://api.mangadex.org/manga?{query}")
    rows = []
    for item in result.get("data") or []:
        attrs = item.get("attributes") or {}
        title = attrs.get("title") or {}
        aliases = list(title.values())
        for alt in attrs.get("altTitles") or []:
            aliases.extend(alt.values())
        rows.append(candidate(
            title.get("ja"),
            title.get("en") or next(iter(title.values()), ""),
            "MangaDex",
            "followedCount順の人気マンガ候補",
            mangadex_id=item.get("id"),
            aliases=aliases,
        ))
    return rows


def fetch_wikipedia_top(country_code="US", limit=20):
    # Wikimedia top pageviews are per project, not per country. Use language
    # projects as a practical proxy and keep the requested country in the row.
    projects = {
        "US": "en.wikipedia", "GB": "en.wikipedia", "DE": "de.wikipedia",
        "FR": "fr.wikipedia", "IT": "it.wikipedia", "ES": "es.wikipedia",
        "CA": "en.wikipedia", "AU": "en.wikipedia", "NL": "nl.wikipedia",
        "PL": "pl.wikipedia", "SG": "en.wikipedia", "HK": "zh.wikipedia",
        "KR": "ko.wikipedia", "TW": "zh.wikipedia", "TH": "th.wikipedia",
        "ID": "id.wikipedia", "PH": "en.wikipedia", "BR": "pt.wikipedia",
        "MX": "es.wikipedia", "JP": "ja.wikipedia",
    }
    project = projects.get(country_code, "en.wikipedia")
    target = date.today() - timedelta(days=2)
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/top/"
        f"{project}/all-access/{target:%Y/%m/%d}"
    )
    result = request_json(url, headers={"User-Agent": "TrendScope/0.1 (student project)"})
    articles = (((result.get("items") or [{}])[0]).get("articles") or [])[:limit]
    return [
        candidate(
            article.get("article", "").replace("_", " "),
            article.get("article", "").replace("_", " "),
            "Wikipedia Pageviews",
            f"views {article.get('views')} / rank {article.get('rank')}",
            country=country_code,
        )
        for article in articles
    ]


def fetch_bluesky_search(keyword, limit=25):
    query = urllib.parse.urlencode({"q": keyword, "limit": limit})
    result = request_json(f"https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts?{query}")
    posts = result.get("posts") or []
    return {
        "source": "Bluesky",
        "keyword": keyword,
        "post_count_sample": len(posts),
        "like_count_sample": sum((post.get("likeCount") or 0) for post in posts),
    }


def fetch_youtube_search(keyword, country_code="US", limit=10):
    api_key = os.getenv("YOUTUBE_API_KEY")
    if not api_key:
        return None
    query = urllib.parse.urlencode({
        "part": "snippet",
        "type": "video",
        "q": keyword,
        "regionCode": country_code,
        "maxResults": limit,
        "order": "viewCount",
        "key": api_key,
    })
    result = request_json(f"https://www.googleapis.com/youtube/v3/search?{query}")
    return {
        "source": "YouTube Data API",
        "keyword": keyword,
        "country": country_code,
        "video_count_sample": len(result.get("items") or []),
    }


def fetch_tmdb_trending(limit=20):
    api_key = os.getenv("TMDB_API_KEY")
    if not api_key:
        return []
    query = urllib.parse.urlencode({"api_key": api_key, "language": "ja-JP"})
    result = request_json(f"https://api.themoviedb.org/3/trending/all/day?{query}")
    rows = []
    for item in (result.get("results") or [])[:limit]:
        name = item.get("title") or item.get("name") or ""
        rows.append(candidate(
            name,
            item.get("original_title") or item.get("original_name") or name,
            "TMDB",
            f"popularity {item.get('popularity')} / media {item.get('media_type')}",
            tmdb_id=item.get("id"),
        ))
    return rows


def fetch_rawg_popular(limit=20):
    api_key = os.getenv("RAWG_API_KEY")
    if not api_key:
        return []
    query = urllib.parse.urlencode({"key": api_key, "page_size": limit, "ordering": "-added"})
    result = request_json(f"https://api.rawg.io/api/games?{query}")
    return [
        candidate(
            item.get("name"),
            item.get("name"),
            "RAWG",
            f"added {item.get('added')} / rating {item.get('rating')}",
            rawg_id=item.get("id"),
        )
        for item in result.get("results") or []
    ]


def fetch_etsy_count(keyword, limit=25):
    api_key = os.getenv("ETSY_API_KEY")
    if not api_key:
        return None
    query = urllib.parse.urlencode({"keywords": keyword, "limit": limit})
    result = request_json(
        f"https://openapi.etsy.com/v3/application/listings/active?{query}",
        headers={"x-api-key": api_key},
    )
    return {"source": "Etsy API", "keyword": keyword, "count": result.get("count")}


def fetch_rakuten_count(keyword):
    app_id = os.getenv("RAKUTEN_APPLICATION_ID")
    access_key = os.getenv("RAKUTEN_ACCESS_KEY")
    if not app_id or not access_key:
        return None
    query = urllib.parse.urlencode({
        "applicationId": app_id,
        "accessKey": access_key,
        "keyword": keyword,
        "hits": 1,
        "format": "json",
    })
    time.sleep(1.1)  # 楽天ウェブサービスは約1リクエスト/秒まで
    result = request_json(f"https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20260701?{query}")
    return {"source": "楽天市場API", "keyword": keyword, "count": result.get("count")}


def quality_gate(candidate_row, *, ip_score, source_count, has_market_signal, has_search_signal):
    """Return True when a candidate may enter the automatic ranking.

    The gate is deliberately strict because the design goal is no daily
    human intervention. Weak candidates stay in the candidate pool.
    """
    if ip_score < 0.72:
        return False
    if source_count < 2:
        return False
    if not (has_market_signal or has_search_signal):
        return False
    if candidate_row.get("status") == "rejected":
        return False
    return True


def fetch_yahoo_shopping_count(keyword):
    app_id = os.getenv("YAHOO_SHOPPING_CLIENT_ID")
    if not app_id:
        return None
    query = urllib.parse.urlencode({
        "appid": app_id,
        "query": keyword,
        "results": 1,
    })
    time.sleep(1.1)  # Yahoo!商品検索APIは1クエリ/秒まで
    result = request_json(f"https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch?{query}")
    return {"source": "Yahoo!ショッピング", "keyword": keyword, "count": result.get("totalResultsAvailable")}


WIKIPEDIA_PROJECTS = {
    "US": "en.wikipedia", "GB": "en.wikipedia", "DE": "de.wikipedia",
    "FR": "fr.wikipedia", "IT": "it.wikipedia", "ES": "es.wikipedia",
    "CA": "en.wikipedia", "AU": "en.wikipedia", "NL": "nl.wikipedia",
    "PL": "pl.wikipedia", "SG": "en.wikipedia", "HK": "zh.wikipedia",
    "KR": "ko.wikipedia", "TW": "zh.wikipedia", "TH": "th.wikipedia",
    "ID": "id.wikipedia", "PH": "en.wikipedia", "BR": "pt.wikipedia",
    "MX": "es.wikipedia", "JP": "ja.wikipedia",
}



def _wikipedia_views_for_title(project, title, target):
    article = urllib.parse.quote(title.replace(" ", "_"), safe="")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"{project}/all-access/all-agents/{article}/daily/{target:%Y%m%d}/{target:%Y%m%d}"
    )
    # Retry once: under parallel load Wikimedia intermittently drops
    # requests, and a dropped local fetch silently becomes English
    # fallback, which distorts non-English rankings.
    import time as _time

    for attempt in range(2):
        try:
            result = request_json(url, headers={"User-Agent": "TrendWatcher/0.1 (student project)"}, timeout=20)
            break
        except Exception:
            if attempt == 1:
                return None
            _time.sleep(1.5)
    items = result.get("items") or []
    return int(items[0].get("views") or 0) if items else None


def _wikipedia_resolve_title(project, title):
    query = urllib.parse.urlencode({
        "action": "opensearch",
        "search": title,
        "limit": 1,
        "namespace": 0,
        "format": "json",
    })
    try:
        result = request_json(
            f"https://{project}.org/w/api.php?{query}",
            headers={"User-Agent": "TrendWatcher/0.1 (student project)"},
            timeout=20,
        )
    except Exception:
        return None
    if isinstance(result, list) and len(result) > 1 and result[1]:
        return result[1][0]
    return None


def fetch_wikipedia_views(products, countries):
    """Return {(product_id, country): views} from Wikimedia Pageviews.

    Wikipedia projects are language-based, so this is a country proxy rather
    than exact in-country traffic. It is stable and key-free, unlike Google
    Trends Explore. Missing local-language articles fall back to English
    Wikipedia so every country still gets a comparable signal.
    """
    target = date.today() - timedelta(days=2)
    views = {}
    fallback_keys = set()
    english_cache = {}
    # Persistent langlinks cache: titles rarely change, and repeated
    # langlinks calls get throttled, silently dropping local titles.
    import json as _json
    from pathlib import Path as _Path

    _cache_path = _Path(__file__).resolve().parents[1] / "data" / "langlinks-cache.json"
    try:
        langlinks_cache = _json.loads(_cache_path.read_text(encoding="utf-8"))
    except Exception:
        langlinks_cache = {}

    def local_title(product, project):
        """Exact local-language article title via English Wikipedia langlinks."""
        lang = project.split(".")[0]
        if lang in ("en", "ja"):
            return None
        english_title = (product.get("name_en") or "").strip()
        if not english_title:
            return None
        if english_title not in langlinks_cache:
            query = urllib.parse.urlencode({
                "action": "query",
                "prop": "langlinks",
                "titles": english_title,
                "lllimit": "max",
                "format": "json",
            })
            links = {}
            try:
                result = request_json(
                    f"https://en.wikipedia.org/w/api.php?{query}",
                    headers={"User-Agent": "TrendWatcher/0.1 (student project)"},
                    timeout=20,
                )
                pages = (result.get("query") or {}).get("pages") or {}
                for page in pages.values():
                    for link in page.get("langlinks") or []:
                        links[link.get("lang")] = link.get("*")
            except Exception:
                links = {}
            langlinks_cache[english_title] = links
        return langlinks_cache[english_title].get(lang)
    # Pre-warm shared caches sequentially, then fetch pageviews in
    # parallel: 40 products x 20 countries sequentially took minutes.
    for product in products:
        for project in set(WIKIPEDIA_PROJECTS.values()):
            local_title(product, project)
        english_title = (product.get("name_en") or "").strip()
        if english_title and english_title not in english_cache:
            english_value = _wikipedia_views_for_title("en.wikipedia", english_title, target)
            if english_value is None or english_value < 50:
                resolved = _wikipedia_resolve_title("en.wikipedia", english_title)
                if resolved and resolved != english_title:
                    resolved_value = _wikipedia_views_for_title("en.wikipedia", resolved, target)
                    if resolved_value is not None:
                        english_value = max(english_value or 0, resolved_value)
            english_cache[english_title] = english_value

    def fetch_one(pair):
        country, product = pair
        project = WIKIPEDIA_PROJECTS.get(country["code"], "en.wikipedia")
        title_overrides = {
            "pokemon-cards": {"JP": "ポケモンカードゲーム", "EN": "Pokémon Trading Card Game"},
            "one-piece": {"JP": "ONE PIECE", "EN": "One Piece"},
        }
        override = title_overrides.get(product["id"], {})
        title = override.get("JP" if country["code"] == "JP" else "EN") or (
            product.get("name_ja") if country["code"] == "JP" else product.get("name_en")
        )
        title = (title or product.get("name_en") or product.get("name_ja") or "").strip()
        if not title:
            return None
        exact_local = local_title(product, project)
        if exact_local:
            title = exact_local
        value = _wikipedia_views_for_title(project, title, target)
        if value is None or value < 50:
            resolved = _wikipedia_resolve_title(project, title)
            if resolved and resolved != title:
                resolved_value = _wikipedia_views_for_title(project, resolved, target)
                if resolved_value is not None:
                    value = max(value or 0, resolved_value)
        is_fallback = False
        if value is None and project != "en.wikipedia":
            english_title = (product.get("name_en") or title).strip()
            value = english_cache.get(english_title)
            is_fallback = value is not None
        if value is None:
            return None
        return (product["id"], country["code"]), value, is_fallback

    from concurrent.futures import ThreadPoolExecutor

    try:
        _cache_path.write_text(
            _json.dumps(langlinks_cache, ensure_ascii=False, indent=1), encoding="utf-8"
        )
    except Exception:
        pass

    pairs = [(country, product) for country in countries for product in products]
    with ThreadPoolExecutor(max_workers=10) as pool:
        for result in pool.map(fetch_one, pairs):
            if result:
                key, value, is_fallback = result
                views[key] = value
                if is_fallback:
                    fallback_keys.add(key)
    return views, fallback_keys
