"""情報源ごとの取得処理。

各関数は event() の list を返す。サイトの作りが変わって何も取れないときは
例外を投げずに空を返すことがあるので、件数は build.py 側で監視する。
"""
import json
import os
import re
from datetime import date, datetime

from bs4 import BeautifulSoup

from common import (event, fetch, infer_year, match_venue, months_ahead, norm,
                    open_start, pick_img)
from venues import VENUES

V = {v["id"]: v for v in VENUES}
MONTHS = 6  # 何か月先まで取るか


def soup(s):
    return BeautifulSoup(s, "lxml")


# ---------------------------------------------------------------- 会場公式
def zepp():
    out = []
    for y, m in months_ahead(MONTHS):
        s = soup(fetch(f"https://www.zepp.co.jp/hall/fukuoka/schedule/?_y={y}&_m={m}"))
        for a in s.select("a.sch-content"):
            yy = a.select_one(".sch-content-date__year")
            md = a.select_one(".sch-content-date__month")
            if not (yy and md):
                continue
            mo, d = md.get_text(strip=True).split(".")
            perf = a.select_one(".sch-content-text__performer")
            ttl = a.select_one(".sch-content-text__ttl")
            o = a.select_one(".sch-content-text-date__open")
            st = a.select_one(".sch-content-text-date__start")
            desc = a.select_one(".sch-content-text__desc")
            price = None
            if desc:
                pt = norm(desc.get_text(" ", strip=True))
                mm = re.search(r"\[PRICE\](.*?)(\[お問合せ\]|$)", pt)
                price = mm.group(1).strip() if mm else None
            contact = a.select_one(".sch-content-contact")
            out.append(event(
                "Zepp Fukuoka 公式", date(int(yy.get_text()), int(mo), int(d)),
                ttl.get_text(strip=True) if ttl else perf.get_text(strip=True),
                venue=V["zepp-fukuoka"], artist=perf.get_text(strip=True) if perf else None,
                open_=o.get_text(strip=True) if o else None, start=st.get_text(strip=True) if st else None,
                price=price, status="SOLD OUT" if price and "SOLD OUT" in price else None,
                url=a.get("href"), image=pick_img(a.select_one("img"), "https://www.zepp.co.jp/"),
                contact=contact.get_text(" ", strip=True).replace("[お問合せ]", "") if contact else None))
    return out


def _drum(cgi, venue_id, label):
    out = []
    for y, m in months_ahead(MONTHS):
        url = f"https://www.live-drum.com/{cgi}"
        s = soup(fetch(url, data={"action": "move", "year": y, "month": m}, encoding="cp932"))
        for a in s.find_all("a", attrs={"name": re.compile(r"^\d+$")}):
            tbl = a.find_next("table")
            if not tbl:
                continue
            head = tbl.find("b")
            if not head:
                continue
            dm = re.search(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", head.get_text())
            if not dm:
                continue
            # 見出しセル：「■日付」の後ろに アーティスト<br>タイトル
            cell = head.find_parent("td")
            lines = [norm(x) for x in cell.get_text("\n").split("\n")]
            lines = [x for x in lines if x and "■" not in x and not re.search(r"\d{4}年", x)]
            artist = lines[0] if lines else ""
            title = lines[1] if len(lines) > 1 else artist
            body_td = cell.find_parent("tr").find_next_sibling("tr")
            body = body_td.get_text("\n") if body_td else ""
            o, st = open_start(body)
            pm = re.search(r"(前売[^\n]*)", body)
            inq = re.search(r"問\)\s*\n?\s*([^\n]+)", body)
            out.append(event(
                label, date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))), title,
                venue=V[venue_id], artist=artist, open_=o, start=st,
                price=norm(pm.group(1)) if pm else None,
                url=f"{url}#{a['name']}", contact=inq.group(1) if inq else None))
    return out


def drum_logos():
    return _drum("sche_logos.cgi", "drum-logos", "DRUM LOGOS 公式")


def drum_be1():
    return _drum("sche_b1.cgi", "drum-be1", "DRUM Be-1 公式")


