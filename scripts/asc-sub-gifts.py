#!/usr/bin/env python3
"""
앱마다 파는 월 · 연 구독 요금제에 짝이 되는 **선물 상품**(소모성)을 App Store Connect 에 만든다 (없는 것만).

  python3 scripts/asc-sub-gifts.py                 # 무엇을 만들지 보기 (모든 앱)
  python3 scripts/asc-sub-gifts.py --apply         # 만들기
  python3 scripts/asc-sub-gifts.py --only com.Ysoup.TokenMemo [--apply]

선물 = 소모성. 산 사람에게는 아무것도 안 열리고, 앱(LeeoKit 3.79 `LeeoGiftConfig(term: .month/.year)`)이
그 구독에 건 무료 기간 오퍼 코드(1개월 · 1년) 한 장을 꺼내 보낼 링크로 준다. 받은 사람의 구독은 기간이 끝나면 자동 갱신된다.

  · 상품 ID: <바탕>.gift.<구독 상품 ID 의 꼬리>   예) com.Ysoup.TokenMemo.pro.yearly → com.Ysoup.TokenMemo.gift.pro.yearly
  · 값: 그 구독과 같게 — 한국을 기준(KOR)으로, 미국(USA)은 구독의 미국 값으로 따로. 다른 나라는 Apple 환산.
  · 판매 지역: 전부. 이름 · 설명: 영어 · 한국어. 심사 메모 · 심사용 그림(그 앱 평생 선물의 그림, 없으면 그 구독의 그림).
  · 빼는 것: 주간 구독, 언제나 평생 패스(forever*), 가족(family*), 아직 승인 안 된 구독.
결과 표: scripts/sub-gifts.json (번들 → 선물 상품 · 여는 구독 · 등급 · 기간). 앱 Spec 의 moreGifts 와 허브 묶음이 이것을 따른다.
2026-12-15 사용자 결정: 모든 앱의 구독 요금제(월 · 연)를 선물로 판다.
"""
import importlib.util, json, os, sys, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("ascp", os.path.join(HERE, "asc-products.py"))
ascp = importlib.util.module_from_spec(spec); spec.loader.exec_module(ascp)

OUT = os.path.join(HERE, "sub-gifts.json")
TERM = {"ONE_MONTH": "month", "ONE_YEAR": "year"}
NAMES = {  # (영어 이름, 한국어 이름, 영어 설명, 한국어 설명) — 이름 30자 · 설명 45자 안
    "month": ("{t} 1-Month Gift", "{t} 1개월 선물", "Give someone 1 month of {t}", "다른 사람에게 {t} 1개월을 선물해요"),
    "year": ("{t} 1-Year Gift", "{t} 1년 선물", "Give someone 1 year of {t}", "다른 사람에게 {t} 1년을 선물해요"),
}
NOTE = ("Consumable gift purchase. The buyer does not get anything unlocked themselves. After the purchase the app takes one "
        "App Store subscription offer code (a free-period one-time offer code for the auto-renewable subscription {grants}: "
        "{period} free, created in App Store Connect) and shows an App Store redeem link for the buyer to send. The recipient "
        "redeems it in the App Store; the gift screen and the message clearly say the subscription renews automatically after "
        "the free period unless cancelled. The app never unlocks anything with its own codes. Location: Settings > Send a Gift.")


def tier_of(rest):
    r = rest.lower()
    if "plus" in r:
        return "Plus"
    return "Pro"


def gift_id(bundle, pid):
    if pid.lower().startswith(bundle.lower() + "."):
        # 번들과 대소문자만 다른 앱(세끼: com.ysoup.routinecamera.*)은 상품 ID 의 대소문자를 따른다
        base, rest = pid[:len(bundle)], pid[len(bundle) + 1:]
    else:  # 번들로 시작하지 않는 옛 상품 ID(자장가 "month" · 한땀 "com.hantam.pro.monthly")
        base, rest = bundle, pid
    if rest.startswith("com.hantam."):  # 한땀의 옛 상품 ID
        rest = rest[len("com.hantam."):]
    return "%s.gift.%s" % (base, rest), rest


def current_price(asc, sub_id, territory):
    doc = asc.call("GET", "/v1/subscriptions/%s/prices?filter[territory]=%s&include=subscriptionPricePoint&limit=50" % (sub_id, territory))
    pts = {p["id"]: p for p in doc.get("included", []) if p["type"] == "subscriptionPricePoints"}
    # 연 구독은 "한 번에 내기(UPFRONT)" 값과 "달마다 내기(MONTHLY)" 값이 따로 있을 수 있다 — 선물은 한 번에 내는 값.
    rows = sorted((r for r in doc.get("data", []) if r["attributes"].get("planType") in (None, "UPFRONT")),
                  key=lambda r: r["attributes"].get("startDate") or "")
    import datetime
    today = datetime.date.today().isoformat()
    rows = [r for r in rows if (r["attributes"].get("startDate") or "") <= today]
    if not rows:
        return None
    pp = pts.get(rows[-1]["relationships"]["subscriptionPricePoint"]["data"]["id"])
    return float(pp["attributes"]["customerPrice"]) if pp else None


def iap_point(asc, iap_id, territory, amount):
    pts = asc.all("/v2/inAppPurchases/%s/pricePoints?filter[territory]=%s&limit=8000" % (iap_id, territory))
    best = min(pts, key=lambda p: abs(float(p["attributes"]["customerPrice"]) - amount))
    got = float(best["attributes"]["customerPrice"])
    if abs(got - amount) > 0.001:
        print("    ⚠️ %s 에 %s 값이 없어 가장 가까운 %s" % (territory, amount, got))
    return best["id"]


