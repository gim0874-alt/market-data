#!/usr/bin/env python3
"""시세·환율 수집. 표준 라이브러리만 사용.
원칙: 실패해도 기존 값을 지우거나 덮어쓰지 않는다 (이전 값 유지 + stale 표시).
"""
import json, os, sys, time, urllib.request, urllib.error, datetime, csv, io

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONF = os.path.join(ROOT, "config", "symbols.json")
OUT = os.path.join(ROOT, "data", "prices.json")
UA = {"User-Agent": "Mozilla/5.0 (market-data-bot)"}
MAX_JUMP = 0.40  # 이전 값 대비 ±40% 넘으면 오류로 보고 거부


def http_get(url, timeout=15):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


# ---------- 출처별 함수: (가격, 기준일 YYYY-MM-DD) 를 돌려주거나 예외 ----------
def fx_erapi():
    d = json.loads(http_get("https://open.er-api.com/v6/latest/USD"))
    if d.get("result") != "success":
        raise ValueError("er-api result=" + str(d.get("result")))
    return float(d["rates"]["KRW"]), datetime.date.today().isoformat()


def fx_frankfurter():
    d = json.loads(http_get("https://api.frankfurter.app/latest?from=USD&to=KRW"))
    return float(d["rates"]["KRW"]), d["date"]


def yahoo(symbol):
    d = json.loads(http_get(
        "https://query1.finance.yahoo.com/v8/finance/chart/%s?range=5d&interval=1d" % symbol))
    res = d["chart"]["result"][0]
    ts, closes = res["timestamp"], res["indicators"]["quote"][0]["close"]
    pts = [(t, c) for t, c in zip(ts, closes) if c]
    if not pts:
        raise ValueError("yahoo: 종가 없음")
    t, c = pts[-1]
    prev = float(pts[-2][1]) if len(pts) > 1 else None
    return float(c), datetime.datetime.utcfromtimestamp(t).date().isoformat(), prev


def stooq_us(ticker):
    txt = http_get("https://stooq.com/q/l/?s=%s.us&f=sd2c&h&e=csv" % ticker.lower())
    row = list(csv.DictReader(io.StringIO(txt)))[0]
    if row["Close"] in ("N/D", ""):
        raise ValueError("stooq: N/D")
    return float(row["Close"]), row["Date"]


def sources(sym):
    k, i = sym["kind"], sym["id"]
    if k == "fx":
        return [("er-api", fx_erapi), ("frankfurter", fx_frankfurter)]
    if k == "us":
        return [("yahoo", lambda: yahoo(i)), ("stooq", lambda: stooq_us(i))]
    if k == "kr":
        # 코스피 .KS, 코스닥 .KQ. 코스닥 종목은 config에 "suffix": ".KQ" 로 지정
        suf = sym.get("suffix", ".KS")
        return [("yahoo", lambda: yahoo(i + suf))]
    raise ValueError("알 수 없는 kind: " + k)


def load_prev():
    try:
        with open(OUT, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"prices": {}}


def fetch_one(sym, prev_item, fns=None):
    errors = []
    for name, fn in (fns or sources(sym)):
        for attempt in range(2):
            try:
                res = fn()
                price, asof = res[0], res[1]
                prev = res[2] if len(res) > 2 else None
                if not (price > 0):
                    raise ValueError("가격이 0 이하")
                if prev_item and prev_item.get("price"):
                    jump = abs(price / prev_item["price"] - 1)
                    if jump > MAX_JUMP:
                        raise ValueError("이전 대비 %.0f%% 변동: 이상값으로 거부" % (jump * 100))
                return {"price": price, "asof": asof, "source": name, "stale": False, "prev": prev}, errors
            except Exception as e:  # noqa
                errors.append("%s: %s" % (name, e))
                time.sleep(1)
    return None, errors


def main():
    conf = json.load(open(CONF, encoding="utf-8"))["symbols"]
    prev = load_prev()
    prices = dict(prev.get("prices", {}))
    ok = fail = 0
    for sym in conf:
        item, errs = fetch_one(sym, prices.get(sym["id"]))
        if item:
            item["name"] = sym["name"]
            item["kind"] = sym["kind"]
            prices[sym["id"]] = item
            ok += 1
            print("OK  ", sym["id"], item["price"], item["asof"], item["source"])
        else:
            fail += 1
            old = prices.get(sym["id"])
            if old:
                old["stale"] = True          # 이전 값은 그대로 두고 표시만 바꿈
                old["last_error"] = "; ".join(errs)[:300]
            print("FAIL", sym["id"], "|", "; ".join(errs), "→ 이전 값 유지" if old else "→ 이전 값 없음")
    if ok == 0:
        print("모든 종목 실패: 파일을 쓰지 않고 종료합니다.")
        sys.exit(1)
    out = {"updated_at": datetime.datetime.utcnow().isoformat(timespec="seconds") + "Z",
           "ok": ok, "failed": fail, "prices": prices}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    os.replace(tmp, OUT)   # 한 번에 교체
    if fail:
        print("일부 실패(%d건). 이전 값으로 대체됨." % fail)


if __name__ == "__main__":
    main()
