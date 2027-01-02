"""Candidate normalization and automatic quality gate."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import defaultdict

from db import normalize_name

SOURCE_IP_SCORES = {
    "AniList Trending": 0.85,
    "Jikan / MyAnimeList": 0.85,
    "Kitsu": 0.82,
    "MangaDex": 0.82,
    "TMDB": 0.75,
    "RAWG": 0.70,
    "Wikipedia Pageviews": 0.45,
    "Google Trends RSS": 0.35,
}


def slugify(name_en, name_ja, sources):
    text = unicodedata.normalize("NFKD", name_en or "")
    text = text.encode("ascii", "ignore").decode("ascii").casefold()
    slug = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if slug:
        return slug[:80].strip("-")
    digest = hashlib.sha1(f"{name_ja}|{','.join(sources)}".encode("utf-8")).hexdigest()[:10]
    return f"candidate-{digest}"


def _seed_index(products):
    index = {}
    for product in products:
        for key in ("name_ja", "name_en", "trends_keyword"):
            normalized = normalize_name(product.get(key))
            if normalized:
                index[normalized] = product
    return index


def process_candidates(candidates, seed_products):
    """Merge duplicates, score IP likelihood, and apply the quality gate.

    Returns (processed_candidates, accepted_products). A candidate is accepted
    when it matches a seed product, or when at least two sources corroborate
    it and the IP score is at least 0.72.
    """
    seed_by_name = _seed_index(seed_products)
    merged = {}
    alias_index = {}

    for candidate in candidates:
        aliases = [
            normalize_name(value)
            for value in [candidate.get("name_en"), candidate.get("name_ja"), *(candidate.get("aliases") or [])]
        ]
        aliases = [alias for alias in dict.fromkeys(aliases) if alias]
        if not aliases:
            continue
        normalized = aliases[0]
        country = candidate.get("country") or "GLOBAL"
        key = next(
            (alias_index[(alias, country)] for alias in aliases if (alias, country) in alias_index),
            (normalized, country),
        )
        normalized = key[0]
        for alias in aliases:
            alias_index[(alias, country)] = key
        source = candidate.get("source")
        if key not in merged:
            merged[key] = {
                **candidate,
                "country": None if country == "GLOBAL" else country,
                "sources": [],
                "signals": [],
                "aliases": aliases,
            }
        else:
            merged[key]["aliases"] = list(dict.fromkeys([*merged[key].get("aliases", []), *aliases]))
        if source and source not in merged[key]["sources"]:
            merged[key]["sources"].append(source)
        if candidate.get("signal"):
            merged[key]["signals"].append(candidate["signal"])
        for field in ("anilist_id", "mal_id", "kitsu_id", "mangadex_id", "tmdb_id", "rawg_id"):
            if candidate.get(field) and not merged[key].get(field):
                merged[key][field] = candidate[field]

    processed = []
    accepted_products = []
    accepted_ids = {product["id"] for product in seed_products}
    source_count_by_name = defaultdict(set)
    for (normalized, _country), candidate in merged.items():
        source_count_by_name[normalized].update(candidate["sources"])

    for (normalized, _country), candidate in merged.items():
        sources = candidate["sources"]
        seed = next(
            (seed_by_name[alias] for alias in candidate.get("aliases", []) if alias in seed_by_name),
            seed_by_name.get(normalized),
        )
        base_score = max((SOURCE_IP_SCORES.get(source, 0.4) for source in sources), default=0.4)
        corroborating_sources = source_count_by_name[normalized]
        ip_score = min(0.98, base_score + 0.05 * max(0, len(corroborating_sources) - 1))
        if seed:
            ip_score = 1.0

        # Season variants and very long light-novel titles make poor
        # character-IP entries; keep the base work only.
        title_text = candidate.get("name_en") or ""
        is_season_variant = bool(re.search(r"\bseason\s*\d+\b", title_text, re.IGNORECASE))
        accepted = (
            bool(seed)
            or (
                not is_season_variant
                and len(title_text) <= 60
                and (
                    (ip_score >= 0.72 and len(corroborating_sources) >= 2)
                    or "AniList Trending" in sources
                )
            )
        )
        product_id = seed["id"] if seed else None
        if accepted and not product_id:
            product_id = slugify(candidate.get("name_en"), candidate.get("name_ja"), sources)
            if product_id not in accepted_ids:
                accepted_products.append(
                    {
                        "id": product_id,
                        "name_ja": candidate.get("name_ja") or candidate.get("name_en") or product_id,
                        "name_en": candidate.get("name_en") or candidate.get("name_ja") or product_id,
                        "trends_keyword": candidate.get("name_en") or candidate.get("name_ja") or product_id,
                        "ebay_keyword": candidate.get("name_en") or candidate.get("name_ja") or product_id,
                        "anilist_search": candidate.get("name_en"),
                        "anilist_id": candidate.get("anilist_id"),
                        "tags": [],
                        "_ip_score": ip_score,
                        "_source_count": len(corroborating_sources),
                    }
                )
                accepted_ids.add(product_id)

        signals = candidate.pop("signals")
        processed.append(
            {
                **candidate,
                "product_id": product_id,
                "source": ", ".join(sources),
                "signal": " / ".join(signals),
                "ip_score": round(ip_score, 2),
                "status": "accepted" if accepted else "rejected",
            }
        )

    # Best-corroborated candidates first, so the product limit keeps the
    # strongest discoveries instead of whichever source listed first.
    accepted_products.sort(
        key=lambda p: (p.get("_source_count", 0), p.get("_ip_score", 0)), reverse=True
    )
    for product in accepted_products:
        product.pop("_ip_score", None)
        product.pop("_source_count", None)
    return processed, accepted_products