def drum_son():
    return _drum("sche_son.cgi", "drum-son", "DRUM SON 公式")


def beat_station():
    """公式が配っている iCal（カレンダー購読用）＋トップページの開場・開演時刻。"""
    ics = fetch("https://beats.stars.ne.jp/?ical=1&eventDisplay=list")
    times = {}
    top = soup(fetch("https://beats.stars.ne.jp/"))
    for art in top.select("article.tribe_events"):
        y, m, d = (art.select_one(f".date-{c}") for c in "ymd")
        a = art.select_one(".entry-title a")
        if not (y and m and d and a):
            continue
        k = (f"{y.get_text(strip=True)}-{int(m.get_text(strip=True).rstrip('/')):02d}-{int(d.get_text(strip=True)):02d}", a["href"].rstrip("/"))
        info = {norm(b.dt.get_text()): norm(b.dd.get_text(" ")) for b in art.select(".bundle") if b.dt and b.dd}
        os_ = info.get("OPEN / START", "")
        mm = re.match(r"([\d:]+)\s*/\s*([\d:]+)", os_)
        times[k] = (mm.group(1) if mm else None, mm.group(2) if mm else None, info.get("ADV / DOOR"),
                    pick_img(art.select_one("img")))
    out = []
    unfolded = re.sub(r"\r?\n[ \t]", "", ics)
    for blk in unfolded.split("BEGIN:VEVENT")[1:]:
        f = {}
        for line in blk.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                f[k.split(";")[0]] = v.replace("\\,", ",").replace("\\n", "\n").strip()
        ds = f.get("DTSTART", "")[:8]
        if len(ds) != 8:
            continue
        d = date(int(ds[:4]), int(ds[4:6]), int(ds[6:8]))
        title = norm(f.get("SUMMARY", ""))
        o, st, price, img = times.get((d.isoformat(), (f.get("URL") or "").rstrip("/")), (None, None, None, None))
        out.append(event("BEAT STATION 公式", d, title, venue=V["beat-station"],
                         open_=o, start=st, price=price, url=f.get("URL"),
                         image=img or (f.get("ATTACH") if (f.get("ATTACH") or "").startswith("https://") else None)))
    return out


def _queblick_style(base, venue_id, label):
    """Queblick と OP's は同じ作りのサイト（/schedule/YYYY/MM/）。"""
    out = []
    seen = set()
    for y, m in months_ahead(MONTHS):
        url = f"{base}/schedule/{y}/{m:02d}/"
        try:
            s = soup(fetch(url))
        except Exception:  # noqa: BLE001  まだ公開されていない月は404になる
            continue
        for a in s.select("a[href*='/schedule/']"):
            dt = a.select_one(".event-date .date-text")
            ttl = a.select_one(".event-title .Bcont")
            if not (dt and ttl) or a["href"] in seen:
                continue
            seen.add(a["href"])
            mo, d = [int(x) for x in dt.get_text(strip=True).split("/")]
            fields = {}
            for dl in a.select("dl.Bbox"):
                t, c = dl.select_one(".Bttl"), dl.select_one(".Bcont")
                if t and c:
                    fields[norm(t.get_text()).rstrip(":")] = norm(c.get_text(" "))
            price = " / ".join(f"{k} {fields[k]}" for k in ("ADV", "DOOR") if k in fields) or None
            out.append(event(label, date(y if mo >= m else y + 1, mo, d), ttl.get_text(strip=True),
                             venue=V[venue_id], artist=fields.get("ACT"),
                             open_=fields.get("OPEN"), start=fields.get("START"),
                             price=price, url=a["href"], image=pick_img(a.select_one("img"), base)))
    return out


def queblick():
    return _queblick_style("https://queblick.com", "queblick", "Queblick 公式")


def ops():
    return _queblick_style("https://op-s.info", "ops", "OP's 公式")


