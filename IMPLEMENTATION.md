# TrendScope 実装メモ

## 現在の状態

UIは完成形に近い。ランキング、国タブ、詳細、スコア内訳、出品数、購入の強さ（推定）、トレンド傾向グラフ、要因、情報源を表示する。

データはまだサンプル。実データに差し替えれば完成する形にしてある。

## 差し替えポイント

### 1. フロントエンド

`index.html` は最初に `data/snapshot.json` を読みに行く。

- `data/snapshot.json` があれば実データ表示
- なければサンプル表示
- `file://` で開いて fetch できない場合もサンプル表示

つまり、バックエンドが `data/snapshot.json` を作ればUIはそのまま実データになる。

### 2. snapshot.json の形

最低限必要なのはこれ。

```json
{
  "date": "2026-12-22",
  "mode": "api",
  "countries": [{"code": "US", "name_ja": "アメリカ", "name_en": "United States"}],
  "products": [{"id": "chiikawa", "name_ja": "ちいかわ", "name_en": "Chiikawa", "tags": ["キャラクター"]}],
  "rows": [{
    "product_id": "chiikawa",
    "country": "US",
    "date": "2026-12-22",
    "trends_score": 85,
    "ebay_count": 1555,
    "etsy_count": null,
    "rakuten_count": null,
    "yahoo_count": null,
    "review_growth": null,
    "favorite_count": null,
    "history": [40, 45, 52, 60, 85],
    "score": 78.5
  }],
  "factors": [{
    "product_id": "chiikawa",
    "event_date": "2026-12",
    "title": "要因タイトル",
    "description": "出典がある説明",
    "source_url": "https://example.com"
  }]
}
```

### 3. バックエンド

入口は `backend/collect.py`。

すでに用意してあるもの:

- AniList取得
- Google Trends候補取得
- Google Trends比較スコア
- eBay Browse API
- Gemini要因候補
- Supabase upsert入口
- 追加情報源の入口 `backend/sources.py`
- 国とマーケット対応表 `data/countries.json`
- 無料情報源一覧 `data/sources.json`

完成までに置き換えるもの:

1. 候補発見を本実装にする
   - Google Trends RSS
   - AniList Trending
   - Jikan
   - Kitsu
   - MangaDex
   - Wikipedia Pageviews
   - TMDB
   - RAWG

2. 候補の正規化
   - 日本語名、英語名、別名をそろえる
   - 同じIPの重複をまとめる

3. キャラIP判定
   - Geminiで判定
   - 除外ルールも併用
   - スコアが低い候補は落とす

4. 品質ゲート
   - 取得元が2つ以上
   - 検索信号か市場信号がある
   - キャラIP判定が一定以上
   - 弱い日は前日ランキングを残す

5. 国別検証
   - Google Trends比較
   - Wikipedia閲覧数
   - YouTube
   - Bluesky
   - Twitch

6. 市場数
   - eBay各国版
   - Etsy
   - 楽天市場
   - Yahoo!ショッピング
   - 無料APIがない国は市場信号を弱く扱う

7. 購入の強さ（推定）
   - 購入率は取得不可
   - レビュー増加
   - お気に入り増加
   - 出品数の変化
   - 価格中央値の変化

8. 履歴グラフ
   - `rows[].history` に直近14日分の検索関心を入れる
   - 最新1日だけ上書き保存だと履歴が作れない
   - 履歴テーブルを持つか、Google Trends時系列を取得する

9. 要因
   - 出典URLがあるものだけ強く表示
   - 出典がないものは要因不明

## APIキー

`.env.example` を `.env` にコピーして入れる。

必要なもの:

- `EBAY_CLIENT_ID`
- `EBAY_CLIENT_SECRET`
- `GEMINI_API_KEY`
- `GEMINI_MODEL`
- `YOUTUBE_API_KEY`
- `TWITCH_CLIENT_ID`
- `TWITCH_CLIENT_SECRET`
- `TMDB_API_KEY`
- `RAWG_API_KEY`
- `ETSY_API_KEY`
- `RAKUTEN_APPLICATION_ID`
- `YAHOO_SHOPPING_CLIENT_ID`
- `SUPABASE_URL`
- `SUPABASE_SERVICE_ROLE_KEY`

キーはGitに入れない。`.gitignore` で `.env` を除外する。

## 実行イメージ

```powershell
cd C:\Users\troc2\Desktop\Catapult-TrendApp
py backend\collect.py --discover --trends --factors --output data\snapshot.json
```

その後、`index.html` を開くか、自宅サーバーで配信する。

## 完成条件

- 毎朝自動で候補が集まる
- 人間が承認しなくてもランキングが更新される
- 国タブで20か国切り替えられる
- 各IPで詳細、グラフ、要因、出品数が見える
- 無料サービスだけで動く
- 失敗した日は前日表示を壊さない

## DBは必要か

結論: あったほうがいい。理由は、履歴グラフ、レビュー増加、お気に入り増加、前日フォールバック、候補の重複排除に過去データが必要だから。

ただし最初から大きなDB設計は不要。最小構成はこれで足りる。

