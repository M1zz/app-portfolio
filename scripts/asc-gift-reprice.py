#!/usr/bin/env python3
"""
선물 상품(소모성, asc-sub-gifts.py 가 만든 것)의 값을 그 구독 값의 80% 로 고친다.

  python3 scripts/asc-gift-reprice.py            # 무엇을 바꿀지 보기
  python3 scripts/asc-gift-reprice.py --apply    # 바꾸기
  python3 scripts/asc-gift-reprice.py --only com.Ysoup.TokenMemo [--apply]

값은 gift-subs-plan.json 을 따른다(2026-12-15 사용자 결정: 선물은 20% 싸게).
  · 미국: 줄의 gift_usd (.99 · .49 로 고른 값, $0.99 아래로는 내리지 않는다).
  · 한국(기준 지역): 선물의 지금 원화 값(만들 때 구독과 같게 걸린 값)의 80% 를 100원 단위로 반올림, 가장 가까운 가격대.
    미국 값이 바닥($0.99)에 걸려 구독과 같으면 그대로 둔다. 이미 깎인 선물(미국 값이 구독과 다름)도 그대로.
  · 다른 나라는 Apple 환산. 이미 그 값이면 건드리지 않는다.
"""
import importlib.util, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("gifts", os.path.join(HERE, "asc-sub-gifts.py"))
gifts = importlib.util.module_from_spec(spec); spec.loader.exec_module(gifts)
PLAN = os.path.join(HERE, "gift-subs-plan.json")


def iap_current(asc, iap_id, territory):
    """그 지역에 지금 걸린 값(수동 값만). 없으면 None."""
    doc = asc.call("GET", "/v1/inAppPurchasePriceSchedules/%s/manualPrices?filter[territory]=%s&include=inAppPurchasePricePoint&limit=50"
                   % (iap_id, territory))
    pts = {p["id"]: p for p in doc.get("included", []) if p["type"] == "inAppPurchasePricePoints"}
    for row in doc.get("data", []):
        pp = pts.get(row["relationships"]["inAppPurchasePricePoint"]["data"]["id"])
        if pp:
            return float(pp["attributes"]["customerPrice"])
    return None


def main():
    apply = "--apply" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    plan = [r for r in json.load(open(PLAN)) if not only or r["bundleId"] == only]
    asc = gifts.ascp.ASC()
    changed = same = missing = 0
    by_app = {}
    for row in plan:
        by_app.setdefault((row["bundleId"], row["appId"]), []).append(row)
    for (bundle, app_id), rows in sorted(by_app.items()):
        iaps = {x["attributes"]["productId"]: x for x in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200&fields[inAppPurchases]=productId" % app_id)}
        subs = {}
        for g in asc.all("/v1/apps/%s/subscriptionGroups?limit=50" % app_id):
            for s in asc.all("/v1/subscriptionGroups/%s/subscriptions?limit=50&fields[subscriptions]=productId" % g["id"]):
                subs[s["attributes"]["productId"]] = s
        print("■ %s (%s)" % (rows[0]["app"], bundle))
        for row in rows:
            iap, sub = iaps.get(row["giftProductID"]), subs.get(row["subscriptionProductID"])
            if not iap or not sub:
                print("  ⚠️ 없음 %s (선물 %s · 구독 %s)" % (row["giftProductID"], bool(iap), bool(sub)))
                missing += 1
                continue
            usd = float(row["gift_usd"])
            floor = abs(usd - float(row["subscription_usd"])) < 0.001
            now_krw, now_usd = iap_current(asc, iap["id"], "KOR"), iap_current(asc, iap["id"], "USA")
            # 선물은 만들 때 구독과 같은 값이었다 — 아직 구독 값(미국 값이 구독과 같음)일 때만 고친다.
            # 다시 돌려도 두 번 깎이지 않게.
            full = now_usd is not None and abs(now_usd - float(row["subscription_usd"])) < 0.001
            if floor or not full or not now_krw:
                same += 1
                print("  그대로 %s ₩%s · $%s%s" % (row["giftProductID"], now_krw, now_usd, " (바닥 $0.99)" if floor else ""))
                continue
            krw = round(now_krw * 0.8, -2)
            print("  %s ₩%d → ₩%d · $%.2f → $%.2f" % (row["giftProductID"], now_krw, krw, now_usd, usd))
            changed += 1
            if not apply:
                continue
            manual = [("KOR", gifts.iap_point(asc, iap["id"], "KOR", krw)), ("USA", gifts.iap_point(asc, iap["id"], "USA", usd))]
            asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
                "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                    "baseTerritory": {"data": {"type": "territories", "id": "KOR"}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${p%d}" % i} for i in range(len(manual))]}}},
                "included": [{"type": "inAppPurchasePrices", "id": "${p%d}" % i, "attributes": {"startDate": None},
                              "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pt}}}}
                             for i, (_, pt) in enumerate(manual)]})
    print("%s %d개 · 그대로 %d · 못 찾음 %d · API %d번" % ("바꿈" if apply else "바꿀 것", changed, same, missing, asc.calls))


if __name__ == "__main__":
    main()