def _ics_events(ics):
    """iCal を {項目: 値} の list に。"""
    out = []
    unfolded = re.sub(r"\r?\n[ \t]", "", ics)
    for blk in unfolded.split("BEGIN:VEVENT")[1:]:
        f = {}
        for line in blk.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                f[k.split(";")[0]] = v.replace("\\,", ",").replace("\\n", "\n").replace("\\;", ";").strip()
        ds = f.get("DTSTART", "")[:8]
        if len(ds) == 8 and ds.isdigit():
            f["_date"] = date(int(ds[:4]), int(ds[4:6]), int(ds[6:8]))
            out.append(f)
    return out


def kieth_flack():
    """公式が配っている iCal。ジャンルは月表示ページの記事タグ（tag-house など）から。"""
    tags = {}
    for y, m in months_ahead(4):
        try:
            s = soup(fetch(f"https://kiethflack.net/schedule/month/{y}-{m:02d}/"))
        except Exception:  # noqa: BLE001  タグが取れなくても公演は載せる
            continue
        for art in s.select("article[data-event-id]"):
            a = art.select_one("a[href*='/schedule/']")
            if a:
                t = [c[4:].replace("-", " ") for c in art.get("class", []) if c.startswith("tag-")]
                tags.setdefault(a["href"].rstrip("/"), set()).update(t)
    out = []
    for f in _ics_events(fetch("https://kiethflack.net/schedule/?ical=1&eventDisplay=list")):
        desc = f.get("DESCRIPTION", "")
        o, st = open_start(desc)
        pm = re.search(r"((?:ADV|DOOR|前売|当日)[^\n]{0,60})", desc, re.I)
        out.append(event("Kieth Flack 公式", f["_date"], f.get("SUMMARY", ""), venue=V["keith-flack"],
                         open_=o, start=st, price=pm.group(1) if pm else None, url=f.get("URL"),
                         image=f.get("ATTACH") if (f.get("ATTACH") or "").startswith("https://") else None)
                   | {"_text": desc[:600],
                      "src_genre": " / ".join(sorted(tags.get((f.get("URL") or "").rstrip("/"), ()))) or None})
    return out


def voodoo():
    out = []
    for y, m in months_ahead(MONTHS):
        url = f"https://voodoolounge.jp/{y}{m:02d}.html"
        try:
            s = soup(fetch(url))
        except Exception:  # noqa: BLE001
            continue
        for day in s.select("div.days"):
            dm = re.match(r"(\d{1,2})/(\d{1,2})", norm(day.select_one(".date3").get_text()) if day.select_one(".date3") else "")
            if not dm:
                continue
            f = {}
            for c in day.select(".cat"):
                d_ = c.find_next_sibling(class_="desc")
                if d_:
                    f[norm(c.get_text()).upper()] = d_.get_text("\n")
            title = norm(f.get("TITLE", ""))
            if not title:
                continue
            mo, d = int(dm.group(1)), int(dm.group(2))
            o, st = open_start("OPEN / START " + norm(f.get("OPEN / START", "")))
            cast = [norm(x) for x in re.split(r"\n|/", f.get("CAST", "")) if norm(x) and not norm(x).startswith("【")]
            out.append(event("Voodoo Lounge 公式", date(y if mo >= m else y + 1, mo, d), title,
                             venue=V["voodoo"], artist=" / ".join(cast)[:200] or None, open_=o, start=st,
                             price=norm(f.get("ADV / DOOR", "")) or None, url=url,
                             image=pick_img(day.select_one(".boxleft img"), url))
                       | {"_text": norm(f.get("CAST", "") + " " + f.get("INFO", ""))[:600]})
    return out