- `products`: IPマスター
- `candidates`: 発見した候補と品質ゲート結果
- `daily_metrics`: 国×IP×日付の指標履歴
- `factors`: 出典付き要因
- `rankings`: 公開用ランキング

UI表示だけなら `data/snapshot.json` でも動く。でも毎朝自動更新と履歴グラフまでやるならDB推奨。

## 使用している外部サービス・API

方針は無料サービスのみ。有料・審査・研究機関限定のものは使わない。

### 候補発見

| サービス | 用途 | 認証 | 状態 |
|---|---|---|---|
| Google Trends RSS | 国ごとの現在の検索トレンド候補 | 不要 | 入口あり |
| AniList GraphQL API | アニメのトレンド、人気度、放送予定 | 不要 | 実装入口あり |
| Jikan / MyAnimeList | MAL順位、スコア、季節アニメ | 不要 | アダプタあり |
| Kitsu API | アニメ・マンガ人気度 | 不要 | アダプタあり |
| MangaDex API | マンガ人気・更新 | 不要 | アダプタあり |
| Wikipedia Pageviews API | 記事閲覧数の伸び | 不要 | アダプタあり |
| TMDB API | 映画・ドラマのトレンド、公開日 | 無料APIキー | アダプタあり |
| RAWG API | ゲーム人気度 | 無料APIキー | アダプタあり |

### 検証・話題性

| サービス | 用途 | 認証 | 状態 |
|---|---|---|---|
| Google Trends比較 | 候補同士の検索関心を共通スケールで比較 | 不要 | 入口あり |
| Wikipedia Pageviews API | 閲覧数の増加確認 | 不要 | アダプタあり |
| YouTube Data API | 動画数、再生数、国別人気動画 | 無料APIキー | アダプタあり |
| Bluesky API | 公開投稿の言及量 | 無料アカウントが必要な場合あり | アダプタあり |
| Twitch API | 配信カテゴリ、視聴者数 | Client ID / Secret | 未実装・候補 |
| AniList / Jikan / Kitsu | 作品人気度の裏取り | 不要 | 入口あり |

### 市場・出品数

| サービス | 用途 | 認証 | 状態 |
|---|---|---|---|
| eBay Browse API | 海外出品数、価格中央値 | Client ID / Secret | 実装入口あり |
| Etsy API | ハンドメイド・コレクション出品数、お気に入り | 無料APIキー | アダプタあり |
| 楽天市場API | 日本国内の商品数、レビュー件数、レビュー平均 | Application ID | アダプタあり |
| Yahoo!ショッピング商品検索API | 日本国内の商品数 | Client ID | アダプタあり |

国ごとの対応は `data/countries.json` にある。Coupang、Gmarket、Shopee、Lazada、Tokopedia、Mercado Libre、Allegroは有力だが、無料公式の商品検索APIが弱いため、現設計では市場数を直接取らず「無料APIなし」として扱う。

### 判定・要因生成

| サービス | 用途 | 認証 | 状態 |
|---|---|---|---|
| Gemini API | キャラIP判定、候補生成、要因候補抽出 | 無料枠APIキー | 実装入口あり |

Geminiの出力はそのまま公開しない。品質ゲートと出典URL確認を通したものだけ使う。

### 保存・配信

| サービス | 用途 | 認証 | 状態 |
|---|---|---|---|
| Supabase | PostgreSQL、履歴保存、公開ランキング読み取り | URL / anon key / service_role key | upsert入口あり |
| GitHub Actions | 毎朝バッチ実行候補 | GitHub Secrets | 未設定 |
| 自宅サーバー | UI配信候補 | なし | 未設定 |

Supabaseの `service_role` キーはバックエンド専用。フロントエンドや公開リポジトリに入れない。

### 使わないもの

- X API: 従量課金のため使わない
- TikTok Research API: 研究機関向けのため使わない
- Instagram Graph API: 審査と制限が強いため使わない
- Pinterest API: 公開検索用途の制限が強いため使わない
- Reddit API: アクセス条件が厳しいため使わない
- Amazon商品検索API: 条件が厳しいため使わない
- Mercari: 公開の出品検索APIがないため使わない

## snapshot.json の自動作成

`data/snapshot.json` はUIが読む実データファイル。バックエンドの `backend/collect.py` が作る。

手動実行:

```powershell
cd C:\Users\troc2\Desktop\Catapult-TrendApp
.\run_daily.ps1
```

中身はこれ。

```powershell
py backend\collect.py --discover --trends --factors --output data\snapshot.json
```

自動実行の候補は2つ。

1. 自宅サーバー / MousePro のタスクスケジューラ
   - 毎朝 `run_daily.ps1` を実行
   - `.env` からAPIキーを読む
   - `data\snapshot.json` を更新
   - UIは同じフォルダを配信する

2. GitHub Actions
   - `.github/workflows/daily-snapshot.yml` を使う
   - APIキーは GitHub Secrets に入れる
   - 毎朝 `collect.py` を実行
   - Supabaseへ保存する、または生成物を配信先へ渡す

失敗した日は古い `snapshot.json` を上書きしないのが安全。本実装では、品質ゲートを通ったときだけ新しいsnapshotへ差し替える。
