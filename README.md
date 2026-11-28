# 福岡ライブ情報

福岡県内のライブハウス・ホールの公演を、公式サイトの公開情報から集めて日付順に見せるページ。

## 構成
- `scraper/venues.py` 会場リスト（約50会場、地域・種類・表記ゆれ）
- `scraper/sources.py` 情報源ごとの読み取り（会場公式18か所＋プロモーター2社）
- `scraper/classify.py` 「音楽／それ以外」の分け方と音楽ジャンルの付け方
- `scraper/build.py` 全部を巡回 → 重複をまとめる → `docs/data/events.json`
- `docs/index.html` 画面（`data/events.json` を読むだけの静的ページ）
- `state/raw/` 情報源ごとの前回結果。失敗したときはこれを表示し続ける
- `tests/` 読み取り部品のテスト（`python3 -m pytest -q tests`）

## 更新のしかた
```
python3 scraper/build.py            # 全部（約3分）
python3 scraper/build.py --only zepp,bea   # 一部だけ。ほかは前回分
```
- 同じサイトへは2秒以上あけ、失敗は3回まで聞き直す。1回の巡回で約60リクエスト。
- ある情報源が失敗、または急に0件になったら、前回分を使い「前回分を表示中」と画面に出す。
- 今日より前の公演、貸切（PRIVATE）、改修工事、式典・試験・展示会などは載せない。
- 演劇・ミュージカル・落語・お笑い・講演などは捨てずに「それ以外」タブへ分ける（新たに集めることはしない）。

## 情報源
| 情報源 | 読み方 |
|---|---|
| Zepp Fukuoka | 月別スケジュールページ（6か月分） |
| DRUM LOGOS / Be-1 / SON | 月別スケジュール（Shift_JIS、月移動はPOST） |
| BEAT STATION | 公式が配っている iCal ＋ トップページの時刻 |
| Queblick | 月別スケジュールページ |
| LIVE HOUSE 秘密 | トップページの告知 |
| LIVE HOUSE OP's | 月別スケジュールページ（Queblick と同じ作り） |
| Kieth Flack | 公式が配っている iCal ＋ 月表示ページの記事タグ（ジャンル） |
| the voodoo lounge | 月別ページ（202612.html など） |
| Gate's7 | 月別スケジュール（Shift_JIS）。日付の横のジャンル表示も使う |
| 天神 UTERO | イベント記事一覧 |
| LIV LABO | ライブ一覧ページ |
| 小倉FUSE | 月間スケジュール（monthly/?d=YYYY-MM-01） |
| UNITEDLAB | イベント告知一覧（LIVE のものだけ。時刻なし） |
| ROOMS | 公式に自動ではつながらないため、運用側が月1回ほど渡すデータを `manual/rooms.json` に入れる（自動更新は書き換えない） |
| 福岡市民ホール | 公演一覧（ジャンル「音楽」だけ） |
| 福岡サンパレス | 月間スケジュール表 |
| アクロス福岡 | 公演一覧（「コンサート」かつホール公演だけ） |
| BEA | 公式サイトが画面表示に使っている公演データ（JSON） |
| キョードー西日本 | 月別スケジュール（リスト形式）。会場リストにある会場だけ |

フライヤー画像：公式の公演ページ・一覧で使われている画像だけを、幅160pxの WebP にして `docs/thumbs/` に置く（`scraper/thumbs.py`）。

ジャンル：公演名・出演者・会場サイトのジャンル表示・説明文から、分かるものだけ付ける（`classify.py`）。分からない公演には付けない。

重複のまとめ方：同じ日・同じ会場で、アーティスト名が片方の公演名に含まれていれば同じ公演とみなす。会場公式の内容を優先し、プロモーターのリンクとプレイガイドのリンクを足す。

## 公開と自動更新
- 公開：GitHub Pages（main ブランチの `/docs` フォルダから公開。Actions でのデータ集めはしない）。
- 自動更新：Claude のクラウド定期実行が1日1回 `./update.sh` を動かし、データに変化があれば main に push する。
  GitHub Actions ではデータ集めをしない（Actions は Pages の表示更新だけ）。
- `update.sh` は テスト → 取得 → 件数チェック（50件未満なら送らない）→ commit → push。

### GitHub が使えなくなったときの別の道
`python3 scraper/build.py` を手元で動かし、`docs/` フォルダをそのまま別の静的ホスティング（Cloudflare Pages など）や claude.ai の Artifact に置けば同じ画面になる。
