"""公演を「音楽／それ以外」に分け、音楽なら分かる範囲でジャンルを付ける。

使う手がかり：公演名・出演者、会場サイトのジャンル表示（Gate's7 の POPS/ROCK、
Kieth Flack の記事タグ、市民ホールの分類）、説明文。分からないものには付けない。
"""
import re

# ---------------------------------------------------------------- それ以外（音楽ではない催し）
OTHER_TYPES = [
    ("講演・トーク", re.compile(r"講演|講座|市民大学|セミナー|トークショー|トークライブ|トークイベント|対談|シンポジウム|フォーラム|ラジオ公開|公開収録")),
    ("ミュージカル", re.compile(r"ミュージカル|musical", re.I)),
    ("落語・演芸", re.compile(r"落語|寄席|講談|浪曲|漫談|演芸|独演会|二人会|三人会|笑福亭|桂文|桂米|桂南|林家|三遊亭|春風亭|柳家|立川談|立川志|古今亭|月亭")),
    ("お笑い", re.compile(r"お笑い|漫才|コント(?!ラ)|吉本|よしもと|芸人|コメディ|comedy|新喜劇|爆笑|ものまね|モノマネ|綾小路きみまろ", re.I)),
    ("伝統芸能", re.compile(r"能楽|狂言|歌舞伎|文楽|神楽|人形浄瑠璃|日本舞踊|薪能")),
    ("ダンス・バレエ", re.compile(r"バレエ|ballet|ダンス公演|舞踊|ベリーダンス|belly ?dance|コンテンポラリーダンス", re.I)),
    ("演劇", re.compile(r"演劇|劇団|朗読劇|芝居|舞台「|舞台『|ストレートプレイ|一人芝居|人形劇")),
    ("その他", re.compile(r"マジック|サーカス|プロレス|格闘技|ボクシング|上映会|映画祭|ポーカー|コスプレ|eスポーツ|アイスショー|将棋|囲碁|怪談|ランウェイ|runway|ファッションショー")),
]
# これがあれば音楽公演とみなす（「バレエ音楽コンサート」などを音楽側に残す）
MUSIC_WORD = re.compile(r"コンサート|演奏会|リサイタル|concert|recital|弾き語り|オーケストラ|交響楽団|ワンマン|one ?man|band ?set|バンドセット|ライブツアー|live ?tour", re.I)
# 音楽の言葉があっても「それ以外」にする種類（ミュージカルのコンサート版、お笑いの「ライブ」など）
STRONG_TYPES = {"ミュージカル", "お笑い", "落語・演芸"}
# ただし「音楽と演芸のつどい」のように音楽が主なものは音楽側
MIXED = re.compile(r"音楽と演芸|音楽.{0,4}演芸")
# 市民ホールなどの分類名 → それ以外の種類
SRC_TYPE = {"演劇": "演劇", "舞踊": "ダンス・バレエ", "ダンス": "ダンス・バレエ", "バレエ": "ダンス・バレエ",
            "伝統": "伝統芸能", "演芸": "落語・演芸", "お笑い": "お笑い", "講演": "講演・トーク",
            "トーク": "講演・トーク", "講座": "講演・トーク", "セミナー": "講演・トーク"}
# 会場サイトのジャンル表示のうち、音楽ではないもの（Gate's7 の BELLY DANCE など）
SRC_NOT_MUSIC = re.compile(r"belly ?dance|ベリーダンス|dance ?show|お笑い|演劇|トーク", re.I)


def other_type(e):
    """音楽ではない催しなら種類名、音楽なら None。"""
    if e.get("force_other"):
        return e["force_other"]
    text = f"{e.get('title') or ''} {e.get('artist') or ''}"
    g = (e.get("genre") or "").strip()  # 市民ホールの分類
    sg = e.get("src_genre") or ""
    if (g and g != "音楽") or SRC_NOT_MUSIC.search(sg):
        # 会場サイトが音楽以外としているもの：公演名から細かく、だめなら分類名から
        for name, rx in OTHER_TYPES:
            if rx.search(text):
                return name
        for k, v in SRC_TYPE.items():
            if k.lower() in (g + " " + sg).lower():
                return v
        return "ダンス・バレエ" if re.search(r"dance", sg, re.I) else "その他"
    if not MIXED.search(text):
        for name, rx in OTHER_TYPES:
            if name in STRONG_TYPES and rx.search(text):
                return name
    if g == "音楽" or MUSIC_WORD.search(text):
        return None
    for name, rx in OTHER_TYPES:
        if rx.search(text):
            return name
    return None


