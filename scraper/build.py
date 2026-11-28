"""全情報源を巡回して docs/data/events.json を作る。

使い方: python3 scraper/build.py [--only zepp,bea]
- 情報源ごとの結果は state/raw/<id>.json に残す。
- ある情報源が失敗した（または急に0件になった）ときは、前回の結果をそのまま使い、
  status に「前回分を表示中」と記録する。
"""
import argparse
import json
import os
import re
import sys
import time
import traceback
from datetime import date, datetime, timedelta, timezone

sys.path.insert(0, os.path.dirname(__file__))
from common import key, norm  # noqa: E402
from sources import SOURCES  # noqa: E402
from venues import AREAS, VENUES  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "docs", "data")
RAW = os.path.join(ROOT, "state", "raw")
JST = timezone(timedelta(hours=9))

# 公演ではないもの（貸切・工事など）
NOT_EVENT = re.compile(r"^(private|貸切|非公開|休館|休業)$|館内改修|改修工事|保守点検|出展者募集|作家募集", re.I)
# ライブ・コンサート以外の催し（タイトルで判断できるものだけ）
NOT_MUSIC = re.compile(r"落語|寄席|講演会|講座|セミナー|説明会|試験|入学式|卒業式|式典|展示会|物産展")
PRIORITY = {"会場": 0, "プロモーター": 1}


def load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def run_sources(only=None):
    os.makedirs(RAW, exist_ok=True)
    status = []
    events = []
    for sid, name, fn, kind in SOURCES:
        raw_path = os.path.join(RAW, f"{sid}.json")
        prev = load(raw_path, None)
        st = {"id": sid, "name": name, "kind": kind}
        if only and sid not in only:
            evs = prev["events"] if prev else []
            st.update(ok=prev.get("ok", False) if prev else False, count=len(evs),
                      fetched_at=prev.get("fetched_at") if prev else None, note="今回は未実行（前回分）")
        else:
            t0 = time.time()
            try:
                evs = fn()
                prev_n = len(prev["events"]) if prev else 0
                if len(evs) == 0 and prev_n >= 5:
                    raise RuntimeError(f"0件になった（前回 {prev_n} 件）。サイトの作りが変わった可能性")
                now = datetime.now(JST).isoformat(timespec="seconds")
                with open(raw_path, "w", encoding="utf-8") as f:
                    json.dump({"ok": True, "fetched_at": now, "events": evs}, f, ensure_ascii=False)
                st.update(ok=True, count=len(evs), fetched_at=now, seconds=round(time.time() - t0))
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                evs = prev["events"] if prev else []
                st.update(ok=False, count=len(evs), fetched_at=prev.get("fetched_at") if prev else None,
                          error=str(e)[:300], note="取得に失敗。前回分を表示中" if prev else "取得に失敗")
        print(f"{'OK ' if st['ok'] else 'NG '} {sid:14s} {st['count']:4d}件 {st.get('error', '')}", flush=True)
        for e in evs:
            e["_kind"] = kind
        events += evs
        status.append(st)
    return events, status


GENRES = [
    ("クラシック", re.compile(r"交響楽団|オーケストラ|フィルハーモニー|管弦楽|リサイタル|室内楽|吹奏楽|合唱|オペラ|箏|尺八|弦楽|カルテット|ピアノ.{0,6}(コンサート|演奏会)|定期演奏会", re.I)),
    ("ジャズ", re.compile(r"ジャズ|jazz", re.I)),
    ("アイドル", re.compile(r"アイドル|idol|HKT48|AKB48|SKE48|NMB48|STU48|坂46|ハロー!プロジェクト|Hello! Project", re.I)),
    ("ミュージカル", re.compile(r"ミュージカル|musical", re.I)),
    ("クリスマス", re.compile(r"クリスマス|christmas|x'?mas", re.I)),
]


def genres(e):
    """公演名・出演者から分かる範囲のジャンル札。分からなければ付けない。"""
    text = f"{e.get('title') or ''} {e.get('artist') or ''}"
    out = [name for name, rx in GENRES if rx.search(text)]
    acts = re.split(r"\s*/\s*|\s*／\s*", e.get("artist") or "")
    if len([a for a in acts if a.strip()]) >= 3:
        out.append("対バン")
    if re.search(r"ツアー|tour", text, re.I) and "クラシック" not in out:
        out.append("ツアー")
    return out


