"""取得・正規化の共通処理。"""
import html
import re
import time
import unicodedata
import urllib.parse
import urllib.request
from datetime import date

from venues import VENUES

UA = "fukuoka-live-info/0.1 (personal event listing; low frequency)"
DELAY_SEC = 2.0  # 同じサイトへの連続アクセスの間隔
_last_access = {}


class FetchError(Exception):
    pass


def fetch_bytes(url, retries=2, timeout=30, max_bytes=8_000_000):
    """画像など、文字にしないで取る。間隔のルールは fetch() と同じ。"""
    url = urllib.parse.quote(url, safe=":/?&=%#~+,;@!$'()*")  # 日本語のファイル名もそのまま取れるように
    host = urllib.parse.urlparse(url).netloc
    last = None
    for attempt in range(retries):
        wait = DELAY_SEC - (time.time() - _last_access.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_access[host] = time.time()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(max_bytes + 1)[:max_bytes]
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (attempt + 1))
    raise FetchError(f"{url}: {last}")


def fetch(url, data=None, encoding=None, retries=3, timeout=30):
    """1件取得。同じホストへは DELAY_SEC 以上あけ、失敗は3回まで聞き直す。"""
    host = urllib.parse.urlparse(url).netloc
    body = urllib.parse.urlencode(data).encode() if data else None
    last = None
    for attempt in range(retries):
        wait = DELAY_SEC - (time.time() - _last_access.get(host, 0))
        if wait > 0:
            time.sleep(wait)
        _last_access[host] = time.time()
        try:
            req = urllib.request.Request(url, data=body, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                enc = encoding or r.headers.get_content_charset() or "utf-8"
                return raw.decode(enc, "replace")
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (attempt + 1))
    raise FetchError(f"{url}: {last}")


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = html.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def key(s):
    """比較用：記号と空白を除いて小文字に。"""
    s = norm(s).lower().replace("’", "'")
    return re.sub(r"[\s\-‐―–—・/／「」『』\"'“”()（）\[\]【】!！?？:：.,、。~〜]+", "", s)


def match_venue(place):
    """会場名の文字列を会場リストに当てはめる。なければ None。"""
    p = norm(place).lower().replace("’", "'")
    for v in VENUES:
        for a in v["aliases"]:
            if a.lower() in p:
                return v
    return None


TIME_RE = re.compile(r"(\d{1,2})[:：](\d{2})")


def hhmm(s):
    m = TIME_RE.search(norm(s or ""))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else None


def open_start(text):
    """「OPEN 17:00 / START 17:30」「17:00開場 17:30開演」などから (open, start)。"""
    t = norm(text)
    m = re.search(r"open\s*/\s*start\D{0,4}(\d{1,2}[:：]\d{2})\s*/\s*(\d{1,2}[:：]\d{2})", t, re.I)
    if m:
        return hhmm(m.group(1)), hhmm(m.group(2))
    o = s = None
    # 「16:30open 17:00start」のように時刻の直後にラベルが付く書き方
    if re.search(r"\d{1,2}[:：]\d{2}(?:open|start)", t, re.I):
        t = re.sub(r"(\d{1,2}[:：]\d{2})\s*open", r"\1開場", t, flags=re.I)
        t = re.sub(r"(\d{1,2}[:：]\d{2})\s*start", r"\1開演", t, flags=re.I)
    # 日本式「17:00開場」を先に、英語式「OPEN 17:00」「開場：17:00」を後に見る
    m = re.search(r"(\d{1,2}[:：]\d{2})\s*開場", t)
    if m:
        o = hhmm(m.group(1))
    m = re.search(r"(\d{1,2}[:：]\d{2})\s*開演", t)
    if m:
        s = hhmm(m.group(1))
    if not o:
        m = re.search(r"(?:open|開場)[\s:：]*(\d{1,2}[:：]\d{2})", t, re.I)
        o = hhmm(m.group(1)) if m else None
    if not s:
        m = re.search(r"(?:start|stat|開演)[\s:：]*(\d{1,2}[:：]\d{2})", t, re.I)
        s = hhmm(m.group(1)) if m else None
    return o, s


def infer_year(month, day, today=None):
    """年が書かれていない「11月29日」を、今日に近い未来の日付として解釈する。"""
    today = today or date.today()
    y = today.year
    d = date(y, month, day)
    if (today - d).days > 120:  # 4か月以上前なら来年の公演
        d = date(y + 1, month, day)
    return d


def months_ahead(n, today=None):
    today = today or date.today()
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append((y, m))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return out


def pick_img(img, base=None, min_w=150):
    """<img> から、公式ページが実際に使っている画像のうち小さめのものの URL を選ぶ。"""
    if img is None:
        return None
    best = None
    for part in (img.get("srcset") or "").split(","):
        bits = part.strip().split()
        if len(bits) == 2 and bits[1].endswith("w") and bits[1][:-1].isdigit():
            w = int(bits[1][:-1])
            if w >= min_w and (best is None or w < best[0]):
                best = (w, bits[0])
    src = best[1] if best else (img.get("data-src") or img.get("src"))
    if not src or src.startswith("data:") or re.search(r"(no_?image|noimage|dummy|spacer|speace|blank|icon_|logo)", src, re.I):
        return None
    src = urllib.parse.urljoin(base or "", src)
    return src if src.startswith("https://") or src.startswith("http://") else None


def event(source, date_, title, venue=None, venue_raw=None, artist=None, open_=None, start=None,
          price=None, status=None, url=None, ticket_links=None, contact=None, area=None, image=None):
    """1公演のデータを作る。venue が会場リストにないときは venue_raw と area で持つ。"""
    return {
        "date": date_.isoformat() if hasattr(date_, "isoformat") else date_,
        "title": norm(title),
        "artist": norm(artist) if artist else None,
        "venue_id": venue["id"] if venue else None,
        "venue_raw": norm(venue_raw) if venue_raw else (venue["name"] if venue else None),
        "area": venue["area"] if venue else area,
        "open": open_,
        "start": start,
        "price": norm(price)[:200] if price else None,
        "status": status,
        "url": url,
        "ticket_links": ticket_links or [],
        "contact": norm(contact) if contact else None,
        "sources": [source],
        "image": image,
    }
