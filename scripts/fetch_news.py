#!/usr/bin/env python3
"""종목별 뉴스 헤드라인 수집 (날짜 포함). 표준 라이브러리만 사용.
실패한 종목은 이전 값을 유지하고, 14일보다 오래된 기사는 버린다."""
import json, os, sys, time, datetime, urllib.request, xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(ROOT, "config", "symbols.json")
OUT = os.path.join(ROOT, "data", "news.json")
UA = {"User-Agent": "Mozilla/5.0 (market-data-bot)"}
KEEP_DAYS, MAX_PER = 14, 10


def parse_rss(xml_text, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    root = ET.fromstring(xml_text)
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        try:
            d = parsedate_to_datetime(pub).astimezone(datetime.timezone.utc)
        except Exception:
            continue   # 날짜 없는 기사는 쓰지 않는다
        if not title or (now - d).days > KEEP_DAYS or d > now + datetime.timedelta(days=1):
            continue
        out.append({"title": title, "link": link, "published": d.isoformat(timespec="minutes")})
    out.sort(key=lambda x: x["published"], reverse=True)
    return out[:MAX_PER]


def fetch(sym):
    url = "https://feeds.finance.yahoo.com/rss/2.0/headline?s=%s&region=US&lang=en-US" % sym
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=15) as r:
        return parse_rss(r.read().decode("utf-8", "replace"))


def main():
    conf = json.load(open(CONF, encoding="utf-8"))["symbols"]
    try:
        prev = json.load(open(OUT, encoding="utf-8"))
    except Exception:
        prev = {"items": {}}
    items, ok, fail = dict(prev.get("items", {})), 0, 0
    for s in conf:
        if s["kind"] != "us":
            continue
        try:
            got = fetch(s["id"])
            items[s["id"]] = {"name": s["name"], "fetched": datetime.datetime.utcnow().isoformat(timespec="minutes") + "Z", "news": got}
            ok += 1; print("OK  ", s["id"], len(got), "건")
        except Exception as e:
            fail += 1; print("FAIL", s["id"], e)
        time.sleep(1)
    if ok == 0:
        print("전부 실패: 파일을 쓰지 않습니다."); sys.exit(1)
    tmp = OUT + ".tmp"
    json.dump({"updated_at": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z", "ok": ok, "failed": fail, "items": items},
              open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, OUT)


if __name__ == "__main__":
    main()