# ---------------------------------------------------------------- 音楽ジャンル
# (ジャンル名, 公演名・出演者・会場のジャンル表示で見る正規表現, 説明文で見る正規表現)
# 説明文は「DJ」や「ハウス」など前座・会場名でも出る言葉で誤爆しやすいので、強い言葉だけにする。
G = re.compile
MUSIC_GENRES = [
    ("ロック", G(r"\brock\b|(?<!ブ)ロック|\bpunk\b|パンク|\bemo\b|garage|ガレージ|grunge|グランジ|shoegaze|シューゲ|オルタナ|alternative|new wave|ニューウェ[ーイ]ブ|ヴィジュアル系|visual kei|V系|ギターロック|ロックンロール|rock ?'?n'? ?roll|rockabilly|ロカビリー", re.I),
     G(r"ロックバンド|パンクバンド|ギターロック|ヴィジュアル系|V系|rock ?band|punk ?rock", re.I)),
    ("メタル・ハードコア", G(r"metal|メタル|hard ?core|ハードコア|deathcore|thrash|スラッシュメタル|grind|doom|sludge|screamo|スクリーモ|ラウド|loud ?rock", re.I),
     G(r"metal|メタル|hard ?core|ハードコア|ラウドロック", re.I)),
    ("ポップス", G(r"\bpops?\b|ポップス|j-?pop|シンガーソングライター|シンガー・ソングライター|\bSSW\b|歌謡ポップ|city ?pop|シティポップ", re.I),
     G(r"シンガーソングライター|シンガー・ソングライター|j-?pop|ポップス", re.I)),
    ("ジャズ", G(r"jazz|ジャズ|big ?band|ビッグバンド|スウィング|swing|bossa|ボサノ[バヴ]", re.I),
     G(r"jazz|ジャズ|ビッグバンド", re.I)),
    ("ブルース・ソウル", G(r"blues|ブルース|\bsoul\b|ソウルミュージック|r ?& ?b|\brb\b|funk|ファンク(?!ラブ)|gospel|ゴスペル|doo-?wop|motown", re.I),
     G(r"blues|ブルース|ゴスペル|gospel|ファンク(?!ラブ)|\bfunk\b", re.I)),
    ("クラブ・ダンス", G(r"\bdj\b|club ?night|クラブイベント|(?<!ライブ)ハウス(?!食品)|(?<!live )\bhouse\b|techno|テクノ|\bedm\b|disco|ディスコ|drum ?(n|&|and) ?bass|\bdnb\b|trance|トランス|dance ?music|ダンスミュージック|bass ?music|dubstep|electronica|エレクトロニカ|all ?mix|\bbeats\b|minimal|nu disco|dance session|オールナイト|all ?night", re.I),
     G(r"techno|テクノ|ディスコ|disco|dance ?music|ダンスミュージック|オールナイト|all ?night ?long", re.I)),
    ("ヒップホップ", G(r"hip ?-?hop|ヒップホップ|\brap\b|ラップ|ラッパー|mc ?battle|フリースタイル|freestyle|b-?boy|breaking|japanese ?hip ?hop", re.I),
     G(r"hip ?-?hop|ヒップホップ|ラッパー|mc ?battle", re.I)),
    ("レゲエ・ワールド", G(r"reggae|レゲエ|\bdub\b|\bska\b|world ?music|ワールドミュージック|latin|ラテン|salsa|サルサ|flamenco|フラメンコ|afro|アフロ|tango|タンゴ|ハワイアン|ケルト|celtic|アイリッシュ|民族音楽|ガムラン", re.I),
     G(r"reggae|レゲエ|フラメンコ|サルサ|ワールドミュージック", re.I)),
    ("クラシック", G(r"交響楽団|オーケストラ|フィルハーモニー|管弦楽|リサイタル|室内楽|吹奏楽|合唱|オペラ|弦楽|ピアノ.{0,6}(コンサート|演奏会)|定期演奏会|クラシック|classical|チェンバロ|パイプオルガン", re.I),
     G(r"交響楽団|管弦楽|室内楽|クラシック", re.I)),
    ("和楽器・邦楽", G(r"箏|尺八|三味線|和太鼓|琵琶|雅楽|民謡|津軽", re.I), None),
    ("歌謡・演歌", G(r"演歌|歌謡|シャンソン|chanson|ムード歌謡|昭和歌謡|歌謡ショー|歌謡コンサート", re.I),
     G(r"演歌|歌謡曲|シャンソン", re.I)),
    ("アコースティック", G(r"弾き語り|acoustic|アコースティック|unplugged|アンプラグド|\bfolk\b|フォーク(?!ダンス)", re.I),
     G(r"弾き語り|アコースティック", re.I)),
    ("アイドル", G(r"アイドル|idol|HKT48|AKB48|SKE48|NMB48|STU48|坂46|ハロー!プロジェクト|Hello! Project|地下アイドル|あいどる", re.I),
     G(r"アイドル|チェキ|特典会|物販特典", re.I)),
    ("アニソン・声優", G(r"アニソン|anison|声優|ボカロ|ボーカロイド|vocaloid|vtuber|ゲーム音楽|アニメ.{0,4}(ソング|主題歌|ライブ)", re.I),
     G(r"アニソン|声優|ボカロ", re.I)),
    ("実験・音響", G(r"experimental|エクスペリメンタル|実験音楽|\bnoise\b|ノイズ|\bdrone\b|ドローン(?!ショー)|ambient|アンビエント|即興|improvis|インプロ|電子音響|electro-?acoustic|音響|musique concr[eè]te|現代音楽|sound ?art|サウンドアート|field ?record|フィールドレコーディング|modular|モジュラー|industrial|インダストリアル|leftfield", re.I),
     G(r"experimental|エクスペリメンタル|実験音楽|\bnoise\b|ノイズミュージック|\bdrone\b|ambient|アンビエント|即興演奏|improvis|電子音響|electro-?acoustic|現代音楽|サウンドアート|sound ?art|フィールドレコーディング|モジュラーシンセ", re.I)),
]
GENRE_NAMES = [g[0] for g in MUSIC_GENRES]
# 見た目の札（ジャンルとは別。公演の形）
FORMS = [
    ("クリスマス", re.compile(r"クリスマス|christmas|x'?mas", re.I)),
]


