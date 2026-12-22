# TrendScope 引き継ぎ資料

## 1. これは何か

TrendScopeは、海外で伸びている日本のキャラクターIPを毎朝自動で発見し、国別ランキングと要因を表示するWebアプリです。

人間が候補を承認する運用にはしません。候補発見、キャラIP判定、品質ゲート、国別検証、スコア計算、ランキング更新までを自動化します。

情報源は無料サービスのみを使います。有料API、審査制API、研究機関限定APIは使いません。

## 2. 現在できているもの

UIは完成形に近い状態です。

- 国タブで20か国を切り替え
- 左側に国別ランキング
- ランキング部分だけスクロール
- 右側に選択IPの詳細
- 総合スコア、検索関心、市場スコア
- 出品数をサービス別に表示
- 購入の強さ（推定）
- 直近14日間のトレンド傾向グラフ
- スコア内訳
- 伸びた要因
- 使用情報源

現在表示されているデータはサンプルです。実データ取得と判定ロジックを置き換えれば完成する構成になっています。

## 3. ファイル構成

```text
Catapult-TrendApp/
  index.html              UI本体。CSS/JS/サンプルデータを内包
  IMPLEMENTATION.md       実装メモ
  HANDOFF.md              この資料
  data/
    products.json         商品/IPマスターと国一覧
    countries.json        国ごとの有力マーケット対応表
    sources.json          無料情報源一覧
    candidates.example.json
    sample-snapshot.json
    snapshot.json         実データ。バックエンドが生成する
  backend/
    collect.py            取得バッチ入口
    sources.py            追加情報源アダプタ
    requirements.txt
  .env.example            APIキー項目
  .gitignore
```

## 4. データの流れ

```text
毎朝バッチ起動
  ↓
候補発見API
  Google Trends RSS / AniList / Jikan / Kitsu / MangaDex /
  Wikipedia Pageviews / TMDB / RAWG
  ↓
候補の正規化・重複排除
  ↓
キャラIP判定
  Gemini + 除外ルール
  ↓
品質ゲート
  取得元2つ以上、検索信号か市場信号あり、IP判定が一定以上
  ↓
国別検証
  Google Trends比較 / Wikipedia / YouTube / Bluesky / Twitch
  ↓
市場数取得
  eBay各国版 / Etsy / 楽天市場 / Yahoo!ショッピング
  ↓
スコア計算
  ↓
Supabaseへ履歴保存
  ↓
data/snapshot.json 生成
  ↓
UI表示
```

失敗した日や品質が低い日は、古い `snapshot.json` を上書きせず、前日ランキングを残します。

## 5. UIとデータ形式

UIは最初に `data/snapshot.json` を読みます。

- `data/snapshot.json` があれば実データ表示
- なければサンプル表示
- `file://` で開いてfetchできない場合もサンプル表示

`snapshot.json` の最低限の形は以下です。

```json
{
  "date": "2026-12-22",
  "mode": "api",
  "countries": [
    {"code": "US", "name_ja": "アメリカ", "name_en": "United States"}
  ],
  "products": [
    {"id": "chiikawa", "name_ja": "ちいかわ", "name_en": "Chiikawa", "tags": ["キャラクター"]}
  ],
  "rows": [
    {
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
    }
  ],
  "factors": [
    {
      "product_id": "chiikawa",
      "event_date": "2026-12",
      "title": "要因タイトル",
      "description": "出典がある説明",
      "source_url": "https://example.com"
    }
  ]
}
```

## 6. 対象国

現在は20か国です。

アメリカ、イギリス、ドイツ、フランス、イタリア、スペイン、カナダ、オーストラリア、オランダ、ポーランド、シンガポール、香港、韓国、台湾、タイ、インドネシア、フィリピン、ブラジル、メキシコ、日本。

国ごとの有力マーケットは `data/countries.json` に定義しています。

重要な注意点として、すべての国で「その国の有力サイトから無料公式APIで出品数」が取れるわけではありません。

無料公式APIで市場数が取りやすい国:

- eBay各国版がある国
- 日本: 楽天市場、Yahoo!ショッピング
- 補助: Etsy

有力サイトはあるが無料公式の商品検索APIが弱い国:

- 韓国: Coupang、Gmarket
- 台湾、タイ、インドネシア、フィリピン: Shopee、Lazada、Tokopedia
- ブラジル、メキシコ: Mercado Libre、Shopee
- ポーランド: Allegro

後者はUIで「無料APIなし」と表示し、ランキングは検索・話題性・作品人気などの無料信号で作ります。

## 7. 外部サービス・API

### 候補発見

- Google Trends RSS
- AniList GraphQL API
- Jikan / MyAnimeList
- Kitsu API
- MangaDex API
- Wikipedia Pageviews API
- TMDB API
- RAWG API