def gates7():
    """店のスケジュール（Shift_JIS）。日付の横にジャンル（POPS/ROCK など）が書いてある。"""
    out = []
    for y, m in months_ahead(MONTHS):
        url = f"https://www.gates7.com/schedule/index2.php?nen={y}&tuki={m}"
        s = soup(fetch(url, encoding="cp932"))
        mon = s.select_one("#mon")
        if mon and not re.search(rf"{y}\.\s*{m}\b", norm(mon.get_text())):
            continue  # まだ公開されていない月
        for sm in s.select("font#schem"):
            dm = re.match(r"(\d{1,2})日", norm(sm.get_text()))
            row = sm.find_parent("tr")
            if not (dm and row):
                continue
            g = row.select_one("font#sche")
            anchor = row.select_one("a[name]")
            body = row.find_next_sibling("tr")
            body = body.find_next_sibling("tr") if body else None
            tds = body.find_all("td", recursive=False) if body else []
            if len(tds) < 2:
                continue
            divs = tds[1].find_all("div", recursive=False)
            head = next((d_ for d_ in divs if d_.get("id") == "head"), None)
            artist = norm(head.get_text(" ")) if head else None
            before = []
            for d_ in divs:
                if d_ is head:
                    break
                if d_.get("id") == "typemb" and norm(d_.get_text()):
                    before.append(norm(d_.get_text(" ")))
            title = before[0] if before else artist
            if not title:
                continue
            info = "\n".join(d_.get_text("\n") for d_ in divs if d_.get("id") == "typemb")
            o, st = open_start(info)
            pm = re.search(r"(前売[^\n【]*)", info)
            inq = re.search(r"問合せ\s*([^\n]+)", info)
            status = "中止" if "中止" in info else ("SOLD OUT" if re.search(r"sold\s*out|完売", info, re.I) else None)
            out.append(event("Gate's7 公式", date(y, m, int(dm.group(1))), title, venue=V["gates7"],
                             artist=artist, open_=o, start=st, price=norm(pm.group(1)) if pm else None,
                             status=status, url=url + (f"#{anchor['name']}" if anchor else ""),
                             contact=norm(inq.group(1)) if inq else None,
                             image=pick_img(tds[0].select_one("img"), url))
                       | {"src_genre": norm(g.get_text()) if g else None,
                          "_text": norm(tds[1].get_text(" "))[:600]})
    return out


def utero():
    out = []
    seen = set()
    for page in range(1, 6):
        url = "https://utero.jp/category/event/" + (f"page/{page}/" if page > 1 else "")
        try:
            s = soup(fetch(url))
        except Exception:  # noqa: BLE001
            break
        arts = s.select("article")
        if not arts:
            break
        future = 0
        for art in arts:
            h1 = art.select_one("h1")
            a = art.select_one("h2.entry-title a")
            dm = re.search(r"(\d{4})\s*(\d{1,2})/(\d{1,2})", norm(h1.get_text()) if h1 else "")
            if not (a and dm) or a["href"] in seen:
                continue
            seen.add(a["href"])
            d = date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3)))
            if d >= date.today():
                future += 1
            body = art.select_one(".entry-content")
            text = body.get_text("\n") if body else ""
            mm = re.search(r"OPEN\s*/\s*START\s*\n+\s*([\d:]+)\s*/\s*([\d:]+)", text, re.I)
            o, st = (mm.group(1), mm.group(2)) if mm else open_start(text)
            cm = re.search(r"CAST\s*\n+([^\n]+)", text)
            pm = re.search(r"ADV\s*/\s*DOOR\s*\n+\s*([^\n]+)", text, re.I)
            out.append(event("UTERO 公式", d, a.get_text(strip=True), venue=V["utero"],
                             artist=norm(cm.group(1)) if cm else None, open_=o, start=st,
                             price=norm(pm.group(1)) if pm else None, url=a["href"],
                             image=pick_img(art.select_one(".post-thumbnail img")))
                       | {"_text": norm(text)[:600]})
        if future == 0:
            break
    return out