def shot_url(asc, path):
    try:
        d = asc.call("GET", path).get("data")
    except SystemExit:
        return None
    a = (d or {}).get("attributes", {}).get("imageAsset")
    if not a:
        return None
    return a["templateUrl"].replace("{w}", str(a["width"])).replace("{h}", str(a["height"])).replace("{f}", "png")


def main():
    apply = "--apply" in sys.argv
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    asc = ascp.ASC()
    table = json.load(open(OUT)) if os.path.exists(OUT) else {}
    territories = None
    apps = asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name")
    made = 0
    for app in sorted(apps, key=lambda a: a["attributes"]["bundleId"]):
        bundle = app["attributes"]["bundleId"]
        if only and bundle != only:
            continue
        subs = []
        for g in asc.all("/v1/apps/%s/subscriptionGroups?limit=50" % app["id"]):
            subs += asc.all("/v1/subscriptionGroups/%s/subscriptions?limit=50&fields[subscriptions]=productId,subscriptionPeriod,state" % g["id"])
        subs = [s for s in subs if s["attributes"]["subscriptionPeriod"] in TERM
                and s["attributes"]["state"] == "APPROVED"
                # 번들 이름(com.family.FamilyBank)이 아니라 상품 ID 의 꼬리만 본다 — 가족 · 평생 패스를 뺀다
                and not any(x in gift_id(bundle, s["attributes"]["productId"])[1].lower() for x in ("forever", "family"))]
        if not subs:
            continue
        iaps = {x["attributes"]["productId"]: x for x in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200&fields[inAppPurchases]=productId,name" % app["id"])}
        lifetime_gift = next((x for p, x in iaps.items() if ".gift." in p and p.rsplit(".", 1)[-1] in ("pro", "plus")), None)
        print("■ %s (%d개)" % (bundle, len(subs)))
        rows = table.setdefault(bundle, [])
        for s in sorted(subs, key=lambda s: s["attributes"]["productId"]):
            pid, term = s["attributes"]["productId"], TERM[s["attributes"]["subscriptionPeriod"]]
            gid, rest = gift_id(bundle, pid)
            tier = tier_of(rest)
            row = {"productID": gid, "grantsProductID": pid, "tierName": tier, "term": term}
            if row not in rows:
                rows[:] = [r for r in rows if r["productID"] != gid] + [row]
            kor, usa = current_price(asc, s["id"], "KOR"), current_price(asc, s["id"], "USA")
            if gid in iaps:
                print("  있음 %s" % gid)
                continue
            print("  새 %s ← %s (%s %s, ₩%s · $%s)" % (gid, pid, tier, term, kor, usa))
            made += 1
            if not apply:
                continue
            en, ko, den, dko = (x.format(t=tier) for x in NAMES[term])
            iap = asc.call("POST", "/v2/inAppPurchases", {"data": {"type": "inAppPurchases", "attributes": {
                "name": ("Gift " + rest)[:64], "productId": gid, "inAppPurchaseType": "CONSUMABLE",
                "reviewNote": NOTE.format(grants=pid, period="1 month" if term == "month" else "1 year")},
                "relationships": {"app": {"data": {"type": "apps", "id": app["id"]}}}}})["data"]
            for loc, name, desc in (("en-US", en, den), ("ko", ko, dko)):
                asc.post("inAppPurchaseLocalizations", {"locale": loc, "name": name, "description": desc},
                         {"inAppPurchaseV2": {"type": "inAppPurchases", "id": iap["id"]}})
            manual = []
            for terr, amount in (("KOR", kor), ("USA", usa)):
                if amount:
                    manual.append((terr, iap_point(asc, iap["id"], terr, amount)))
            base = manual[0][0] if manual else "USA"
            asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
                "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                    "baseTerritory": {"data": {"type": "territories", "id": base}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${p%d}" % i} for i in range(len(manual))]}}},
                "included": [{"type": "inAppPurchasePrices", "id": "${p%d}" % i, "attributes": {"startDate": None},
                              "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pt}}}}
                             for i, (_, pt) in enumerate(manual)]})
            if territories is None:
                territories = [{"type": "territories", "id": t["id"]} for t in asc.all("/v1/territories?limit=200")]
            asc.call("POST", "/v1/inAppPurchaseAvailabilities", {"data": {
                "type": "inAppPurchaseAvailabilities", "attributes": {"availableInNewTerritories": True},
                "relationships": {"inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                                  "availableTerritories": {"data": territories}}}})
            url = (lifetime_gift and shot_url(asc, "/v2/inAppPurchases/%s/appStoreReviewScreenshot" % lifetime_gift["id"])) \
                or shot_url(asc, "/v1/subscriptions/%s/appStoreReviewScreenshot" % s["id"])
            if url:
                path = os.path.join(os.environ.get("TMPDIR", "/tmp"), "gift-shot-%s.png" % iap["id"])
                open(path, "wb").write(urllib.request.urlopen(url, timeout=120).read())
                ascp.upload_shot(asc, "inAppPurchaseAppStoreReviewScreenshots", "inAppPurchaseV2", iap["id"], path)
            else:
                print("    ⚠️ 심사용 그림 없음 — 심사 전에 붙여야 한다")
            iaps[gid] = iap
        json.dump(table, open(OUT, "w"), ensure_ascii=False, indent=2, sort_keys=True)
    print("%s %d개 · API %d번" % ("만듦" if apply else "만들 것", made, asc.calls))


if __name__ == "__main__":
    main()
