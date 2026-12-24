-- TrendWatcher home PostgreSQL schema
-- Apply to the trendwatcher database. Safe to run more than once.

BEGIN;

CREATE TABLE IF NOT EXISTS products (
    id              text PRIMARY KEY,
    name_ja         text NOT NULL,
    name_en         text NOT NULL,
    trends_keyword  text,
    ebay_keyword    text,
    anilist_search  text,
    anilist_id      integer,
    tags            text[] NOT NULL DEFAULT '{}',
    is_active       boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT products_id_slug CHECK (id ~ '^[a-z0-9]+(-[a-z0-9]+)*$')
);

CREATE TABLE IF NOT EXISTS candidates (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    found_date       date NOT NULL,
    normalized_name  text NOT NULL,
    name_ja          text,
    name_en          text,
    product_id       text REFERENCES products(id) ON DELETE SET NULL,
    country_code     text NOT NULL DEFAULT 'GLOBAL',
    sources          text[] NOT NULL DEFAULT '{}',
    ip_score         numeric(4,3),
    status           text NOT NULL,
    reject_reason    text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT candidates_status CHECK (status IN ('accepted', 'rejected')),
    CONSTRAINT candidates_ip_score CHECK (ip_score IS NULL OR (ip_score >= 0 AND ip_score <= 1)),
    CONSTRAINT candidates_name_present CHECK (name_ja IS NOT NULL OR name_en IS NOT NULL),
    CONSTRAINT candidates_unique_daily UNIQUE (found_date, normalized_name, country_code)
);

CREATE TABLE IF NOT EXISTS daily_metrics (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    metric_date        date NOT NULL,
    product_id         text NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    country_code       text NOT NULL,
    trends_score       integer,
    ebay_count         integer,
    etsy_count         integer,
    rakuten_count      integer,
    yahoo_count        integer,
    ebay_median_price  numeric(14,2),
    review_growth      integer,
    favorite_count     integer,
    wiki_views         integer,
    score              numeric(10,4),
    collected_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT daily_metrics_trends_score CHECK (trends_score IS NULL OR trends_score >= 0),
    CONSTRAINT daily_metrics_counts CHECK (
        (ebay_count IS NULL OR ebay_count >= 0) AND
        (etsy_count IS NULL OR etsy_count >= 0) AND
        (rakuten_count IS NULL OR rakuten_count >= 0) AND
        (yahoo_count IS NULL OR yahoo_count >= 0) AND
        (favorite_count IS NULL OR favorite_count >= 0)
    ),
    CONSTRAINT daily_metrics_unique UNIQUE (metric_date, product_id, country_code)
);

CREATE TABLE IF NOT EXISTS factors (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_id    text NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    country_code  text NOT NULL DEFAULT 'GLOBAL',
    event_date    date,
    title         text NOT NULL,
    description   text NOT NULL,
    source_url    text,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS rankings (
    id            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ranking_date  date NOT NULL,
    country_code  text NOT NULL,
    product_id    text NOT NULL REFERENCES products(id) ON DELETE CASCADE,
    rank          integer NOT NULL,
    score         numeric(10,4) NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT rankings_rank_positive CHECK (rank > 0),
    CONSTRAINT rankings_unique_rank UNIQUE (ranking_date, country_code, rank),
    CONSTRAINT rankings_unique_product UNIQUE (ranking_date, country_code, product_id)
);

CREATE TABLE IF NOT EXISTS collection_runs (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_date         date NOT NULL,
    started_at       timestamptz NOT NULL DEFAULT now(),
    finished_at      timestamptz,
    status           text NOT NULL DEFAULT 'running',
    candidate_count  integer NOT NULL DEFAULT 0,
    accepted_count   integer NOT NULL DEFAULT 0,
    metric_count     integer NOT NULL DEFAULT 0,
    error_summary    text,
    CONSTRAINT collection_runs_status CHECK (
        status IN ('running', 'succeeded', 'partial', 'failed')
    ),
    CONSTRAINT collection_runs_counts CHECK (
        candidate_count >= 0 AND accepted_count >= 0 AND metric_count >= 0
    )
);

CREATE INDEX IF NOT EXISTS candidates_found_date_idx
    ON candidates (found_date DESC);

CREATE INDEX IF NOT EXISTS daily_metrics_product_date_idx
    ON daily_metrics (product_id, metric_date DESC);

CREATE INDEX IF NOT EXISTS daily_metrics_country_date_idx
    ON daily_metrics (country_code, metric_date DESC);

CREATE INDEX IF NOT EXISTS factors_product_date_idx
    ON factors (product_id, event_date DESC);

CREATE INDEX IF NOT EXISTS rankings_country_date_idx
    ON rankings (country_code, ranking_date DESC, rank);

CREATE INDEX IF NOT EXISTS collection_runs_run_date_idx
    ON collection_runs (run_date DESC, started_at DESC);

COMMIT;

ALTER TABLE daily_metrics ADD COLUMN IF NOT EXISTS wiki_views integer;
