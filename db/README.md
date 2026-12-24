# TrendWatcher DB

自宅サーバー上のPostgreSQLで使うスキーマと初期データ。

設計の全体像は `docs/home-db-design.md` を参照。

## ファイル

- `schema.sql`：6テーブルとインデックスを作成する
- `seed_products.sql`：初期追跡IPを `products` へ登録する

どちらも再実行できる。

## 適用順

1. `trendwatcher` データベースを作成する
2. `schema.sql` を適用する
3. `seed_products.sql` を適用する
4. collector用とexporter用のロールへ権限を付ける

## ロール

- `trend_writer`：collector用。候補・指標・要因・ランキング・実行記録へ書き込む
- `trend_reader`：exporter用。SELECTだけ

パスワードはこのリポジトリへ書かない。
サーバー上の `.env` など、Git管理外の場所で管理する。

権限付与の例：

```sql
GRANT SELECT, INSERT, UPDATE, DELETE
ON products, candidates, daily_metrics, factors, rankings, collection_runs
TO trend_writer;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA public
TO trend_writer;

GRANT SELECT
ON products, candidates, daily_metrics, factors, rankings, collection_runs
TO trend_reader;
```

## 公開範囲

PostgreSQLのポートはLANやインターネットへ公開しない。
collectorとexporterだけがDocker内部ネットワークから接続する。
画面はDBへ直接接続せず、exporterが生成した `snapshot.json` を読む。
