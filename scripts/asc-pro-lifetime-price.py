"""모든 앱의 평생 Pro 를 $9.99 로 (미국 기준, 다른 나라는 Apple 환산). 퇴사각 제외.
  python3 pro_lifetime_999.py            # 보기만
  python3 pro_lifetime_999.py --apply
"""
import importlib.util, os, re, sys, json
ROOT = os.path.expanduser("~/Documents/workspace/Web/app-portfolio")
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s); _s.loader.exec_module(ascp)
SKIP = {"com.devkoan.FireTracker", "com.leeo.slidesnap"}
# 앱마다 따로 값을 정한 앱 — asc-app-prices.py 가 맡는다(2026-12-14).
SKIP |= {"com.leeo.HandsFreeMetronome", "com.leeo.geusaie", "com.leeo.RotoscopeiPad", "com.burningparchment.app", "com.leeo.wifisnap",
         "com.Ysoup.restaurantmap", "com.kora.leeo", "com.family.familycourt", "com.leeo.DontGoMart"}
PAT = re.compile(r"(\.pro(\.1?lifetime)?|\.lifetime)$")
USD = 9.99
def usa_now(asc, iap_id):
    try:
        m = asc.call("GET", "/v1/inAppPurchasePriceSchedules/%s/manualPrices?include=inAppPurchasePricePoint,territory&limit=200" % iap_id)
        pts = {x["id"]: x["attributes"] for x in m.get("included", []) if x["type"] == "inAppPurchasePricePoints"}
        for x in m["data"]:
            if x["relationships"]["territory"]["data"]["id"] == "USA" and not x["attributes"].get("endDate"):
                return float(pts[x["relationships"]["inAppPurchasePricePoint"]["data"]["id"]]["customerPrice"])
    except Exception as e:
        return None
def main():
    apply = "--apply" in sys.argv
    asc = ascp.ASC(); done = 0; log = []
    for app in asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name"):
        b = app["attributes"]["bundleId"]
        if b in SKIP: print("  (제외) " + app["attributes"]["name"]); continue
        for iap in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200" % app["id"]):
            a = iap["attributes"]; pid = a["productId"] or ""
            if a["inAppPurchaseType"] != "NON_CONSUMABLE" or a["state"] != "APPROVED": continue
            if not PAT.search(pid) or ".plus" in pid: continue
            now = usa_now(asc, iap["id"])
            same = now is not None and abs(now - USD) < 0.001
            print("  %-30s %-46s $%s → %s" % (app["attributes"]["name"][:30], pid, now, "그대로" if same else "$9.99"), flush=True)
            log.append({"app": app["attributes"]["name"], "bundle": b, "product": pid, "iap": iap["id"], "before_usd": now})
            if same or not apply: continue
            pt = ascp.iap_price_point(asc, iap["id"], "USA", USD)
            asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
                "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                    "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${usa}"}]}}},
                "included": [{"type": "inAppPurchasePrices", "id": "${usa}", "attributes": {"startDate": None},
                              "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pt}}}}]})
            done += 1
    json.dump(log, open(os.path.join(ROOT, "scripts", "pro-lifetime-before%s.json" % ("-applied" if apply else "")), "w"), ensure_ascii=False, indent=1)
    print("✅ %d개 바꿈" % done if apply else "보기만 했다 (%d개 대상)" % len(log))
main()
