import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scraper"))
from datetime import date
from common import open_start, infer_year, match_venue, key

def test_open_start():
    cases = {
        "12:00開演（11:00開場）": ("11:00", "12:00"),
        "11:30開場　12:00開演": ("11:30", "12:00"),
        "OPEN 16:15<br>START 17:00": ("16:15", "17:00"),
        "開場：15:00 / 開演：15:30": ("15:00", "15:30"),
        "OPEN / START 18:30 / 19:00": ("18:30", "19:00"),
        "open 18:00 / stat 18:30": ("18:00", "18:30"),
        "16:30open 17:00start": ("16:30", "17:00"),
        "開場17:00": ("17:00", None),
    }
    for t, want in cases.items():
        assert open_start(t) == want, t

def test_infer_year():
    assert infer_year(1, 10, today=date(2026, 11, 28)) == date(2027, 1, 10)
    assert infer_year(11, 20, today=date(2026, 11, 28)) == date(2026, 11, 20)

def test_match_venue():
    assert match_venue("マリンメッセ福岡A館")["id"] == "marinemesse-a"
    assert match_venue("福岡 LIVE HOUSE OP's")["id"] == "ops"
    assert match_venue("LIVE HOUSE OP’s")["id"] == "ops"
    assert match_venue("福岡DRUM LOGOS")["id"] == "drum-logos"
    assert match_venue("熊本B.9 V1") is None
    assert match_venue("大分・iichikoグランシアタ") is None
    assert match_venue("福岡サンパレス ホテル&ホール")["id"] == "sunpalace"

def test_key():
    assert key("SHE'S") == key("SHE’S")

def C(title, artist=None, **kw):
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scraper"))
    from classify import classify
    return classify({"title": title, "artist": artist, **kw})


def test_genres():
    assert "クラシック" in C("九州交響楽団 第444回定期演奏会")["genres"]
    assert "アイドル" in C("HKT48 15th Anniversary Live")["genres"]
    assert "対バン" in C("Mix Box", "A / B / C")["tags"]
    assert "ツアー" in C("SHE'S 15th Anniversary Tour", "SHE'S")["tags"]
    assert C("LiSA", "LiSA")["genres"] == []  # 分からないものには付けない
    assert "ポップス" in C("The CABADY 2026", src_genre="POPS")["genres"]
    assert "クラブ・ダンス" in C("noel", src_genre="deep house / house")["genres"]
    assert "実験・音響" in C("night", _text="即興演奏とノイズ、ドローンの夜")["genres"]
    assert "ロック" not in C("北筑後ブロック大会")["genres"]
    assert C("ライブハウス秘密 10周年")["genres"] == []  # 「ライブハウス」はハウス音楽ではない
    assert "レゲエ・ワールド" not in C("WORLD TOUR 2027")["genres"]
    assert C("DEZERT LIVE HOUSE TOUR 2026", "DEZERT")["genres"] == []
    assert C("Sundae May Club ツアー", "Sundae May Club")["genres"] == []
    assert "ブルース・ソウル" not in C("生誕祭", _text="ファンクラブ先行あり")["genres"]
    assert C("神楽SCOPE BAND SET ONE MAN TOUR")["cat"] == "音楽"


def test_other():
    assert C("第47回 新春爆笑寄席", genre="古典・伝統")["other_type"] == "落語・演芸"
    assert C("ミュージカル『ミス・サイゴン』", genre="演劇")["other_type"] == "ミュージカル"
    assert C("キングオブコント2026 LIVE", genre="演劇")["other_type"] == "お笑い"
    assert C("PARCO PRODUCE 2026『ずらかるやつら』", genre="演劇")["other_type"] == "演劇"
    assert C("〜be happy Halloween〜", src_genre="BELLY DANCE")["other_type"] == "ダンス・バレエ"
    assert C("立川志の輔 独演会")["cat"] == "それ以外"
    assert C("綾小路きみまろ 爆笑スーパーライブ2026", "綾小路きみまろ")["other_type"] == "お笑い"
    assert C("岡幸二郎 ベスト・オブ・ミュージカル with 九州交響楽団", genre="音楽")["other_type"] == "ミュージカル"
    assert C("笑福亭鶴瓶", "笑福亭鶴瓶")["other_type"] == "落語・演芸"
    assert C("第47回 中央区市民文化祭 音楽と演芸のつどい", genre="音楽")["cat"] == "音楽"
    assert C("福岡歴史観光市民大学「能楽と福岡城」", genre="講座・セミナー")["other_type"] == "講演・トーク"
    assert C("コントラバス・リサイタル")["cat"] == "音楽"
    assert C("バレエ音楽コンサート")["cat"] == "音楽"
    assert C("九州交響楽団", genre="音楽")["cat"] == "音楽"
