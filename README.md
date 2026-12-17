# NOTAM

日本語 | [English](README.en.md)

NOTAM / TFR 情報を取得する小さなコマンドラインツールです。

| スクリプト | 取得元 | 認証 |
|---|---|---|
| `swim_dnotam.py` | 国土交通省航空局 **SWIM** のデジタルノータム（日本） | SWIM アカウントが必要 |
| `swim_aip.py` | **SWIM** の AIP ファイル（PDF・空域 KML など、日本） | SWIM アカウントが必要 |
| `faa_tfr.py` | **tfr.faa.gov** の TFR（Temporary Flight Restriction、米国） | 不要 |

## 必要な環境

- Python 3.9 以上（開発は 3.14）
- [`requests`](https://pypi.org/project/requests/)

```sh
git clone https://github.com/ytsuboi/NOTAM.git
cd NOTAM
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

以下の例は venv を有効にした状態（`python` が venv の Python を指す）を前提にしています。
新しいターミナルでは `source .venv/bin/activate` をやり直してください。
有効にしない場合は `python` の代わりに `.venv/bin/python` を使います。

## swim_dnotam.py — SWIM デジタルノータム

航空局 SWIM ポータル（`web.swim.mlit.go.jp`）にログインし、デジタルノータムを検索します。

### SWIM アカウント

**利用には各自の SWIM アカウントが必要です。** 事前に SWIM ポータル
（<https://top.swim.mlit.go.jp/>）で利用登録してください。このツールは、ポータルの
Web 画面でできる検索を自動化するだけのものです。SWIM の利用規約に従って使ってください。

認証情報は環境変数から読み込みます。

```sh
cp .env.example .env     # .env は git の管理対象外
vi .env                  # SWIM_USER / SWIM_PASS を設定
source .env
```

| 変数 | 内容 |
|---|---|
| `SWIM_USER` | SWIM のログイン ID（メールアドレス） |
| `SWIM_PASS` | SWIM のパスワード |

### 使い方

```sh
python swim_dnotam.py PARA                 # キーワード検索
python swim_dnotam.py PARA GLIDER --or     # OR 検索（既定は AND）
python swim_dnotam.py --fir RJJJ           # FIR で絞り込み
python swim_dnotam.py --location RJTT      # ロケーション（空港）で絞り込み
python swim_dnotam.py --code RTCA          # ノータムコード（Q の後ろ 4 文字）で絞り込み
python swim_dnotam.py --location RJTT --full   # ICAO 形式の全文を表示
python swim_dnotam.py PARA --json          # 生 JSON を出力
python swim_dnotam.py --location RJTT --xml ./xml   # AIXM XML を 1 件 1 ファイルで保存
```

| オプション | 説明 |
|---|---|
| `keyword` | キーワード（位置引数、省略可） |
| `--or` | キーワードを OR 検索にする（既定は AND） |
| `--fir` | FIR（例: `RJJJ`） |
| `--location` | ロケーション（例: `RJTT`） |
| `--nof` | NOTAM 発行機関 |
| `--code` | ノータムコード（例: `RTCA`） |
| `--full` | ICAO 形式の NOTAM 全文を表示 |
| `--json` | 生 JSON を出力 |
| `--xml DIR` | 各 NOTAM のデジタルノータム（AIXM XML）を `DIR` に保存 |

通常の出力は 1 件ごとに、ロケーション、番号、ノータムコード、有効期間、E) 項の本文です。
F) / G) 項（下限・上限高度）があれば、本文の後に `GND - 821FT AGL` のように表示します。

注意: 公開 API ではなく、ポータル内部の Web 用エンドポイントを使っています。
ポータル側の仕様が変わると動かなくなる可能性があります。

## swim_aip.py — SWIM AIP ファイル

SWIM の「AIPファイルダウンロードサービス」（S2002）から、AIP の PDF や空域の KML などを取得します。
SWIM アカウントと環境変数は `swim_dnotam.py` と同じです。ログインしないと取得できません。

### 使い方

```sh
python swim_aip.py ls                                  # 最上位の一覧
python swim_aip.py ls '1_AIP(PDF)/20261126'            # フォルダの中身
python swim_aip.py get '1_AIP(PDF)/20261126/ENR_20261201.pdf' -o ./aip   # ダウンロード
python swim_aip.py kml Civil_training                  # 民間訓練試験空域の属性を TSV で表示
python swim_aip.py kml Civil_training --grep CK21      # 名前などで絞り込み
python swim_aip.py kml Civil_training --save ./kml     # KML ファイルも保存
```

| サブコマンド | 説明 |
|---|---|
| `ls [PATH]` | フォルダの一覧（サイズ・更新日時・パス） |
| `get PATH... [-o DIR]` | ファイルをダウンロード（フォルダは不可） |
| `kml NAME` | 現行 AIRAC の `3_AIP(Shapefile, KML)` から、ファイル名に `NAME` を含む KML を 1 つ選び、各図形の属性を TSV で表示 |

`kml` のオプション:

| オプション | 説明 |
|---|---|
| `--grep REGEX` | いずれかの属性値に一致する行だけ表示（大文字小文字を区別しない） |
| `--airac YYYYMMDD` | AIRAC を指定（既定は今日時点で有効な最新のフォルダ） |
| `--save DIR` | KML ファイルを `DIR` にも保存 |

注意:

- 中身は Nextcloud の公開共有で、ログイン後に WebDAV で読んでいます。共有の URL は実行のたびにポータルから取得します。
- サーバーがときどき 503 を返すため、数回やり直します。
- 1 行は KML の図形 1 つです。同じ空域が複数の図形に分かれていることがあります。複数区画をまとめた図形では、区画ごとの高度が `RMK_ALT` に入っています。

## faa_tfr.py — FAA TFR

<https://tfr.faa.gov/> の公開エンドポイントから、有効な TFR と予定されている TFR の一覧を取得します。アカウントは不要です。

### 使い方

```sh
python faa_tfr.py                          # 全米の TFR 一覧
python faa_tfr.py --facility ZUA           # Guam CERAP 管内
python faa_tfr.py --state GU --full        # NOTAM 本文も表示
python faa_tfr.py --type SECURITY          # 種別で絞り込み（部分一致）
python faa_tfr.py --facility ZUA --kml ./tfr.kml   # 形状を KML で保存
python faa_tfr.py --json                   # 生 JSON を出力
```

| オプション | 説明 |
|---|---|
| `--facility` | ARTCC / CERAP（例: `ZUA`, `ZBW`） |
| `--state` | 州コード（例: `GU`, `MA`） |
| `--type` | TFR 種別で絞り込み（大文字小文字を区別しない部分一致） |
| `--full` | 各 TFR の NOTAM 本文を表示 |
| `--json` | 生 JSON を出力 |
| `--kml FILE` | TFR のポリゴンを KML で保存（Google Earth などで表示できる） |

注意: FAA の告知によると、2026-04-18 の USNS→NMS 移行以降、一部の TFR（Special Security
Instructions など）が tfr.faa.gov に載っていないことがあります。必ず公式の情報源も確認してください。

## 免責

これらのツールは、状況把握を助ける便利ツールにすぎず、公式の航空情報源ではありません。
飛行前には、必ず正規のブリーフィング手段で NOTAM / TFR を確認してください。

## ライセンス

[MIT](LICENSE)
