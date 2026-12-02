from datetime import datetime

from app import analysis as a
from app.mock import ranked_items


def row(kw, pos=1, vol=100, url="https://x.com/", intent="informational"):
    return {"Keyword": kw, "Position": pos, "Abs Position": pos + 1, "Bucket": a.bucket_for(pos),
            "Search Volume": vol, "URL": url, "ETV (USD)": 1.0, "Days Old": 3, "Search Intent": intent}


def test_abs_buckets():
    assert [a.abs_bucket_for(x) for x in (1, 4, 11, 21, 51, 101, None)] == [
        "Abs Position 1-3", "Abs Position 4-10", "Abs Position 11-20", "Abs Position 21-50",
        "Abs Position 51-100", "Abs Position 100+", "Unknown"]


def test_bucket_labels_match_notebook():
    assert a.bucket_for(1) == "Top 3 (Position 1-3)"
    assert a.bucket_for(4) == "Page 1 (Position 4-10)"
    assert a.bucket_for(20) == "Page 2 (Position 11-20)"
    assert a.bucket_for(50) == "Position 21-50"
    assert a.bucket_for(100) == "Position 51-100"
    assert a.bucket_for(101) == "Position 100+"
    assert a.bucket_for(None) == "Unknown"


def test_clean_domain():
    assert a.clean_domain("https://www.AHM.com.au/health?x=1") == "ahm.com.au"


def test_brand_pattern():
    p, terms, warn = a.build_brand_pattern("ahm, ahm.com.au, , ahm")
    assert p == "(?i)(ahm\\.com\\.au|ahm)" and terms == ["ahm.com.au", "ahm"] and warn is None
    assert a.build_brand_pattern("  ") == (None, [], None)
    assert a.build_brand_pattern(["x" * 1200])[2]


def test_flatten_columns_dates_and_intent():
    now = datetime(2026, 12, 2, 12, 0)
    items = ranked_items("ahm.com.au")
    rows = a.flatten(items, "ahm.com.au", "Australia", now=now)
    assert list(rows[0].keys()) == a.KEYWORD_COLUMNS
    assert [r["Position"] for r in rows] == sorted(r["Position"] for r in rows)
    r = next(x for x in rows if x["Keyword"] == "extras cover")
    assert r["Country"] == "Australia" and r["Bucket"] == "Top 3 (Position 1-3)"
    assert r["URL"] == "https://ahm.com.au/extras" and r["Search Intent"] == "commercial"
    assert r["Days Old"] >= 0 and len(r["Rank Checked (UTC)"]) == 16 and r["Rank Checked Before"]


def test_flatten_without_intent_and_nulls():
    rows = a.flatten([{"keyword_data": {"keyword": "x"}, "ranked_serp_element": None}], "d.com", "AU")
    assert rows[0]["Search Intent"] is None and rows[0]["Position"] is None and rows[0]["Search Volume"] == 0
    assert a.summarize(rows)["intent_available"] is False


def test_summary():
    rows = [row("a b", 1, 100), row("c d", 5, 300), row("e", 15, 200)]
    s = a.summarize(rows)
    assert s["total_keywords"] == 3 and s["avg_position"] == 7.0 and s["total_search_volume"] == 600
    assert {b["bucket"]: b["count"] for b in s["buckets"]}["Top 3 (Position 1-3)"] == 1
    # row() sets Abs Position = Position + 1 -> 2, 6, 16
    assert s["avg_abs_position"] == 8.0
    assert {b["bucket"]: b["count"] for b in s["abs_buckets"]} == {
        "Abs Position 1-3": 1, "Abs Position 4-10": 1, "Abs Position 11-20": 1, "Abs Position 21-50": 0,
        "Abs Position 51-100": 0, "Abs Position 100+": 0}
    assert s["intent_available"] and s["intents"][0] == {"intent": "informational", "count": 3}