def music_genres(e):
    head = " ".join(x for x in (e.get("title"), e.get("artist"), e.get("src_genre")) if x)
    desc = e.get("_text") or ""
    out = []
    for name, rx, rx_desc in MUSIC_GENRES:
        if rx.search(head) or (rx_desc and desc and rx_desc.search(desc)):
            out.append(name)
    # 「ロック」と「メタル・ハードコア」が両方なら細かい方だけ
    if "メタル・ハードコア" in out and "ロック" in out and not re.search(r"\brock\b|ロック", head, re.I):
        out.remove("ロック")
    return out


def forms(e):
    """公演の形の札（ツアー・対バン・クリスマス）。"""
    text = f"{e.get('title') or ''} {e.get('artist') or ''}"
    out = [name for name, rx in FORMS if rx.search(text)]
    acts = re.split(r"\s*/\s*|\s*／\s*", e.get("artist") or "")
    if len([a for a in acts if a.strip()]) >= 3:
        out.append("対バン")
    if re.search(r"ツアー|tour", text, re.I):
        out.append("ツアー")
    return out


def classify(e):
    """e に cat（音楽／それ以外）、genres、other_type、tags を付ける。"""
    ot = other_type(e)
    if ot:
        e["cat"] = "それ以外"
        e["other_type"] = ot
        e["genres"] = []
        e["tags"] = []
    else:
        e["cat"] = "音楽"
        e["genres"] = music_genres(e)
        e["tags"] = [t for t in forms(e) if not (t == "ツアー" and "クラシック" in e["genres"])]
    return e
