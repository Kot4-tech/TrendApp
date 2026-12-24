-- Initial tracked products. Safe to run more than once.
BEGIN;

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('chiikawa', 'ちいかわ', 'Chiikawa', 'chiikawa', 'chiikawa plush japan', 'Chiikawa', 140842, ARRAY['キャラクター', 'ぬいぐるみ', 'アニメ']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('mofusand', 'mofusand', 'mofusand', 'mofusand', 'mofusand plush japan', NULL, NULL, ARRAY['キャラクター', '猫', '雑貨']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('monchhichi', 'モンチッチ', 'Monchhichi', 'monchhichi', 'monchhichi plush japan', NULL, NULL, ARRAY['キャラクター', 'ぬいぐるみ', 'レトロ']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('sonny-angel', 'Sonny Angel', 'Sonny Angel', 'sonny angel hippers', 'sonny angel hippers japan', NULL, NULL, ARRAY['フィギュア', 'ブラインドボックス', '雑貨']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('tamagotchi', 'たまごっち', 'Tamagotchi', 'tamagotchi', 'tamagotchi japan limited', NULL, NULL, ARRAY['玩具', '電子ペット', 'レトロ']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('crayon-shinchan', 'クレヨンしんちゃん', 'Crayon Shin-chan', 'crayon shin chan', 'crayon shin chan plush japan', 'Crayon Shin-chan', NULL, ARRAY['アニメ', 'キャラクター', '雑貨']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('pompompurin', 'ポムポムプリン', 'Pompompurin', 'pompompurin', 'pompompurin plush japan', NULL, NULL, ARRAY['サンリオ', 'キャラクター', 'ぬいぐるみ']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('hello-kitty', 'ハローキティ', 'Hello Kitty', 'hello kitty japan limited', 'hello kitty japan limited plush', NULL, NULL, ARRAY['サンリオ', 'キャラクター', '日本限定']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('gunpla', 'ガンプラ', 'Gunpla', 'gunpla', 'gunpla limited japan model kit', 'Mobile Suit Gundam', NULL, ARRAY['ホビー', 'プラモデル', 'アニメ']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

INSERT INTO products (id, name_ja, name_en, trends_keyword, ebay_keyword, anilist_search, anilist_id, tags)
VALUES ('pokemon-cards', 'ポケモンカード', 'Pokemon Cards', 'japanese pokemon cards', 'japanese pokemon cards booster box', 'Pokemon', NULL, ARRAY['トレーディングカード', 'コレクション', 'ゲーム']::text[])
ON CONFLICT (id) DO UPDATE SET
    name_ja = EXCLUDED.name_ja,
    name_en = EXCLUDED.name_en,
    trends_keyword = EXCLUDED.trends_keyword,
    ebay_keyword = EXCLUDED.ebay_keyword,
    anilist_search = EXCLUDED.anilist_search,
    anilist_id = EXCLUDED.anilist_id,
    tags = EXCLUDED.tags,
    is_active = true,
    updated_at = now();

COMMIT;