def test_split_keywords_pads_columns():
    h, data = a.split_keywords([row("how to buy shoes"), row("shoes")])
    assert h == ["Keyword", "Word 1", "Word 2", "Word 3", "Word 4"]
    assert data[1] == ["shoes", "shoes", None, None, None]


def test_ngrams_count_only():
    rows = [row("buy running shoes", 2, 100), row("best running shoes", 6, 300), row("shoes", 10, 50)]
    uni = {x["phrase"]: x for x in a.ngram_table(rows, 1)}
    assert uni["shoes"] == {"phrase": "shoes", "count": 3}
    bi = a.ngram_table(rows, 2)
    assert bi[0] == {"phrase": "running shoes", "count": 2}
    assert a.ngram_table(rows, 3)[0]["count"] == 1


def test_faq_first_word_and_duplicates():
    rows = [row("how to buy"), row("doctor near me"), row("How  to buy"), row("is it worth it")]
    f = a.faq_table(rows)
    assert [x["Is FAQ"] for x in f] == [True, False, True, True]
    assert [x["Original/Duplicate"] for x in f] == ["Original", "Original", "Duplicate", "Original"]
    assert set(f[0]) == {"Keyword", "Is FAQ", "Original/Duplicate", "Position", "Abs Position", "Bucket",
                         "Search Volume"}


def test_clusters_shared_words():
    rows = [row("buy running shoes", 3, 100, "https://x.com/a"), row("best running shoes", 1, 300, "https://x.com/b"),
            row("trail running shoes", 7, 50), row("red dress", 2, 80), row("blue dress", 4, 70), row("umbrella", 9, 10)]
    t = {c["Cluster Topic"]: c for c in a.cluster_table(rows)}
    assert t["running shoes"]["Keywords in Cluster"] == 3 and t["running shoes"]["Total Search Volume"] == 450
    assert t["running shoes"]["Best-ranking URL"] == "https://x.com/b" and t["running shoes"]["Best Position"] == 1
    assert t["dress"]["Keywords in Cluster"] == 2
    assert t[a.OTHER_CLUSTER]["Keywords in Cluster"] == 1
    assert list(t)[-1] == a.OTHER_CLUSTER


def test_clusters_skip_words_in_most_keywords():
    rows = [row(k) for k in ["travel insurance", "travel insurance quote", "pet insurance", "pet insurance dog",
                             "car insurance", "cheap car insurance", "home insurance", "life insurance",
                             "health insurance", "health insurance quote"]]
    labels = set(a.cluster_keywords(rows).values())
    assert "insurance" not in labels and {"pet insurance", "travel insurance", "car insurance"} <= labels


def test_workbook_tab_names():
    run = {"params": {"domain": "ahm.com.au", "location_name": "Australia", "language_code": "en",
                      "max_position": 20, "brand_mode": "nonbranded", "brand_terms": ["ahm"]},
           "rows": a.flatten(ranked_items("ahm.com.au"), "ahm.com.au", "Australia"), "cost": 0.02,
           "fetched_at": "2026-12-02T01:00:00+00:00"}
    run["summary"] = a.summarize(run["rows"])
    tabs = a.workbook_tables(run)
    assert [t["name"] for t in tabs] == ["Summary", "Keywords", "Split Keywords", "Unique Words", "Bigram",
                                         "Trigram", "FAQ Keywords", "Clusters", "Merged Variants"]
    kw = tabs[1]
    assert kw["headers"][-1] == "Search Intent" and kw["rows"][0][-1] in {"Navigational", "Commercial",
                                                                           "Informational", "Transactional"}
    summary = dict((k, v) for k, v in tabs[0]["rows"])
    assert summary["Position Range"] == "1-20" and summary["Brand Filter"] == "Non-branded only"
    assert isinstance(summary["Average Abs Position"], float) and "ABS POSITION BREAKDOWN" in summary
    assert tabs[3]["headers"] == ["Word", "Count"] and tabs[4]["headers"] == ["Bigram", "Count"]
    assert tabs[5]["headers"] == ["Trigram", "Count"]
