#!/usr/bin/env python3
"""구독 값을 평생 Pro $9.99 · Plus $4.99 아래로 맞춘다(평생 = 연의 두 배). 내리기만 하고 올리지 않는다.
  Pro  주 $0.99 · 월 $1.99 · 연 $4.99      Plus 주 $0.49 · 월 $0.99 · 연 $2.99
퇴사각 · 장표스냅 · '언제나 패스' 제외. 다른 나라는 Apple 환산값.

  python3 scripts/asc-sub-prices.py            # 보기만
  python3 scripts/asc-sub-prices.py --apply
"""
import importlib.util, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s); _s.loader.exec_module(ascp)
SKIP = {"com.devkoan.FireTracker", "com.leeo.slidesnap"}
START = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--start=")), None)  # 승인된 구독은 시작 날짜가 있어야 값이 바뀐다
ONLY = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")), None)
NEW = {("pro", "ONE_WEEK"): 0.99, ("pro", "ONE_MONTH"): 1.99, ("pro", "ONE_YEAR"): 4.99,
       ("plus", "ONE_WEEK"): 0.49, ("plus", "ONE_MONTH"): 0.99, ("plus", "ONE_YEAR"): 2.99}


def usa_now(asc, sub_id):
    m = asc.call("GET", "/v1/subscriptions/%s/prices?filter[territory]=USA&include=subscriptionPricePoint&limit=50" % sub_id)
    pts = {x["id"]: x["attributes"] for x in m.get("included", [])}
    # 예약된 값이 있으면 그것이 곧 값이다(가장 늦게 시작하는 것).
    last = max(m["data"], key=lambda x: x["attributes"].get("startDate") or "", default=None)
    return float(pts[last["relationships"]["subscriptionPricePoint"]["data"]["id"]]["customerPrice"]) if last else None


def main():
    apply = "--apply" in sys.argv
    asc = ascp.ASC(); done = 0; log = []
    for app in asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name"):
        if app["attributes"]["bundleId"] in SKIP:
            continue
        for g in asc.all("/v1/apps/%s/subscriptionGroups?limit=200" % app["id"]):
            for s in asc.all("/v1/subscriptionGroups/%s/subscriptions?limit=200" % g["id"]):
                a = s["attributes"]; pid = a["productId"] or ""; text = (pid + " " + (a["name"] or "")).lower()
                if a["state"] != "APPROVED" or "forever" in text or (ONLY and pid != ONLY):
                    continue
                usd = NEW.get(("plus" if "plus" in text else "pro", a["subscriptionPeriod"]))
                if usd is None:
                    print("  (기간 밖) %s %s" % (pid, a["subscriptionPeriod"])); continue
                try:
                    now = usa_now(asc, s["id"])
                except Exception as e:
                    print("  ⚠️ 못 읽음 %s %s" % (pid, str(e)[:60])); continue
                log.append({"app": app["attributes"]["name"], "product": pid, "sub": s["id"], "before_usd": now})
                if now is not None and now <= usd + 0.001:
                    continue
                print("  %-28s %-46s $%s → $%.2f" % (app["attributes"]["name"][:28], pid, now, usd), flush=True)
                if not apply:
                    continue
                usa = ascp.sub_price_point(asc, s["id"], "USA", usd)
                points = {"USA": usa}
                for p in asc.all("/v1/subscriptionPricePoints/%s/equalizations?limit=200&include=territory" % usa):
                    points.setdefault(p["relationships"]["territory"]["data"]["id"], p["id"])
                inc = [{"type": "subscriptionPrices", "id": "${p%d}" % i,
                        "attributes": {"startDate": START, "preserveCurrentPrice": False},
                        "relationships": {"subscription": {"data": {"type": "subscriptions", "id": s["id"]}},
                                          "territory": {"data": {"type": "territories", "id": t}},
                                          "subscriptionPricePoint": {"data": {"type": "subscriptionPricePoints", "id": pp}}}}
                       for i, (t, pp) in enumerate(points.items())]
                try:
                    asc.call("PATCH", "/v1/subscriptions/%s" % s["id"], {
                        "data": {"type": "subscriptions", "id": s["id"],
                                 "relationships": {"prices": {"data": [{"type": "subscriptionPrices", "id": x["id"]} for x in inc]}}},
                        "included": inc})
                    done += 1
                except SystemExit as e:
                    print("  ⚠️ 실패 %s: %s" % (pid, str(e)[:300].replace("\n", " ")), flush=True)
    print("✅ %d개 바꿈 · 호출 %d번" % (done, asc.calls) if apply else "보기만 했다. 바꾸려면 --apply")


main()
