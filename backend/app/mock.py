"""Built-in sample responses for DATAFORSEO_MOCK=true (no credentials, no cost).

The ranked keywords sample is shaped like the real Ranked Keywords response and honours the request's
rank cutoff, brand regex filter and limit, so every part of the app can be tried for free.
Whatever domain you type is swapped into the sample URLs.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

# keyword, rank_group, search volume, cpc, path, intent
SAMPLE = [
    ("ahm health insurance", 1, 22200, 3.10, "/", "navigational"),
    ("ahm", 1, 18100, 2.40, "/", "navigational"),
    ("private health insurance", 9, 27100, 11.20, "/health-insurance", "commercial"),
    ("health insurance australia", 7, 14800, 9.80, "/health-insurance", "commercial"),
    ("compare health insurance", 15, 12100, 14.30, "/compare", "commercial"),
    ("cheap health insurance", 4, 9900, 12.50, "/health-insurance/cheap-health-insurance", "commercial"),
    ("medicare levy surcharge", 8, 8100, 5.10, "/help/medicare-levy-surcharge", "informational"),
    ("ahm login", 1, 6600, 0.80, "/login", "navigational"),
    ("extras cover", 3, 5400, 6.40, "/extras", "commercial"),
    ("lifetime health cover loading", 5, 4400, 3.90, "/help/lifetime-health-cover", "informational"),
    ("travel insurance", 38, 40500, 6.90, "/travel-insurance", "commercial"),
    ("basic hospital cover", 10, 3600, 10.40, "/hospital/basic", "commercial"),
    ("gold hospital cover", 18, 2900, 11.80, "/hospital/gold", "commercial"),
    ("overseas visitor health cover", 11, 2900, 8.60, "/oshc/overseas-visitors", "commercial"),
    ("ahm pet insurance", 1, 2400, 2.60, "/pet-insurance", "navigational"),
    ("health insurance quote", 22, 2400, 15.10, "/quote", "transactional"),
    ("how does health insurance work", 6, 1900, 4.30, "/help/how-health-insurance-works", "informational"),
    ("ahm travel insurance", 1, 1900, 2.30, "/travel-insurance", "navigational"),
    ("how to avoid medicare levy surcharge", 4, 1600, 4.70, "/help/medicare-levy-surcharge", "informational"),
    ("health insurance waiting periods", 6, 1600, 3.40, "/help/waiting-periods", "informational"),
    ("what is extras cover", 2, 1300, 2.10, "/help/what-is-extras-cover", "informational"),
    ("health insurance for students", 12, 1300, 7.20, "/health-insurance/students", "commercial"),
    ("pet insurance ahm", 2, 1000, 3.20, "/pet-insurance", "navigational"),
    ("what is lifetime health cover loading", 3, 880, 2.80, "/help/lifetime-health-cover", "informational"),
    ("ahm black extras", 1, 720, 1.90, "/extras/black-extras", "navigational"),
    ("buy health insurance online", 27, 590, 13.20, "/join", "transactional"),
    ("what is a waiting period for health insurance", 9, 480, 2.60, "/help/waiting-periods", "informational"),
    ("can i claim dental on extras", 14, 390, 3.10, "/help/dental-claims", "informational"),
    ("join health insurance online", 24, 320, 9.90, "/join", "transactional"),
    ("how much is private health insurance", 31, 2900, 8.40, "/health-insurance", "informational"),
    ("is private health insurance worth it", 44, 1900, 5.20, "/help/is-health-insurance-worth-it", "informational"),
    ("pregnancy health insurance", 57, 1600, 9.10, "/hospital/pregnancy", "commercial"),
    ("health insurance tax rebate", 72, 880, 3.60, "/help/government-rebate", "informational"),
    ("ambulance cover qld", 19, 1000, 4.80, "/ambulance-cover", "commercial"),
    ("family health insurance", 13, 1900, 10.90, "/health-insurance/families", "commercial"),
    ("cheap travel insurance", 26, 6600, 7.40, "/travel-insurance", "commercial"),
    ("travel insurance for seniors", 48, 1300, 8.10, "/travel-insurance/seniors", "commercial"),
    ("pet insurance for dogs", 33, 2400, 4.20, "/pet-insurance/dogs", "commercial"),
    ("cheap pet insurance", 29, 1600, 4.90, "/pet-insurance", "commercial"),
    ("extras only cover", 8, 1000, 5.60, "/extras", "commercial"),
    ("dental extras cover", 16, 720, 5.10, "/extras/dental", "commercial"),
    ("hospital cover comparison", 21, 880, 9.60, "/compare/hospital", "commercial"),
    ("where to buy travel insurance", 52, 320, 5.50, "/travel-insurance", "informational"),
    ("when does medicare levy surcharge apply", 17, 260, 3.40, "/help/medicare-levy-surcharge", "informational"),
    ("why get private health insurance", 35, 590, 4.10, "/help/why-health-insurance", "informational"),
    ("does health insurance cover dental", 23, 720, 3.90, "/help/dental-claims", "informational"),
    ("ahm contact number", 1, 2900, 0.60, "/contact-us", "navigational"),
    ("ahm extras", 1, 1300, 1.70, "/extras", "navigational"),
    ("physio extras cover", 41, 260, 4.40, "/extras/physio", "commercial"),
    ("health cover for couples", 62, 480, 9.30, "/health-insurance/couples", "commercial"),
    # Near-duplicates of keywords above, so sample mode shows "Merge near-duplicates" at work.
    ("pet insurance dog", 40, 390, 4.20, "/pet-insurance/dogs", "commercial"),
    ("extra cover", 12, 320, 6.40, "/extras", "commercial"),
    ("ahm helth insurance", 3, 170, 3.10, "/", "navigational"),
]


def _ts(now: datetime, days: float) -> str:
    return (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S +00:00")


def _match(value, op: str, target) -> bool:
    if op == "<=":
        return value is not None and value <= target
    if op == ">=":
        return value is not None and value >= target
    if op in ("regex", "not_regex"):
        pat = str(target)
        flags = 0
        if pat.startswith("(?i)"):
            pat, flags = pat[4:], re.IGNORECASE
        hit = re.search(pat, str(value or ""), flags) is not None
        return hit if op == "regex" else not hit
    raise ValueError(f"mock: unsupported filter op {op}")


def _get(item: dict, path: str):
    cur = item
    for part in path.split("."):
        cur = (cur or {}).get(part)
    return cur


def _passes(item: dict, filters) -> bool:
    if not filters:
        return True
    if isinstance(filters[0], str):  # single clause ["field", "op", value]
        return _match(_get(item, filters[0]), filters[1], filters[2])
    ok = _passes(item, filters[0])
    for i in range(1, len(filters), 2):
        nxt = _passes(item, filters[i + 1])
        ok = (ok and nxt) if filters[i] == "and" else (ok or nxt)
    return ok


def ranked_items(target: str) -> list[dict]:
    now = datetime.now(timezone.utc)
    items = []
    for i, (kw, rank, vol, cpc, path, intent) in enumerate(SAMPLE):
        abs_rank = rank + (i % 3) + (1 if rank > 3 else 0)
        ctr = {1: .28, 2: .15, 3: .10, 4: .07, 5: .05}.get(rank, .03 if rank <= 10 else .01 if rank <= 20 else .002)
        age = [2, 3, 4, 6, 8, 12, 16, 21, 35, 95][i % 10]
        items.append({
            "se_type": "google",
            "keyword_data": {
                "se_type": "google",
                "keyword": kw,
                "location_code": 2036,
                "language_code": "en",
                "keyword_info": {
                    "se_type": "google",
                    "last_updated_time": _ts(now, 20 + i % 9),
                    "competition": 0.5,
                    "cpc": cpc,
                    "search_volume": vol,
                },
                "search_intent_info": {"se_type": "google", "main_intent": intent, "foreign_intent": None},
            },
            "ranked_serp_element": {
                "se_type": "google",
                "serp_item": {
                    "se_type": "google",
                    "type": "organic",
                    "rank_group": rank,
                    "rank_absolute": abs_rank,
                    "domain": target,
                    "url": f"https://{target}{path}",
                    "etv": round(vol * ctr, 3),
                },
                "check_url": f"https://www.google.com.au/search?q={kw.replace(' ', '+')}",
                "last_updated_time": _ts(now, age + 0.3),
                "previous_updated_time": _ts(now, age + 30.6),
            },
        })
    return items


LOCATIONS = [
    (2036, "Australia", "AU", [("en", "English")]),
    (2554, "New Zealand", "NZ", [("en", "English")]),
    (2826, "United Kingdom", "GB", [("en", "English")]),
    (2840, "United States", "US", [("en", "English"), ("es", "Spanish")]),
    (2124, "Canada", "CA", [("en", "English"), ("fr", "French")]),
    (2356, "India", "IN", [("en", "English"), ("hi", "Hindi")]),
    (2702, "Singapore", "SG", [("en", "English")]),
]


def _ok(result: list, cost: float = 0.0) -> dict:
    return {"status_code": 20000, "status_message": "Ok.", "cost": cost,
            "tasks": [{"status_code": 20000, "status_message": "Ok.", "cost": cost, "result": result}]}


def respond(endpoint: str, body: list | None) -> dict:
    if endpoint == "dataforseo_labs/locations_and_languages":
        return _ok([
            {"location_code": code, "location_name": name, "country_iso_code": iso, "location_type": "Country",
             "available_languages": [{"language_code": lc, "language_name": ln, "available_sources": ["google"]}
                                     for lc, ln in langs]}
            for code, name, iso, langs in LOCATIONS
        ])
    if endpoint == "appendix/user_data":
        return _ok([{"login": "sample@example.com", "money": {"balance": 48.2}}])
    if endpoint == "dataforseo_labs/google/ranked_keywords/live":
        t = (body or [{}])[0]
        items = [it for it in ranked_items(t["target"]) if _passes(it, t.get("filters"))]
        items.sort(key=lambda it: (it["ranked_serp_element"]["serp_item"]["rank_group"],
                                   -it["keyword_data"]["keyword_info"]["search_volume"]))
        total = len(items)
        offset = int(t.get("offset") or 0)
        items = items[offset: offset + int(t.get("limit") or 100)]
        cost = round(0.012 + 0.00012 * len(items), 5)
        return _ok([{"se_type": "google", "target": t["target"], "location_code": t["location_code"],
                     "language_code": t["language_code"], "total_count": total, "items_count": len(items),
                     "items": items}], cost)
    raise ValueError(f"mock: no sample for {endpoint}")
