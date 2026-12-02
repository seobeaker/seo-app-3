"""Pure functions: flatten Ranked Keywords items into rows, and build every workbook tab.

The column names and bucket labels follow the Domain Keyword Ranking (v8) Colab notebook, and the
splitter tabs follow the Keyword Splitter notebook, so the Excel file looks like the ones you already use.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from statistics import median
from typing import Iterable

from .variants import MERGED_COLUMNS

# ---------------------------------------------------------------------------
# Keywords tab
# ---------------------------------------------------------------------------
KEYWORD_COLUMNS = [
    "Domain", "Country", "Keyword", "Position", "Abs Position", "Bucket", "Search Volume", "CPC (USD)", "URL",
    "ETV (USD)", "Rank Checked (UTC)", "Days Old", "Rank Checked Before", "Volume Data Updated", "Search Intent",
]

BUCKETS = [
    "Top 3 (Position 1-3)", "Page 1 (Position 4-10)", "Page 2 (Position 11-20)",
    "Position 21-50", "Position 51-100", "Position 100+",
]

ABS_BUCKETS = [
    ("Abs Position 1-3", 3), ("Abs Position 4-10", 10), ("Abs Position 11-20", 20),
    ("Abs Position 21-50", 50), ("Abs Position 51-100", 100), ("Abs Position 100+", None),
]

INTENTS = ["informational", "navigational", "commercial", "transactional"]

# Same starters as the Keyword Splitter notebook. Matched on the first WORD, so "doctor" is not a question.
FAQ_STARTERS = ("how", "what", "is", "do", "where", "can", "who", "when", "why", "does", "are")


def clean_domain(raw: str) -> str:
    d = (raw or "").strip().lower()
    d = re.sub(r"^[a-z]+://", "", d)
    d = d.split("/")[0].split("?")[0].split("#")[0]
    if d.startswith("www."):
        d = d[4:]
    return d


def bucket_for(rank: int | None) -> str:
    if rank is None:
        return "Unknown"
    if rank <= 3:
        return BUCKETS[0]
    if rank <= 10:
        return BUCKETS[1]
    if rank <= 20:
        return BUCKETS[2]
    if rank <= 50:
        return BUCKETS[3]
    if rank <= 100:
        return BUCKETS[4]
    return BUCKETS[5]


def abs_bucket_for(rank_abs: int | None) -> str:
    if rank_abs is None:
        return "Unknown"
    for label, top in ABS_BUCKETS:
        if top is None or rank_abs <= top:
            return label
    return ABS_BUCKETS[-1][0]


def parse_dfs_time(raw: str | None) -> tuple[str | None, datetime | None]:
    """DataForSEO timestamps look like "2025-06-12 04:50:58 +00:00". Returns (display, naive UTC datetime)."""
    if not raw:
        return None, None
    try:
        cleaned = str(raw).split(" +")[0].split(" -")[0].strip()
        dt = datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%Y-%m-%d %H:%M"), dt
    except ValueError:
        return str(raw), None


def build_brand_pattern(terms_raw: str | list[str] | None) -> tuple[str | None, list[str], str | None]:
    """Comma separated brand terms -> one case-insensitive RE2 pattern (substring match, dots literal).

    Returns (pattern_or_None, cleaned_terms, warning_or_None).
    """
    if isinstance(terms_raw, list):
        terms = [t.strip() for t in terms_raw]
    else:
        terms = [t.strip() for t in (terms_raw or "").split(",")]
    terms = sorted({t for t in terms if t}, key=lambda t: (-len(t), t))
    if not terms:
        return None, [], None
    pattern = "(?i)(" + "|".join(re.escape(t) for t in terms) + ")"
    warning = None
    if len(pattern) > 1000:
        warning = f"The brand pattern is {len(pattern)} characters and DataForSEO allows 1000. Remove some terms."
    return pattern, terms, warning


def flatten(items: Iterable[dict] | None, domain: str, location_name: str, now: datetime | None = None) -> list[dict]:
    """Turn Ranked Keywords `items` into rows keyed by KEYWORD_COLUMNS."""
    now = (now or datetime.now(timezone.utc)).replace(tzinfo=None)
    rows = []
    for it in items or []:
        kd = it.get("keyword_data") or {}
        ki = kd.get("keyword_info") or {}
        rse = it.get("ranked_serp_element") or {}
        se = rse.get("serp_item") or {}
        intent_info = kd.get("search_intent_info") or {}

        # Rank lives at ranked_serp_element.serp_item. rank_group = organic position, rank_absolute = among all elements.
        rank_group = se.get("rank_group")
        rank_abs = se.get("rank_absolute")
        rank = rank_group if rank_group is not None else rank_abs

        checked, checked_dt = parse_dfs_time(rse.get("last_updated_time"))
        before, _ = parse_dfs_time(rse.get("previous_updated_time"))
        vol_updated, _ = parse_dfs_time(ki.get("last_updated_time"))

        intent = intent_info.get("main_intent")
        rows.append({
            "Domain": domain,
            "Country": location_name,
            "Keyword": kd.get("keyword") or "",
            "Position": rank,
            "Abs Position": rank_abs,
            "Bucket": bucket_for(rank),
            "Search Volume": ki.get("search_volume") or 0,
            "CPC (USD)": ki.get("cpc") or 0.0,
            "URL": se.get("url"),
            "ETV (USD)": se.get("etv") or 0.0,
            "Rank Checked (UTC)": checked,
            "Days Old": (now - checked_dt).days if checked_dt else None,
            "Rank Checked Before": before,
            "Volume Data Updated": vol_updated,
            "Search Intent": intent.lower() if isinstance(intent, str) and intent else None,
        })
    # Best rank first, then highest volume (the request asks for the same order).
    rows.sort(key=lambda r: (r["Position"] if r["Position"] is not None else 10**6, -(r["Search Volume"] or 0)))
    return rows


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def summarize(rows: list[dict]) -> dict:
    positions = [r["Position"] for r in rows if r["Position"] is not None]
    abs_positions = [r["Abs Position"] for r in rows if r.get("Abs Position") is not None]
    abs_buckets = Counter(abs_bucket_for(a) for a in abs_positions)
    vols = [r["Search Volume"] or 0 for r in rows]
    ages = [r["Days Old"] for r in rows if r["Days Old"] is not None]
    buckets = Counter(r["Bucket"] for r in rows)
    intents = Counter(r["Search Intent"] for r in rows if r["Search Intent"])
    return {
        "total_keywords": len(rows),
        "best_position": min(positions) if positions else None,
        "worst_position": max(positions) if positions else None,
        "avg_position": _avg(positions),
        "avg_abs_position": _avg(abs_positions),
        "median_position": median(positions) if positions else None,
        "avg_search_volume": round(sum(vols) / len(vols)) if vols else 0,
        "total_search_volume": sum(vols),
        "total_etv": round(sum(r["ETV (USD)"] or 0 for r in rows), 2),
        "freshness": {
            "newest_days": min(ages) if ages else None,
            "oldest_days": max(ages) if ages else None,
            "median_days": int(median(ages)) if ages else None,
            "within_30": sum(1 for a in ages if a <= 30),
            "days_31_90": sum(1 for a in ages if 30 < a <= 90),
            "over_90": sum(1 for a in ages if a > 90),
        },
        "buckets": [{"bucket": b, "count": buckets.get(b, 0)} for b in BUCKETS],
        "abs_buckets": [{"bucket": b, "count": abs_buckets.get(b, 0)} for b, _ in ABS_BUCKETS],
        "intents": [{"intent": i, "count": intents.get(i, 0)} for i in INTENTS],
        "intent_available": bool(intents),
    }


# ---------------------------------------------------------------------------
# Splitter tabs
# ---------------------------------------------------------------------------
def words_of(keyword: str) -> list[str]:
    return [w for w in keyword.lower().strip().split() if w]


def split_keywords(rows: list[dict]) -> tuple[list[str], list[list]]:
    """Split Keywords tab: Keyword, Word 1..N (one keyword per row)."""
    split = [str(r["Keyword"]).split() for r in rows]
    n = max((len(s) for s in split), default=0)
    headers = ["Keyword"] + [f"Word {i + 1}" for i in range(n)]
    data = [[r["Keyword"]] + s + [None] * (n - len(s)) for r, s in zip(rows, split)]
    return headers, data


def ngram_table(rows: list[dict], n: int) -> list[dict]:
    """Count every n-word phrase (lower case) across keywords, most frequent first.

    A phrase that appears twice in one keyword counts twice, as in the splitter notebook.
    """
    count: Counter[str] = Counter()
    for r in rows:
        w = words_of(str(r["Keyword"]))
        for i in range(len(w) - n + 1):
            count[" ".join(w[i:i + n])] += 1
    out = [{"phrase": g, "count": c} for g, c in count.items()]
    out.sort(key=lambda x: (-x["count"], x["phrase"]))
    return out


def is_faq(keyword: str) -> bool:
    w = words_of(keyword)
    return bool(w) and w[0] in FAQ_STARTERS


def faq_table(rows: list[dict]) -> list[dict]:
    """All keywords, flagged FAQ or not, Original/Duplicate (first occurrence wins), with rank data."""
    seen: set[str] = set()
    out = []
    for r in rows:
        k = " ".join(words_of(str(r["Keyword"])))
        dup = k in seen
        seen.add(k)
        out.append({
            "Keyword": r["Keyword"], "Is FAQ": is_faq(str(r["Keyword"])),
            "Original/Duplicate": "Duplicate" if dup else "Original",
            "Position": r["Position"], "Abs Position": r["Abs Position"], "Bucket": r["Bucket"],
            "Search Volume": r["Search Volume"],
        })
    return out


# ---------------------------------------------------------------------------
# Clusters (shared words, no API call)
# ---------------------------------------------------------------------------
STOPWORDS = set(FAQ_STARTERS) | {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "at", "by", "for", "from", "with", "without", "vs",
    "versus", "my", "your", "our", "i", "me", "you", "it", "its", "this", "that", "be", "am", "was", "were",
    "will", "should", "could", "would", "which", "much", "many", "get", "need", "there", "near", "s", "&", "-",
}
OTHER_CLUSTER = "Other (no shared words)"


def _content_tokens(keyword: str) -> list[str]:
    toks = [re.sub(r"[^\w.'-]", "", w) for w in words_of(keyword)]
    out: list[str] = []
    for t in toks:
        if t and t not in STOPWORDS and t not in out:
            out.append(t)
    return out


def cluster_keywords(rows: list[dict], max_share: float = 0.4) -> dict[int, str]:
    """Assign each row index a cluster label by greedy shared-word matching.

    Candidates are single content words and adjacent pairs of content words. Words that appear in more than
    `max_share` of all keywords (like "insurance" on an insurance site) are too broad to be a cluster on their
    own, but can still be part of a pair ("travel insurance"). Each round takes the candidate that covers the
    most still-unassigned keywords (pairs win ties), until no candidate covers two or more.
    """
    n = len(rows)
    toks = [_content_tokens(str(r["Keyword"])) for r in rows]
    cands: list[dict[str, bool]] = []
    df: Counter[str] = Counter()
    for t in toks:
        c: dict[str, bool] = {}
        for w in t:
            c[w] = False
        for a, b in zip(t, t[1:]):
            c[f"{a} {b}"] = True
        cands.append(c)
        df.update(c.keys())
    too_broad = {g for g, f in df.items() if n >= 10 and f > max_share * n}

    labels: dict[int, str] = {}
    unassigned = set(range(n))
    while True:
        cover: defaultdict[str, list[int]] = defaultdict(list)
        for i in unassigned:
            for g in cands[i]:
                if g not in too_broad:
                    cover[g].append(i)
        best = None
        best_key = None
        for g, idx in cover.items():
            if len(idx) < 2:
                continue
            pair = " " in g
            key = (len(idx) * (1.25 if pair else 1.0), pair, sum(rows[i]["Search Volume"] or 0 for i in idx), g)
            if best_key is None or key > best_key:
                best, best_key = g, key
        if best is None:
            break
        for i in cover[best]:
            labels[i] = best
            unassigned.discard(i)
    for i in unassigned:
        labels[i] = OTHER_CLUSTER
    return labels


def cluster_table(rows: list[dict]) -> list[dict]:
    labels = cluster_keywords(rows)
    groups: defaultdict[str, list[dict]] = defaultdict(list)
    for i, r in enumerate(rows):
        groups[labels[i]].append(r)
    out = []
    for label, members in groups.items():
        ranked = [m for m in members if m["Position"] is not None]
        best = min(ranked, key=lambda m: (m["Position"], -(m["Search Volume"] or 0))) if ranked else members[0]
        by_vol = sorted(members, key=lambda m: -(m["Search Volume"] or 0))
        names = [m["Keyword"] for m in by_vol[:25]]
        out.append({
            "Cluster Topic": label,
            "Keywords in Cluster": len(members),
            "Total Search Volume": sum(m["Search Volume"] or 0 for m in members),
            "Avg Position": _avg([m["Position"] for m in ranked]),
            "Best Position": best["Position"],
            "Best-ranking URL": best["URL"],
            "Best-ranking Keyword": best["Keyword"],
            "Cluster Keywords": "; ".join(names) + (f"; +{len(members) - 25} more" if len(members) > 25 else ""),
        })
    out.sort(key=lambda c: (c["Cluster Topic"] == OTHER_CLUSTER, -c["Total Search Volume"], c["Cluster Topic"]))
    return out


# ---------------------------------------------------------------------------
# Whole workbook as plain tables (used for the in-app preview and the .xlsx)
# ---------------------------------------------------------------------------
def summary_pairs(run: dict) -> list[list]:
    p, s = run["params"], run["summary"]
    f = s["freshness"]
    cutoff = p.get("max_position")
    brand = {"all": "All keywords (no brand filter)", "nonbranded": "Non-branded only",
             "branded": "Branded only"}.get(p.get("brand_mode", "all"), p.get("brand_mode"))
    rows: list[list] = [
        ["Domain", p["domain"]],
        ["Country", p["location_name"]],
        ["Language", p.get("language_name") or p["language_code"]],
        ["Position Range", "All positions" if not cutoff else f"1-{cutoff}"],
        ["Brand Filter", brand],
        ["Brand Terms", ", ".join(p.get("brand_terms") or []) or "(none)"],
        ["Fetched (UTC)", (run.get("fetched_at") or "")[:16].replace("T", " ")],
        ["API Cost (USD)", round(run.get("cost") or 0, 4)],
        ["", ""],
        ["KEYWORD STATISTICS", ""],
        ["Total Keywords Found", s["total_keywords"]],
        ["Best Position", s["best_position"]],
        ["Worst Position", s["worst_position"]],
        ["Average Position", s["avg_position"]],
        ["Average Abs Position", s["avg_abs_position"]],
        ["Average Search Volume", s["avg_search_volume"]],
        ["Total Search Volume", s["total_search_volume"]],
        ["Total ETV (USD)", s["total_etv"]],
        ["", ""],
        ["DATA FRESHNESS (rank check age)", ""],
    ]
    if f["median_days"] is not None:
        rows += [
            ["Newest rank check", f"{f['newest_days']} days ago"],
            ["Oldest rank check", f"{f['oldest_days']} days ago"],
            ["Median age", f"{f['median_days']} days ago"],
            ["Checked within 30 days", f["within_30"]],
            ["Checked 31-90 days ago", f["days_31_90"]],
            ["Over 90 days old", f["over_90"]],
        ]
    else:
        rows.append(["No timestamps returned", ""])
    rows += [["", ""], ["POSITION BREAKDOWN", ""]]
    rows += [[b["bucket"], b["count"]] for b in s["buckets"] if b["count"]]
    rows += [["", ""], ["ABS POSITION BREAKDOWN", ""]]
    rows += [[b["bucket"], b["count"]] for b in s["abs_buckets"] if b["count"]]
    rows += [["", ""], ["SEARCH INTENT", ""]]
    if s["intent_available"]:
        rows += [[i["intent"].capitalize(), i["count"]] for i in s["intents"]]
    else:
        rows.append(["Not returned by DataForSEO for this fetch", ""])
    rows += [["", ""], ["NEAR-DUPLICATE MERGING", ""]]
    if p.get("merge_variants"):
        rows += [
            ["Merge near-duplicates", f"On (similarity cutoff {p.get('fuzzy_cutoff', 90)})"],
            ["Rows fetched", s.get("fetched_rows", s["total_keywords"])],
            ["Variants merged", s.get("merged_variants", 0)],
            ["Keywords kept", s["total_keywords"]],
        ]
    else:
        rows.append(["Merge near-duplicates", "Off"])
    return rows


def workbook_tables(run: dict) -> list[dict]:
    """Every tab as {name, headers, rows, numeric (column indexes)}."""
    rows = run["rows"]
    kw_rows = [[r[c] if c != "Search Intent" or not r[c] else r[c].capitalize() for c in KEYWORD_COLUMNS] for r in rows]
    split_h, split_rows = split_keywords(rows)

    def ngram(n: int, label: str) -> dict:
        t = ngram_table(rows, n)
        return {"name": {1: "Unique Words", 2: "Bigram", 3: "Trigram"}[n],
                "headers": [label, "Count"],
                "rows": [[x["phrase"], x["count"]] for x in t],
                "numeric": [1]}

    faq = faq_table(rows)
    faq_cols = ["Keyword", "Is FAQ", "Original/Duplicate", "Position", "Abs Position", "Bucket", "Search Volume"]
    clusters = cluster_table(rows)
    cl_cols = ["Cluster Topic", "Keywords in Cluster", "Total Search Volume", "Avg Position", "Best Position",
               "Best-ranking URL", "Best-ranking Keyword", "Cluster Keywords"]
    return [
        {"name": "Summary", "headers": ["Metric", "Value"], "rows": summary_pairs(run), "numeric": []},
        {"name": "Keywords", "headers": KEYWORD_COLUMNS, "rows": kw_rows, "numeric": [3, 4, 6, 7, 9, 11]},
        {"name": "Split Keywords", "headers": split_h, "rows": split_rows, "numeric": []},
        ngram(1, "Word"),
        ngram(2, "Bigram"),
        ngram(3, "Trigram"),
        {"name": "FAQ Keywords", "headers": faq_cols, "rows": [[f[c] for c in faq_cols] for f in faq],
         "numeric": [3, 4, 6]},
        {"name": "Clusters", "headers": cl_cols, "rows": [[c[k] for k in cl_cols] for c in clusters],
         "numeric": [1, 2, 3, 4]},
        {"name": "Merged Variants", "headers": MERGED_COLUMNS,
         "rows": [[m.get(c) for c in MERGED_COLUMNS] for m in run.get("merged") or []], "numeric": [3, 4, 5, 7, 8]},
    ]
