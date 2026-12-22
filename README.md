# トレンドウォッチャー

海外で伸びている日本のキャラクターIPを毎朝自動で発見し、国別ランキングと要因を表示するWebアプリです。

人間が候補を承認する運用にはしません。候補発見、キャラIP判定、品質ゲート、国別検証、スコア計算、ランキング更新までを自動化します。情報源は無料サービスのみを使います。

## 現在の状態

UIは完成形に近い状態です。現在表示されているデータはサンプルで、実データ取得と判定ロジックを置き換えれば完成する構成になっています。

- 20か国の国タブ
- 左側に国別ランキング、ランキング部分だけスクロール
- 右側に選択IPの詳細
- 総合スコア、検索関心、市場スコア
- 出品数をサービス別に表示
- 購入の強さ（推定）
- 直近14日間のトレンド傾向グラフ
- スコア内訳、伸びた要因、使用情報源
- POP・カジュアルなデザイン、眼鏡キャラのアイコン

## 画面を見る

`index.html` を開くとサンプルデータで画面が表示されます。

実データの `data/snapshot.json` を読み込む場合は、フォルダ内でローカルサーバーを起動してください。

```powershell
py -m http.server 8000 --bind 127.0.0.1
```

ブラウザで `http://localhost:8000` を開きます。

UIは最初に `data/snapshot.json` を読みます。なければサンプル表示になります。

## データの流れ

```text
毎朝バッチ起動
  ↓
候補発見API
  ↓
候補の正規化・重複排除
  ↓
キャラIP判定（Gemini + 除外ルール）
  ↓
品質ゲート
  ↓
国別検証（検索関心・話題性・作品人気）
  ↓
市場数取得（eBay / Etsy / 楽天市場 / Yahoo!ショッピング）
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

## snapshot.json の自動作成

手動実行:

```powershell
cd C:\Users\troc2\Desktop\Catapult-TrendApp
py backend\collect.py --discover --trends --factors --output data\snapshot.json
```

自動実行候補:

1. MousePro / 自宅サーバーのタスクスケジューラで毎朝実行
2. GitHub Actionsで毎朝実行し、Supabaseへ保存

## 外部サービス・API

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

出品数は合計せず、サービス別に表示します。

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

## 対象国

アメリカ、イギリス、ドイツ、フランス、イタリア、スペイン、カナダ、オーストラリア、オランダ、ポーランド、シンガポール、香港、韓国、台湾、タイ、インドネシア、フィリピン、ブラジル、メキシコ、日本の20か国です。

国ごとの有力マーケットは `data/countries.json` に定義しています。無料公式APIで市場数が取れない国は「無料APIなし」と表示し、検索・話題性・作品人気などの無料信号でランキングを作ります。

## スコア

現在の画面スコアはサンプル値です。バックエンドの仮スコアは以下です。

```text
総合スコア = Google Trendsスコア × 0.72 + eBay出品数の対数スコア（最大28点）
```

本実装では、検索関心、市場、話題性、作品人気、購入の強さの代理指標を重み付けします。

購入率そのものは無料公式APIでは取得できません。レビュー増加、お気に入り増加、出品数変化、価格中央値変化などで推定します。

## DB設計

DBはあったほうがよいです。履歴グラフ、レビュー増加、お気に入り増加、前日フォールバック、候補重複排除に過去データが必要なためです。

Supabase無料枠で足りる見込みです。

最小テーブル:

- `products`: IPマスター
- `candidates`: 発見した候補と品質ゲート結果
- `daily_metrics`: 国×IP×日付の指標履歴
- `factors`: 出典付き要因
- `rankings`: 公開用ランキング

`daily_metrics` は90日〜180日だけ残し、古いものは集約または削除します。生レスポンスは保存せず、必要な数値だけ保存します。

## APIキー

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

Supabaseの `service_role` キーはバックエンド専用です。フロントエンドや公開リポジトリに入れないでください。

## フォルダ構成

```text
Catapult-TrendApp/
  index.html              UI本体。CSS/JS/サンプルデータを内包
  README.md               このファイル
  IMPLEMENTATION.md       実装メモ
  HANDOFF.md              引き継ぎ資料
  assets/
    trendwatcher-icon.webp
    trendwatcher-icon-black-border.png
    trendwatcher-icon-transparent.png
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

## 残作業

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

## 注意

- APIキーは `.env` にだけ書く
- `.env` はGitに上げない
- eBay出品数は販売数ではない
- Google Trendsの値は国同士で単純比較しない
- サンプルデータは実測値ではない
- Google Trendsは公式APIではなく、レート制限に注意する
