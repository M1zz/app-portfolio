#!/usr/bin/env python3
"""평생 Pro $9.99 에 맞춰 딸린 값을 맞춘다: Plus 평생 $4.99 · Plus→Pro 올리기 $4.99 · 구독 졸업 $6.99 · 선물은 그 칸 값.
퇴사각 · 장표스냅 제외(사용자 결정 2026-12-12). 할인 중인 상품은 할인 끝 날까지 할인 값을 두고 그 뒤 새 값으로 간다.

  python3 scripts/asc-ladder-prices.py            # 보기만
  python3 scripts/asc-ladder-prices.py --apply
"""
import importlib.util, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s); _s.loader.exec_module(ascp)
SKIP = {"com.devkoan.FireTracker", "com.leeo.slidesnap"}
# 앱마다 따로 값을 정한 앱 — asc-app-prices.py 가 맡는다(2026-12-14).
SKIP |= {"com.leeo.HandsFreeMetronome", "com.leeo.geusaie", "com.leeo.RotoscopeiPad", "com.burningparchment.app", "com.leeo.wifisnap",
         "com.Ysoup.restaurantmap", "com.kora.leeo", "com.family.familycourt", "com.leeo.DontGoMart"}
RULES = [(r"\.pro\.upgrade$", 4.99), (r"\.pro\.graduate$", 6.99), (r"\.gift\.pro$", 9.99), (r"\.gift\.plus$", 4.99),
         (r"\.plus(\.lifetime)?$", 4.99), (r"^com\.Ysoup\.TokenMemo\.slots5$", 4.99)]


def manual(asc, iap_id):
    m = asc.call("GET", "/v1/inAppPurchasePriceSchedules/%s/manualPrices?include=inAppPurchasePricePoint,territory&limit=200" % iap_id)
    pts = {x["id"]: x["attributes"] for x in m.get("included", []) if x["type"] == "inAppPurchasePricePoints"}
    out = []
    for x in m["data"]:
        pid = x["relationships"]["inAppPurchasePricePoint"]["data"]["id"]
        out.append((x["relationships"]["territory"]["data"]["id"], float(pts[pid]["customerPrice"]), pid,
                    x["attributes"].get("startDate"), x["attributes"].get("endDate")))
    return out


def main():
    apply = "--apply" in sys.argv
    asc = ascp.ASC(); done = 0; log = []
    for app in asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name"):
        if app["attributes"]["bundleId"] in SKIP:
            continue
        for iap in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200" % app["id"]):
            a = iap["attributes"]; pid = a["productId"] or ""
            usd = next((v for p, v in RULES if re.search(p, pid)), None)
            if usd is None or a["state"] != "APPROVED" or a["inAppPurchaseType"] not in ("NON_CONSUMABLE", "CONSUMABLE"):
                continue
            try:
                mp = manual(asc, iap["id"])
            except Exception as e:
                print("  ⚠️ 못 읽음 %s %s" % (pid, str(e)[:60])); continue
            usa = [m for m in mp if m[0] == "USA"]
            sale = next((m for m in usa if m[4]), None)            # 끝 날이 있는 값 = 할인 중
            now = next((m[1] for m in usa if not m[3] and not m[4]), None) if not sale else sale[1]
            log.append({"app": app["attributes"]["name"], "product": pid, "iap": iap["id"], "before": mp})
            if not sale and now is not None and abs(now - usd) < 0.001:
                continue
            note = ("할인 $%s 를 %s 까지, 그 뒤 " % (sale[1], sale[4])) if sale else ""
            print("  %-28s %-46s $%s → %s$%.2f" % (app["attributes"]["name"][:28], pid, now, note, usd), flush=True)
            if not apply:
                continue
            pt = ascp.iap_price_point(asc, iap["id"], "USA", usd)
            prices = [("${new}", pt, sale[4] if sale else None, None)]
            if sale:
                prices.append(("${sale}", sale[2], None, sale[4]))
            asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
                "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                    "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": k} for k, _, _, _ in prices]}}},
                "included": [{"type": "inAppPurchasePrices", "id": k, "attributes": {"startDate": s, "endDate": e},
                              "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": p}}}}
                             for k, p, s, e in prices]})
            done += 1
    print("✅ %d개 바꿈" % done if apply else "보기만 했다. 바꾸려면 --apply")


main()