def keep(e, today):
    if e["date"] < today:
        return False
    t = norm(e["title"])
    if NOT_EVENT.search(t):
        return False
    if e.get("genre") and e["genre"] != "音楽":
        return False
    if NOT_MUSIC.search(t):
        return False
    return True


def venue_key(e):
    return e["venue_id"] or ("x-" + key(e["venue_raw"] or ""))


def same(a, b):
    ka = key(a["artist"] or a["title"])
    kb = key(b["artist"] or b["title"])
    fa = key((a["title"] or "") + (a["artist"] or ""))
    fb = key((b["title"] or "") + (b["artist"] or ""))
    if len(ka) >= 2 and ka in fb:
        return True
    if len(kb) >= 2 and kb in fa:
        return True
    return False


def merge(events):
    groups = {}
    for e in sorted(events, key=lambda x: PRIORITY.get(x["_kind"], 9)):
        g = groups.setdefault((e["date"], venue_key(e)), [])
        cands = [m for m in g if same(m, e) and e["sources"][0] not in m["sources"]]
        exact = [m for m in cands if m["start"] and m["start"] == e["start"]]
        for m in (exact or cands)[:1]:
                # 同じ公演：空欄を埋め、リンクと情報源を足す
                for f in ("artist", "open", "start", "price", "contact", "area"):
                    if not m.get(f) and e.get(f):
                        m[f] = e[f]
                if e.get("status") and (not m.get("status") or e["status"] == "中止"):
                    m["status"] = e["status"]
                m["links"].append({"label": e["sources"][0], "url": e["url"]})
                for t in e["ticket_links"]:
                    if t not in m["ticket_links"]:
                        m["ticket_links"].append(t)
                m["sources"] += [s for s in e["sources"] if s not in m["sources"]]
                break
        else:
            e = dict(e)
            e["links"] = [{"label": e["sources"][0], "url": e["url"]}] if e.get("url") else []
            g.append(e)
    out = []
    for (d, vk), g in groups.items():
        for e in g:
            e["venue_key"] = vk
            e.pop("_kind", None)
            e.pop("url", None)
            # 同じリンク先の重複を除く
            seen, links = set(), []
            for ln in e["links"]:
                if ln["url"] and ln["url"] not in seen:
                    seen.add(ln["url"])
                    links.append(ln)
            e["links"] = links
            out.append(e)
    out.sort(key=lambda e: (e["date"], e["start"] or e["open"] or "99:99", e["venue_key"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="カンマ区切りの情報源id。ほかは前回分を使う")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None

    events, status = run_sources(only)
    today = datetime.now(JST).date().isoformat()
    events = [e for e in events if keep(e, today)]
    merged = merge(events)
    for e in merged:
        e["tags"] = genres(e)

    # 画面で使う会場一覧：リストの会場＋リスト外で出てきた会場
    venues = [dict(id=v["id"], name=v["name"], area=v["area"], kind=v["kind"], url=v["url"]) for v in VENUES]
    known = {v["id"] for v in venues}
    for e in merged:
        if e["venue_key"] not in known:
            known.add(e["venue_key"])
            venues.append(dict(id=e["venue_key"], name=e["venue_raw"], area=e.get("area") or "県内その他",
                               kind="その他", url=None))
    counts = {}
    for e in merged:
        counts[e["venue_key"]] = counts.get(e["venue_key"], 0) + 1
    for v in venues:
        v["count"] = counts.get(v["id"], 0)

    out = {
        "generated_at": datetime.now(JST).isoformat(timespec="seconds"),
        "areas": AREAS,
        "venues": venues,
        "sources": status,
        "events": merged,
    }
    with open(os.path.join(DATA, "events.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    ok = sum(1 for s in status if s["ok"])
    print(f"\n{len(merged)} 公演（{ok}/{len(status)} の情報源が成功） -> docs/data/events.json")


if __name__ == "__main__":
    main()