def livlabo():
    s = soup(fetch("https://livlabo.com/live/"))
    out = []
    for a in s.select("a.live-list"):
        day = a.select_one(".live-list__detail__day")
        dm = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", day.get_text() if day else "")
        ttl = a.select_one(".live-list__title")
        if not (dm and ttl):
            continue
        tm = a.select_one(".live-list__detail__time")
        mm = re.match(r"\s*(\d{1,2}:\d{2})\s*/\s*(\d{1,2}:\d{2})", tm.get_text() if tm else "")
        cap = a.select_one(".caption")
        cap_t = cap.get_text("\n") if cap else ""
        cm = re.search(r"出演[：:]\s*\n*([^\n]+)", cap_t)
        pm = re.search(r"(前売[^\n]*)", cap_t)
        out.append(event("LIV LABO 公式", date(int(dm.group(1)), int(dm.group(2)), int(dm.group(3))),
                         ttl.get_text(strip=True), venue=V["liv-labo"],
                         artist=norm(cm.group(1)) if cm else None,
                         open_=mm.group(1) if mm else None, start=mm.group(2) if mm else None,
                         price=norm(pm.group(1)) if pm else None, url=a["href"],
                         image=pick_img(a.select_one(".live-list__image img")))
                   | {"_text": norm(cap_t)[:600]})
    return out


def kokura_fuse():
    out = []
    for y, m in months_ahead(MONTHS):
        url = f"https://kokurafuse.com/monthly/?d={y}-{m:02d}-01"
        s = soup(fetch(url))
        for it in s.select("article.schedule-item"):
            t = it.select_one("time.event__date")
            h2 = it.select_one(".event__title")
            if not (t and h2 and t.get("datetime")):
                continue
            d = datetime.strptime(t["datetime"][:10], "%Y-%m-%d").date()
            if (d.year, d.month) != (y, m):
                continue
            tm = it.select_one(".event__time dd")
            pr = it.select_one(".event__price dd")
            cast = it.select_one(".event__cast dd")
            a = it.select_one(".event__cta a[href]")
            o, st = open_start(tm.get_text() if tm else "")
            out.append(event("小倉FUSE 公式", d, h2.get_text(" ", strip=True), venue=V["kokura-fuse"],
                             artist=norm(cast.get_text(" ")) if cast else None, open_=o, start=st,
                             price=norm(pr.get_text(" ")) if pr else None, url=a["href"] if a else url,
                             image=pick_img(it.select_one(".event__flyer img"))))
    return out


def unitedlab():
    """告知ページ（LIVE と書かれたものだけ）。時刻は載っていない。"""
    s = soup(fetch("https://unitedlab.live/events-news/"))
    out = []
    for card in s.select(".card__body"):
        labels = [norm(x.get_text()).upper() for x in card.select(".badge")]
        t = card.select_one("time[datetime]")
        h3 = card.select_one("h3")
        a = card.select_one("a[href]")
        if "LIVE" not in labels or not (t and h3):
            continue
        title = re.sub(r"\s*(開催決定|開催)$", "", norm(h3.get_text()))
        ex = card.select_one(".card__excerpt")
        inner = card.find_parent(class_="card__inner") or card.parent
        out.append(event("UNITEDLAB 公式", datetime.strptime(t["datetime"][:10], "%Y-%m-%d").date(), title,
                         venue=V["unitedlab"],
                         url=("https://unitedlab.live" + a["href"]) if a and a["href"].startswith("/") else (a["href"] if a else None),
                         image=pick_img(inner.select_one(".card__visual img"), "https://unitedlab.live/"))
                   | {"_text": norm(ex.get_text()) if ex else ""})
    return out


