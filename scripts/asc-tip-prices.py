#!/usr/bin/env python3
"""개발자 응원(팁) 상품의 가격을 모든 앱에서 같은 달러 값으로 맞춘다.

  python3 scripts/asc-tip-prices.py            # 무엇을 바꿀지 보기
  python3 scripts/asc-tip-prices.py --apply    # 바꾸기

미국을 기준 나라로 두고 달러 가격 하나만 정한다 — 한국 등 다른 나라는 Apple 환산값을 따른다.
팁은 팁답게 작게: $0.99 · $2.99 · $5.99 (사용자 결정 2026-12-13, 평생 Pro 가 $9.99 가 된 뒤).
"""
import importlib.util
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = importlib.util.spec_from_file_location("ascp", os.path.join(ROOT, "scripts", "asc-products.py"))
ascp = importlib.util.module_from_spec(_s)
_s.loader.exec_module(ascp)

NEW = {"tip.small": 0.99, "tip.medium": 2.99, "tip.large": 5.99,
       "tip.coffee": 0.99, "tip.cake": 2.99, "tip.meal": 5.99}  # 돈꼬마트는 커피 · 케이크 · 식사 이름을 쓴다


def main():
    apply = "--apply" in sys.argv
    asc = ascp.ASC()
    done = 0
    for app in asc.all("/v1/apps?limit=200&fields[apps]=bundleId,name"):
        for iap in asc.all("/v1/apps/%s/inAppPurchasesV2?limit=200" % app["id"]):
            pid = iap["attributes"]["productId"] or ""
            key = next((k for k in NEW if pid.endswith("." + k)), None)
            if not key:
                continue
            usd = NEW[key]
            print("  %-28s %-45s → $%.2f%s" % (app["attributes"]["name"][:28], pid, usd, "" if apply else "  (보기만)"))
            if not apply:
                continue
            pt = ascp.iap_price_point(asc, iap["id"], "USA", usd)
            asc.call("POST", "/v1/inAppPurchasePriceSchedules", {
                "data": {"type": "inAppPurchasePriceSchedules", "relationships": {
                    "inAppPurchase": {"data": {"type": "inAppPurchases", "id": iap["id"]}},
                    "baseTerritory": {"data": {"type": "territories", "id": "USA"}},
                    "manualPrices": {"data": [{"type": "inAppPurchasePrices", "id": "${usa}"}]}}},
                "included": [{"type": "inAppPurchasePrices", "id": "${usa}", "attributes": {"startDate": None},
                              "relationships": {"inAppPurchasePricePoint": {"data": {"type": "inAppPurchasePricePoints", "id": pt}}}}]})
            done += 1
    print("✅ %d개 바꿈 · 호출 %d번" % (done, asc.calls) if apply else "보기만 했다. 바꾸려면 --apply")


if __name__ == "__main__":
    main()
