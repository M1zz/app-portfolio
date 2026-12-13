#!/usr/bin/env python3
"""앱마다 따로 정한 평생 값 — 모든 앱 $9.99 가 아니라 경쟁 앱보다 사고 싶은 값(사용자 결정 2026-12-14).

평생 Pro 값을 앱마다 적으면 딸린 값(Plus 평생 · Plus→Pro 올리기 · 구독 졸업 · 선물)을 같은 비율로 맞춘다.
할인 중인 상품은 할인 끝 날까지 할인 값을 두고 그 뒤 새 값으로 간다. 구독은 건드리지 않는다.
여기 적힌 앱은 asc-pro-lifetime-price.py · asc-ladder-prices.py 가 건너뛴다(그 둘의 SKIP).

  python3 scripts/asc-app-prices.py            # 보기만
  python3 scripts/asc-app-prices.py --apply
"""
import importlib.util, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s); _s.loader.exec_module(ascp)

# 평생 Pro → (Plus 평생, Plus→Pro 올리기, 구독 졸업)
LADDER = {4.99: (2.99, 1.99, 3.99), 5.99: (2.99, 2.99, 3.99), 6.99: (3.99, 2.99, 4.99)}
# 앱 → 평생 Pro. 경쟁 앱의 평생 값이 $9.99 보다 싼 앱들.
PRO = {
    "com.leeo.HandsFreeMetronome": 4.99,   # Tempo 정식판 $2.99, Pro Metronome $3.99
    "com.leeo.geusaie": 4.99,              # 멀티 타이머 $3.99, PanTempo $2.99
    "com.leeo.RotoscopeiPad": 5.99,        # Stop Motion Studio $5.99, MotionBook $4.99
    "com.burningparchment.app": 5.99,      # LIFE LEFT $4.99, 인생시계 $5.99
    "com.leeo.wifisnap": 6.99,             # 경쟁 앱 $3.99~4.99
    "com.Ysoup.restaurantmap": 4.99,       # 경쟁 앱 대부분 무료
    "com.kora.leeo": 4.99,                 # 광고 제거 $1.99~14.99
    "com.family.familycourt": 4.99,        # 소액 상품뿐
    "com.leeo.DontGoMart": 4.99,           # 경쟁 앱 모두 무료
}
# 상품마다 직접 정한 값. 장표스냅: Plus $14.99 + 올리기 $9.99 = Pro $24.99 (이미 산 사람이 낸 값 그대로).
EXACT = {"com.leeo.slidesnap.pro": 24.99, "com.leeo.slidesnap.pro.upgrade": 9.99, "com.leeo.slidesnap.gift.pro": 24.99}


def target(bundle, pid):
    if pid in EXACT:
        return EXACT[pid]
    pro = PRO.get(bundle)
    if pro is None or re.search(r"tip|coffee", pid, re.I):
        return None
    plus, upgrade, graduate = LADDER[pro]
    for pattern, usd in ((r"\.pro\.upgrade$", upgrade), (r"\.pro\.graduate$", graduate), (r"\.gift\.pro$", pro), (r"\.gift\.plus$", plus),
                         (r"\.plus(\.lifetime)?$", plus), (r"(\.pro(\.1?lifetime)?|\.lifetime)$", pro)):
        if re.search(pattern, pid):
            return usd
    return None


def manual(asc, iap_id):
    m = asc.call("GET", "/v1/inAppPurchasePriceSchedules/%s/manualPrices?include=inAppPurchasePricePoint,territory&limit=200" % iap_id)
    pts = {x["id"]: x["attributes"] for x in m.get("included", []) if x["type"] == "inAppPurchasePricePoints"}
    return [(x["relationships"]["territory"]["data"]["id"], float(pts[x["relationships"]["inAppPurchasePricePoint"]["data"]["id"]]["customerPrice"]),
             x["relationships"]["inAppPurchasePricePoint"]["data"]["id"], x["attributes"].get("startDate"), x["attributes"].get("endDate")) for x in m["data"]]


def main():
    apply = "--apply" in sys.argv
    asc = ascp.ASC(); done = 0
    wanted = set(PRO) | {".".join(p.split(".")[:3]) for p in EXACT}
    for app in asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name"):
        bundle = app["attributes"]["bundleId"]
        if bundle not in wanted:
            continue
        for iap in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200" % app["id"]):
            a = iap["attributes"]; pid = a["productId"] or ""
            usd = target(bundle, pid)
            if usd is None or a["inAppPurchaseType"] != "NON_CONSUMABLE":
                continue
            if a["state"] != "APPROVED":
                print("  (승인 전이라 둠) %s %s" % (pid, a["state"])); continue
            usa = [m for m in manual(asc, iap["id"]) if m[0] == "USA"]
            sale = next((m for m in usa if m[4]), None)            # 끝 날이 있는 값 = 할인 중
            after = next((m[1] for m in usa if not m[4]), None)   # 할인 뒤(또는 지금)의 값
            if after is not None and abs(after - usd) < 0.001:
                print("  %-26s %-44s $%.2f 그대로" % (app["attributes"]["name"][:26], pid, usd)); continue
            note = ("할인 $%s 를 %s 까지, 그 뒤 " % (sale[1], sale[4])) if sale else ""
            print("  %-26s %-44s $%s → %s$%.2f" % (app["attributes"]["name"][:26], pid, after, note, usd), flush=True)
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