def himitsu():
    s = soup(fetch("https://live-himitsu.com/"))
    out = []
    for post in s.select("div.post"):
        h2 = post.select_one("h2.post-title")
        if not h2:
            continue
        m = re.search(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", h2.get_text())
        if not m:
            continue
        body = post.select_one(".post-content-content")
        if not body:
            continue
        lines = [norm(x) for x in body.get_text("\n").split("\n") if norm(x)]
        if not lines:
            continue
        title = lines[0]
        text = "\n".join(lines)
        o, st = open_start(text)
        pm = re.search(r"((?:料金|前売|予約|ticket|チャージ)[^\n]*)", text, re.I)
        link = post.select_one("a[href*='livepocket'], a[href*='eplus'], a[href*='l-tike'], a[href*='pia.jp']")
        out.append(event("LIVE HOUSE 秘密 公式", date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                         title, venue=V["himitsu"], open_=o, start=st,
                         price=pm.group(1) if pm else None, url="https://live-himitsu.com/",
                         image=pick_img(post.select_one("img")),
                         ticket_links=[{"label": "チケット", "url": link["href"]}] if link else []))
    return out


def civic_hall():
    out = []
    for page in range(1, 12):
        url = "https://www.fukuoka-civic-hall.jp/event/" + (f"?paged={page}" if page > 1 else "")
        s = soup(fetch(url))
        items = s.select("div.event-excerpt")
        if not items:
            break
        for it in items:
            h2 = it.select_one("h2 a")
            info = {norm(dl.dt.get_text()): norm(dl.dd.get_text(" ")) for dl in it.select("dl") if dl.dt and dl.dd}
            when = info.get("開催日時", "")
            m = re.search(r"(?:(\d{4})年)?\s*(\d{1,2})月(\d{1,2})日", when)
            if not (h2 and m):
                continue
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m.group(1) else infer_year(int(m.group(2)), int(m.group(3)))
            cat = it.select_one(".category")
            o, st = open_start(when)
            th = it.find_previous_sibling(class_="event-thumbnail")
            out.append(event("福岡市民ホール 公式", d, h2.get_text(strip=True), venue=V["civic-hall"],
                             venue_raw=info.get("開催場所"), open_=o, start=st, url=h2["href"],
                             image=pick_img(th.select_one("img") if th else None))
                       | {"genre": norm(cat.get_text()) if cat else None})
        if not s.select_one(f"a[href*='paged={page + 1}']"):
            break
    return out


def sunpalace():
    out = []
    for y, m in months_ahead(MONTHS):
        s = soup(fetch(f"https://www.f-sunpalace.com/hall/?ym={y}-{m:02d}"))
        cur = s.select_one(".thisMonth")
        if cur and f"{y}年" not in cur.get_text():
            continue
        for li in s.select("ul.schedule_table > li"):
            dd = li.select_one(".date .en")
            name = li.select_one(".name")
            if not (dd and name and norm(name.get_text())):
                continue
            ven = li.select_one(".venue")
            o = li.select_one(".opening")
            st = li.select_one(".starting")
            contact = norm(ven.get_text(" ")) if ven else None
            a = ven.select_one("a") if ven else None
            out.append(event("福岡サンパレス 公式", date(y, m, int(dd.get_text())), name.get_text(" ", strip=True),
                             venue=V["sunpalace"], artist=name.get_text(" ", strip=True),
                             open_=open_start("開場" + o.get_text())[0] if o else None,
                             start=open_start("開演" + st.get_text())[1] if st else None,
                             url="https://www.f-sunpalace.com/hall/#schedule",
                             contact=contact)
                       | ({"promoter_url": a["href"]} if a else {}))
    return out


def acros():
    out = []
    for page in range(1, 16):
        s = soup(fetch(f"https://www.acros.or.jp/events/?&page={page}"))
        lis = s.select("ul#event_list > li")
        if not lis:
            break
        for li in lis:
            a = li.select_one("a[href]")
            t = li.select_one("time")
            h2 = li.select_one("h2")
            labels = [norm(x.get_text()) for x in li.select(".label")]
            if not (a and t and h2):
                continue
            if "コンサート" not in labels or not any("ホール" in x for x in labels):
                continue
            tt = norm(t.get_text())
            if "～" in tt.split(")")[0] or "〜" in tt.split(")")[0]:
                continue  # 期間もの（展示など）は除外
            m = re.search(r"(\d{4})年(\d{1,2})月(\d{1,2})日", tt)
            if not m:
                continue
            hall = li.select_one(".small")
            out.append(event("アクロス福岡 公式", date(int(m.group(1)), int(m.group(2)), int(m.group(3))),
                             h2.get_text(" ", strip=True), venue=V["acros"],
                             venue_raw="アクロス福岡 " + norm(hall.get_text(" ")).split(" ")[-1] if hall else None,
                             start=re.search(r"\)\s*(\d{1,2}:\d{2})", tt) and re.search(r"\)\s*(\d{1,2}:\d{2})", tt).group(1),
                             url="https://www.acros.or.jp/events/" + a["href"].lstrip("./"),
                             image=pick_img(li.select_one("img"), "https://www.acros.or.jp/events/")))
        if not s.select_one(f"a[href='./?&page={page + 1}']"):
            break
    return out


# ---------------------------------------------------------------- 手で渡されるデータ
MANUAL = os.path.join(os.path.dirname(__file__), "..", "manual")


def rooms_manual():
    """ROOMS：公式サイトに自動ではつながらないので、運用側が渡すデータ（manual/rooms.json）を読む。

    1件の形：{"date": "2026-12-05", "title": "...", "artist": "...", "open": "18:30",
              "start": "19:00", "price": "...", "url": "公演詳細ページ", "image": "画像URL（任意）"}
    """
    with open(os.path.join(MANUAL, "rooms.json"), encoding="utf-8") as f:
        d = json.load(f)
    out = []
    for x in d.get("events", []):
        try:
            dt = datetime.strptime(str(x["date"])[:10], "%Y-%m-%d").date()
        except (KeyError, ValueError):
            continue
        title = x.get("title") or x.get("artist")
        if not title:
            continue
        url = x.get("url") if str(x.get("url") or "").startswith("https://www.saito-kikaku.co.jp/") else d.get("source_url")
        other = x.get("venue")  # ROOMS 以外の会場で斉藤企画が扱う公演（ethnico など）
        e = event("ROOMS 公式", dt, title, venue=None if other else V["rooms"],
                  venue_raw=other, area="福岡市" if other else None, artist=x.get("artist"),
                  open_=x.get("open"), start=x.get("start"), price=x.get("price"),
                  status=x.get("status"), url=url, image=x.get("image"))
        if other:
            e["venue_id"] = match_venue(other)["id"] if match_venue(other) else None
        if x.get("other_type"):
            e["force_other"] = x["other_type"]  # 渡された人が音楽以外と分かっているもの
        out.append(e)
    return out


# ---------------------------------------------------------------- プロモーター
FUKUOKA_PP = ("福岡", "北九州", "久留米")


def _bea_title(art):
    name = norm(re.sub(r"<br\s*/?>", " ", art.get("art") or ""))
    tour = norm(re.sub(r"<br\s*/?>", " ", art.get("tour") or ""))
    if tour and not tour.startswith(name.split(" ")[0]):
        return f"{name} {tour}"
    return tour or name


def bea():
    """BEA（九州のプロモーター）が自サイト表示用に置いている公演データ。"""
    data = json.loads(fetch("https://www.bea-net.com/js/artist.json").lstrip("﻿"))
    out = []
    for art in data:
        lives = art.get("liveinfo") or []
        if isinstance(lives, dict):
            lives = list(lives.values())
        for lv in lives:
            if not isinstance(lv, dict) or not lv.get("date"):
                continue
            pp = lv.get("pp") or ""
            v = match_venue(lv.get("place", ""))
            if not v and not any(p in pp for p in FUKUOKA_PP):
                continue
            if v is None and not any(p in pp for p in FUKUOKA_PP):
                continue
            try:
                d = datetime.strptime(lv["date"], "%Y-%m-%d").date()
            except ValueError:
                continue
            links = []
            for key_, label in (("lhow", "ローソンチケット"), ("phow", "チケットぴあ"), ("eplus", "イープラス")):
                m = re.search(r'href="([^"]+)"', lv.get(key_) or "")
                if m:
                    links.append({"label": label, "url": m.group(1)})
            status = None
            g = norm(re.sub(r"<[^>]+>", " ", lv.get("gene") or ""))
            if "SOLD OUT" in g.upper() and "発売中" not in g:
                status = "SOLD OUT"
            if "中止" in (lv.get("now") or "") + (lv.get("note") or ""):
                status = "中止"
            out.append(event(
                "BEA", d, _bea_title(art),
                venue=v, venue_raw=lv.get("place"), area=None if v else ("北九州市" if "北九州" in pp else "県内その他"),
                artist=norm(re.split(r"<br\s*/?>", art.get("art") or "")[0]), open_=lv.get("open") or None, start=lv.get("start") or None,
                price=norm(re.sub(r"<[^>]+>", " ", lv.get("price") or "")), status=status,
                url=f"https://www.bea-net.com/liveinformation/artist/{art['pid']}.html",
                ticket_links=links, contact="BEA",
                image=("https://www.bea-net.com/liveinformation/artist/images/" + art["main1_image"]) if art.get("main1_image") else None))
    return out


def kyodo_west():
    out = []
    today = date.today()
    for y, m in months_ahead(MONTHS + 1):
        s = soup(fetch(f"https://www.kyodo-west.co.jp/schedule.php?type=L&m={m}", encoding="cp932"))
        for dd in s.select("dd._big_image"):
            dt = dd.find_previous_sibling("dt")
            place = dd.select_one(".place")
            title = dd.select_one(".title")
            if not (dt and place and title):
                continue
            v = match_venue(place.get_text())
            if not v:
                continue  # 会場リストにない（＝県外など）は載せない
            day = int(re.match(r"\d+", dt.get_text(strip=True)).group())
            yy = y if (y, m) >= (today.year, today.month) else y + 1
            o, st = open_start(dd.select_one(".opening").get_text() if dd.select_one(".opening") else "")
            rel = norm(dd.select_one(".release").get_text(" ")) if dd.select_one(".release") else ""
            img = dd.select_one(".release img")
            if img and img.get("alt"):
                rel = (rel + " " + img["alt"]).strip()
            a = dd.select_one("a[href]")
            href = a["href"] if a and "artist_page" in a.get("href", "") else None
            status = "中止" if "中止" in rel else ("SOLD OUT" if "SOLD OUT" in rel.upper() else (rel or None))
            out.append(event("キョードー西日本", date(yy, m, day), title.get_text(strip=True),
                             venue=v, venue_raw=place.get_text(strip=True), artist=title.get_text(strip=True),
                             open_=o, start=st, status=status,
                             url=("https://www.kyodo-west.co.jp/" + href) if href else "https://www.kyodo-west.co.jp/schedule.php",
                             contact="キョードー西日本",
                             image=pick_img(dd.select_one("img[src*='images/artist']"), "https://www.kyodo-west.co.jp/")))
    return out


SOURCES = [
    # (id, 表示名, 関数, 種類)
    ("zepp", "Zepp Fukuoka 公式", zepp, "会場"),
    ("drum-logos", "DRUM LOGOS 公式", drum_logos, "会場"),
    ("drum-be1", "DRUM Be-1 公式", drum_be1, "会場"),
    ("drum-son", "DRUM SON 公式", drum_son, "会場"),
    ("beat-station", "BEAT STATION 公式", beat_station, "会場"),
    ("queblick", "Queblick 公式", queblick, "会場"),
    ("himitsu", "LIVE HOUSE 秘密 公式", himitsu, "会場"),
    ("ops", "OP's 公式", ops, "会場"),
    ("kieth-flack", "Kieth Flack 公式", kieth_flack, "会場"),
    ("voodoo", "Voodoo Lounge 公式", voodoo, "会場"),
    ("gates7", "Gate's7 公式", gates7, "会場"),
    ("utero", "UTERO 公式", utero, "会場"),
    ("livlabo", "LIV LABO 公式", livlabo, "会場"),
    ("kokura-fuse", "小倉FUSE 公式", kokura_fuse, "会場"),
    ("unitedlab", "UNITEDLAB 公式", unitedlab, "会場"),
    ("rooms", "ROOMS 公式（月1回の手動取り込み）", rooms_manual, "会場"),
    ("civic-hall", "福岡市民ホール 公式", civic_hall, "会場"),
    ("sunpalace", "福岡サンパレス 公式", sunpalace, "会場"),
    ("acros", "アクロス福岡 公式", acros, "会場"),
    ("bea", "BEA（プロモーター）", bea, "プロモーター"),
    ("kyodo-west", "キョードー西日本（プロモーター）", kyodo_west, "プロモーター"),
]
