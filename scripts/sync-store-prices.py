#!/usr/bin/env python3
"""App Store Connect 에서 앱마다 지금 판매 중인 인앱 상품의 한국 가격을 받아 scripts/store-prices.json 에 쓴다.

  python3 scripts/sync-store-prices.py

페이월 탭 맨 위 '한눈에 보는 가격' 표가 이 파일을 읽는다 — 손으로 적은 가격(paywalls.json)이 아니라
스토어가 지금 실제로 받는 값이다. 구독 · 평생 · 후원(팁)을 모두 담는다. 키는 asc-products.py 와 같다.
"""
import importlib.util
import json
import os
import sys
import urllib.request
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "scripts", "store-prices.json")
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ascp)
_h = importlib.util.spec_from_file_location("hub", os.path.join(ROOT, "scripts", "build-portfolio-hub.py"))
hub = importlib.util.module_from_spec(_h)
_h.loader.exec_module(hub)

TERR = "KOR"
TODAY = date.today().isoformat()
PERIOD = {"ONE_WEEK": "주", "ONE_MONTH": "월", "TWO_MONTHS": "2개월", "THREE_MONTHS": "3개월",
          "SIX_MONTHS": "6개월", "ONE_YEAR": "연"}


def current(entries, key):
    """가격 목록 중 오늘 적용되는 것 (startDate 가 없거나 오늘 이전 중 가장 늦은 것)."""
    best = None
    for e in entries:
        start = e["attributes"].get("startDate") or ""
        if start <= TODAY and (best is None or start >= best[0]):
            best = (start, e)
    if not best:
        return None
    rel = (best[1]["relationships"].get(key) or {}).get("data") or {}
    return rel.get("id")


def price_of(asc, path, key, inc_type):
    page = asc.call("GET", path)
    pts = {i["id"]: i["attributes"].get("customerPrice") for i in page.get("included", []) if i["type"] == inc_type}
    pid = current(page.get("data", []), key)
    return pts.get(pid)


def on_store(bundle):
    """지금 한국 App Store 에 올라 있으면 앱 가격(원), 없으면 None (iTunes Lookup)."""
    for extra in ("", "&entity=macSoftware"):  # 맥 전용 앱은 macSoftware 로 물어야 나온다
        url = "https://itunes.apple.com/lookup?country=kr&bundleId=" + bundle + extra
        with urllib.request.urlopen(url, timeout=30) as r:
            res = json.load(r).get("results") or []
        if res:
            return res[0].get("price", 0)
    return None


def mark_store(out):
    got = {a["_slug"]: on_store(a["bundleId"]) for a in hub.live(hub.load_apps()) if a.get("bundleId")}
    out["onStore"] = {k: v is not None for k, v in got.items()}
    out["appPrice"] = {k: v for k, v in got.items() if v is not None}
    print("  App Store 에 없음: %s" % ", ".join(k for k, v in got.items() if v is None))


def main():
    if "--store-only" in sys.argv:  # 가격은 그대로 두고 스토어에 있는지만 다시 본다
        out = json.load(open(OUT, encoding="utf-8"))
        mark_store(out)
        with open(OUT, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        return
    asc = ascp.ASC()
    by_bundle = {a["attributes"]["bundleId"]: a["id"] for a in asc.all("/v1/apps?limit=200&fields[apps]=bundleId")}
    out = {"checkedAt": TODAY, "territory": TERR,
           "_comment": "App Store Connect 실데이터 — sync-store-prices.py 가 쓴다. state 가 APPROVED 인 것이 판매 중.",
           "apps": {}}
    for a in hub.live(hub.load_apps()):
        app_id = by_bundle.get(a.get("bundleId"))
        if not app_id:
            print("  ? %s — App Store Connect 에서 번들 ID 를 못 찾음" % a["_slug"])
            continue
        items = []
        for p in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200" % app_id):
            at = p["attributes"]
            krw = None
            if at.get("state") == "APPROVED":
                for kind in ("manualPrices", "automaticPrices"):
                    krw = price_of(asc, "/v1/inAppPurchasePriceSchedules/%s/%s?filter[territory]=%s&include=inAppPurchasePricePoint&limit=50"
                                   % (p["id"], kind, TERR), "inAppPurchasePricePoint", "inAppPurchasePricePoints")
                    if krw:
                        break
            items.append({"id": at.get("productId"), "name": at.get("name"), "type": at.get("inAppPurchaseType"),
                          "state": at.get("state"), "period": "1회" if at.get("inAppPurchaseType") == "CONSUMABLE" else "평생",
                          "krw": krw})
        for g in asc.all("/v1/apps/%s/subscriptionGroups?limit=50" % app_id):
            for s in asc.all("/v1/subscriptionGroups/%s/subscriptions?limit=50" % g["id"]):
                at = s["attributes"]
                krw = None
                if at.get("state") == "APPROVED":
                    krw = price_of(asc, "/v1/subscriptions/%s/prices?filter[territory]=%s&include=subscriptionPricePoint&limit=50"
                                   % (s["id"], TERR), "subscriptionPricePoint", "subscriptionPricePoints")
                items.append({"id": at.get("productId"), "name": at.get("name"), "type": "SUBSCRIPTION",
                              "state": at.get("state"), "period": PERIOD.get(at.get("subscriptionPeriod"), at.get("subscriptionPeriod")),
                              "krw": krw})
        out["apps"][a["_slug"]] = sorted(items, key=lambda x: x["id"] or "")
        print("  %s — 상품 %d개 (판매 중 %d)" % (a["_slug"], len(items), sum(1 for x in items if x["state"] == "APPROVED")))
    mark_store(out)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("✅ %s · 호출 %d번" % (OUT, asc.calls))


if __name__ == "__main__":
    main()
