# トレンドウォッチャー 自宅DB版 設計メモ（2026-12-24）

## 目的

2027-01-15のデモまでに、IPごとの14日グラフを実データで表示できる状態を作る。

そのため、DBの最終置き場所を決める前に、自宅サーバーのPostgreSQLへ日次履歴を溜め始める。
データは後からSupabase等へ移せる形にし、自宅DBへ固定しない。

## 基本方針

- 履歴を保持する。最新1日だけの上書きにはしない。
- PostgreSQLはインターネットへ直接公開しない。
- 画面はDBへ直接接続しない。
- まずは毎日 `snapshot.json` を生成し、現在の静的画面がそれを読む。
- APIが必要になったら、読み取り専用APIを後から追加する。
- APIキーやDBパスワードはGitHub・フロントエンド・チャットへ入れない。
- 取得に失敗した日は、前日の公開データを残す。

## 全体構成

```text
AniList / Google Trends RSS / 各種API
                |
                v
        collector（Python）
          候補発見・品質ゲート
          指標取得・スコア計算
                |
                v
   PostgreSQL（自宅サーバー内のみ）
     products / candidates
     daily_metrics / factors / rankings
                |
                v
        exporter（Python）
          snapshot.jsonを生成
                |
                v
       Caddy（静的配信）
                |
          Cloudflare Tunnel
                |
              利用者
```

## 自宅サーバー上の配置

既存のレッツノート上のDocker Composeへ、トレンドウォッチャー用のDBを追加する。

推奨は、既存の第五人格アプリ用DBとは分けること。

- データベース名：`trendwatcher`
- 書き込み用ロール：`trend_writer`
- 読み取り用ロール：`trend_reader`
- PostgreSQLのポートはホストへ公開しない
- collectorとexporterだけがDocker内部ネットワークから接続する
- パスワードはサーバー上の `.env` に置き、権限は `600`
- `.env` はGit管理しない

同じPostgreSQLコンテナ内に別DBを作るか、専用コンテナを立てるかは実装時に決める。
分離を優先するなら専用コンテナ、運用を軽くするなら同一コンテナ内の別DB・別ロールでよい。

## 処理の流れ

### 毎朝の収集

実行時刻の目安は06:00 JST。

1. AniList Trending、Google Trends RSSなどから候補を取得する。
2. 候補名を正規化し、既存IPと重複しないか確認する。
3. キャラクターIPらしさ、複数ソースでの裏付け、検索・市場シグナルで品質ゲートを通す。
4. 採用候補と既存の追跡対象について、国別指標を取得する。
5. `daily_metrics` へ日付付きで保存する。
6. 国別ランキングを計算し、`rankings` へ保存する。
7. 出典URLのある要因だけを `factors` へ保存する。
8. exporterが最新ランキングと過去14日分から `snapshot.json` を生成する。
9. 生成に成功した場合だけ、公開中の `snapshot.json` を置き換える。

### 失敗時

- 一部APIだけ失敗した場合：取得できた項目だけ保存し、欠けた項目は `NULL` にする。
- 全体が失敗した場合：前日の `snapshot.json` をそのまま残す。
- 再実行した場合：unique制約とupsertにより、同じ日のデータを重複させない。
- 実行結果は `collection_runs` に残し、成功・部分成功・失敗を追えるようにする。

## テーブル設計

### products

IPマスター。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | text | 主キー。`chiikawa` のようなスラッグ |
| `name_ja` | text | 日本語名 |
| `name_en` | text | 英語名 |
| `trends_keyword` | text | Google Trends用キーワード |
| `ebay_keyword` | text | eBay検索用キーワード |
| `anilist_search` | text | AniList検索用文字列 |
| `anilist_id` | integer | null可 |
| `tags` | text[] | null可 |
| `is_active` | boolean | 追跡中かどうか |
| `created_at` | timestamptz | 作成日時 |
| `updated_at` | timestamptz | 更新日時 |

### candidates

毎朝見つけた候補と自動判定結果。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | bigint | 主キー |
| `found_date` | date | 発見日 |
| `normalized_name` | text | 重複判定用の正規化名 |
| `name_ja` | text | null可 |
| `name_en` | text | null可 |
| `product_id` | text | `products.id`。未登録ならnull |
| `country_code` | text | 全体なら `GLOBAL` |
| `sources` | text[] | 発見元サービス |
| `ip_score` | numeric | キャラIPらしさ。0〜1 |
| `status` | text | `accepted` / `rejected` |
| `reject_reason` | text | null可 |
| `created_at` | timestamptz | 作成日時 |

unique制約：

```text
(found_date, normalized_name, country_code)
```

### daily_metrics

国 × IP × 日付の履歴。14日グラフの本体。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | bigint | 主キー |
| `metric_date` | date | 対象日 |
| `product_id` | text | `products.id` |
| `country_code` | text | US / GB / DE / JPなど |
| `trends_score` | integer | null可 |
| `ebay_count` | integer | null可 |
| `etsy_count` | integer | null可 |
| `rakuten_count` | integer | null可 |
| `yahoo_count` | integer | null可 |
| `ebay_median_price` | numeric | null可 |
| `review_growth` | integer | null可 |
| `favorite_count` | integer | null可 |
| `score` | numeric | 総合スコア |
| `collected_at` | timestamptz | 取得日時 |

unique制約：

```text
(metric_date, product_id, country_code)
```

