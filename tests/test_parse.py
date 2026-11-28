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

def test_genres():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scraper"))
    from build import genres
    assert "クラシック" in genres({"title": "九州交響楽団 第444回定期演奏会", "artist": None})
    assert "アイドル" in genres({"title": "HKT48 15th Anniversary Live", "artist": None})
    assert "対バン" in genres({"title": "Mix Box", "artist": "A / B / C"})
    assert "ツアー" in genres({"title": "SHE'S 15th Anniversary Tour", "artist": "SHE'S"})
    assert genres({"title": "LiSA", "artist": "LiSA"}) == []