### 検証・話題性

- Google Trends比較
- Wikipedia Pageviews API
- YouTube Data API
- Bluesky API
- Twitch API
- AniList / Jikan / Kitsu

### 市場・出品数

- eBay Browse API
- Etsy API
- 楽天市場API
- Yahoo!ショッピング商品検索API

出品数は合計せず、サービス別に表示します。理由は、サービスごとに売り手、商品性質、国カバーが違い、単純合計すると重複や国内需要を海外トレンドと誤認するためです。

### 判定・要因生成

- Gemini API

Geminiの出力はそのまま公開しません。品質ゲートと出典URL確認を通したものだけ使います。

### 保存・配信

- Supabase
- GitHub Actions
- 自宅サーバー

### 使わないもの

- X API: 従量課金
- TikTok Research API: 研究機関向け
- Instagram Graph API: 審査と制限が強い
- Pinterest API: 公開検索用途の制限が強い
- Reddit API: アクセス条件が厳しい
- Amazon商品検索API: 条件が厳しい
- Mercari: 公開の出品検索APIがない

## 8. スコア

現在の画面スコアはサンプル値です。

バックエンドには仮スコアが入っています。

```text
総合スコア = Google Trendsスコア × 0.72 + eBay出品数の対数スコア（最大28点）
```

本実装では以下を重み付けします。

- 検索関心: Google Trends、Wikipedia
- 市場: eBay、Etsy、楽天市場、Yahoo!ショッピング
- 話題性: YouTube、Bluesky、Twitch
- 作品人気: AniList、Jikan、Kitsu
- 購入の強さ: レビュー増加、お気に入り増加、出品数変化、価格中央値変化

購入率そのものは無料公式APIでは取得できません。閲覧数と購入数が内部データのためです。そのため購入の強さは代理指標で推定します。

## 9. DB設計

DBはあったほうがよいです。理由は、履歴グラフ、レビュー増加、お気に入り増加、前日フォールバック、候補重複排除に過去データが必要なためです。

Supabase無料枠で足りる見込みです。DB 500MB、APIリクエスト無制限、egress 5GB + cached 5GB程度。毎朝バッチがDBを触るため、低アクティビティによる一時停止も回避しやすいです。

最小テーブル:

- `products`: IPマスター
- `candidates`: 発見した候補と品質ゲート結果
- `daily_metrics`: 国×IP×日付の指標履歴
- `factors`: 出典付き要因
- `rankings`: 公開用ランキング

`daily_metrics` は90日〜180日だけ残し、古いものは集約または削除します。生レスポンスは保存せず、必要な数値だけ保存します。

Supabaseの `service_role` キーはバックエンド専用です。フロントエンドや公開リポジトリに入れないでください。

## 10. APIキー

`.env.example` を `.env` にコピーして設定します。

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

GitHub Actionsで実行する場合は、同じ項目をGitHub Secretsに入れます。

## 11. 実行方法

手動実行:

```powershell
cd C:\Users\troc2\Desktop\Catapult-TrendApp
py backend\collect.py --discover --trends --factors --output data\snapshot.json
```

自動実行候補:

1. MousePro / 自宅サーバーのタスクスケジューラで毎朝実行
2. GitHub Actionsで毎朝実行し、Supabaseへ保存

## 12. 残作業

完成までに必要な置き換え作業は以下です。

1. 候補発見の本実装
2. 候補名の正規化と重複排除
3. GeminiによるキャラIP判定
4. 品質ゲート
5. 国別検証の本実装
6. eBay / Etsy / 楽天市場 / Yahoo!ショッピングの市場数取得
7. 購入の強さの代理指標計算
8. 履歴グラフ用データ保存
9. 出典付き要因生成
10. Supabase保存
11. 毎朝自動実行
12. 失敗時に前日表示を残すフォールバック

UIから作り直す必要はありません。実データ取得と判定ロジックの置き換えが中心です。

## 13. 完成条件

- 毎朝自動で候補が集まる
- 人間が承認しなくてもランキングが更新される
- 国タブで20か国切り替えられる
- 各IPで詳細、グラフ、要因、出品数が見える
- 無料サービスだけで動く
- 失敗した日は前日表示を壊さない
- APIキーが公開リポジトリに入っていない

## 14. 注意点

- Google Trendsは公式APIではなく、レート制限に注意する
- eBay Browse APIは販売中出品のみで、売れた履歴は制限が強い
- 出品数は販売数ではない
- 購入率は取得不可で、代理指標で推定する
- 国ごとに使えるマーケットが違う
- 無料APIでも上限があるため、候補を絞ってから重い取得をする
- Geminiの要因は出典URLがないものを強く表示しない