取れなかった値は0ではなく `NULL` にする。
0は「実際に0だった」、NULLは「取得できなかった」という意味に分ける。

保持期間はまず180日。
古いデータは、必要になったら月次集約してから削除する。

### factors

出典付きの要因。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | bigint | 主キー |
| `product_id` | text | `products.id` |
| `country_code` | text | 全体なら `GLOBAL` |
| `event_date` | date | null可 |
| `title` | text | 要因の見出し |
| `description` | text | 説明 |
| `source_url` | text | 出典URL。公開する要因では必須 |
| `created_at` | timestamptz | 作成日時 |

出典URLがない要因は、画面へ出さない。

### rankings

公開用に整えた国別順位。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | bigint | 主キー |
| `ranking_date` | date | ランキング日 |
| `country_code` | text | 国コード |
| `product_id` | text | `products.id` |
| `rank` | integer | 順位 |
| `score` | numeric | 総合スコア |
| `created_at` | timestamptz | 作成日時 |

unique制約：

```text
(ranking_date, country_code, rank)
(ranking_date, country_code, product_id)
```

### collection_runs

収集処理の運用記録。

| 列 | 型 | 備考 |
|---|---|---|
| `id` | bigint | 主キー |
| `run_date` | date | 対象日 |
| `started_at` | timestamptz | 開始日時 |
| `finished_at` | timestamptz | 終了日時。実行中はnull |
| `status` | text | `running` / `succeeded` / `partial` / `failed` |
| `candidate_count` | integer | 候補数 |
| `accepted_count` | integer | 採用数 |
| `metric_count` | integer | 保存した指標数 |
| `error_summary` | text | エラー概要。秘密情報を含めない |

## snapshot.json

画面が直接読む公開用ファイル。

含めるもの：

- 生成日時
- ランキング日
- 国別ランキング
- IP名、タグ、総合スコア
- 検索・市場指標
- 過去14日分の履歴
- 出典URLのある要因
- 使用したデータソース

含めないもの：

- APIキー
- DB接続情報
- 生レスポンス全体
- 出典のない要因
- 内部エラー詳細

exporterは一時ファイルへ書き終えてから置き換える。
途中まで書かれたJSONを公開しない。

## 権限とセキュリティ

- PostgreSQLはDocker内部ネットワークだけに置く。
- Cloudflare TunnelからDBへ直接つながない。
- collectorは `trend_writer`、exporterは `trend_reader` を使う。
- `trend_reader` にはSELECTだけ許可する。
- DBパスワードとAPIキーはサーバー上の `.env` に置く。
- `.env` の権限は `600` にする。
- ログへAPIキー付きURLやパスワードを出さない。
- 管理アクセスはSSHまたはTailscale経由に限る。

## バックアップ

- 毎日 `pg_dump` で `trendwatcher` DBを保存する。
- 自宅サーバー内には14日分残す。
- 週1回、MouseProなど別媒体へコピーする。
- デモ前に1回、復元できるか確認する。

自宅サーバーだけにバックアップを置くと、SSD故障時にDBとバックアップを同時に失うため、別媒体コピーを必須とする。

## Supabaseへ移す場合

移行しやすくするため、次を守る。

- `product_id` は数字ではなくスラッグにする。
- PostgreSQL標準の型を中心に使う。
- 自宅サーバー固有のパスや設定をDBへ入れない。
- `pg_dump` またはCSVで移せる形にする。
- 画面は `snapshot.json` を読むため、DB移行時も画面を大きく変えずに済む。

## 実装順

### Phase 1：DBの土台

- `trendwatcher` DBとロールを作る。
- 6テーブルを作る。
- 既存の種IPを `products` へ入れる。
- サンプル指標を入れて、14日グラフ用データを取り出せるか確認する。

### Phase 2：キー不要の収集

- AniList TrendingとGoogle Trends RSSから候補を取得する。
- 候補と品質ゲート結果を保存する。
- 日付付き履歴として保存する。
- 毎日06:00に自動実行する。

### Phase 3：公開データ生成

- 国別ランキングを計算する。
- `snapshot.json` を生成する。
- 現在の画面がサンプルではなく `snapshot.json` を読むようにする。
- 失敗時に前日分が残ることを確認する。

### Phase 4：市場指標

- eBay、Etsy、楽天、Yahoo!ショッピング等を追加する。
- 国ごとに使えるサービスだけを使う。
- 無料APIがない国は、無理に他国の数値で代用しない。

### Phase 5：運用

- バックアップと復元確認。
- ログ確認。
- デモ前日に収集・表示・再起動後の復旧を確認する。

## 受け入れ条件

- 同じ日にcollectorを2回実行しても、指標が重複しない。
- APIの一部が失敗しても、取得できたデータは保存される。
- 全体が失敗しても、前日の画面が表示される。
- 14日分の履歴からグラフ用JSONを生成できる。
- DBポートがLAN・インターネットへ公開されていない。
- `.env` やAPIキーがGitHubへ入っていない。
- バックアップから復元できる。

## 未決定事項

- 公開用サブドメイン名
- collectorを自宅サーバー上で動かすか、GitHub ActionsからSSH経由で実行するか
- DB担当との役割分担。Supabase案をどう扱うか
- 収集開始日。遅くとも2027-01-01、できれば2026-12-29〜31
- 総合スコアの最終的な重み
- 要因生成に使うAIと、出典確認の方法
