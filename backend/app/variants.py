"""Merge near-duplicate keywords: the same search written slightly differently.

Runs after the DataForSEO fetch and before anything is shown or exported. No API calls.

Layer 1, fingerprint. Each keyword is lower-cased, punctuation is stripped (hyphens, slashes and
underscores read as spaces, apostrophes are removed), filler words are dropped (FILLER), each word is
reduced to a rough base form (plurals; "silky" becomes "silk" when "silk" is also a word in the list),
and the words are sorted so word order doesn't matter. Numbers, sizes and prices are kept exactly.
Keywords with the same fingerprint are variants.

Layer 2, RapidFuzz. The groups left after layer 1 are compared with token-sort similarity, only within
candidate groups (same numbers, a shared word or word start). A pair merges only when:
  - the similarity is at least the cutoff (default 90),
  - the numbers are exactly the same ($50 never merges with $100, size 9 never with size 10),
  - the words that differ are a spacing change ("t shirt" / "tshirt") or a close spelling of each
    other, each pair of words also scoring at least the cutoff ("helth" / "health"). An extra word,
    or a different short word ("shirt" / "skirt"), never merges.
  - no pair of words is on the never-merge list (NEVER_MERGE), for example dress / dressing.

In each group the keyword with the highest search volume is kept, ties going to the best position,
in its original wording. The others are listed with the keyword they were merged into.
"""
from __future__ import annotations

import re
from itertools import combinations

from rapidfuzz import fuzz

DEFAULT_CUTOFF = 90
FILLER = {"for", "the", "a", "an", "of", "to"}

# Words that keep their exact form (stemming them would change the meaning).
KEEP_EXACT = {"glasses", "sunglasses", "news", "series", "species", "always", "dressing", "party", "parties",
              "lots", "goods", "clothes", "sales", "arms", "works", "minutes"}
# Word pairs that never merge, even when they look alike.
NEVER_MERGE = {frozenset(p) for p in [
    ("dress", "dressing"), ("shirt", "skirt"), ("boot", "boat"), ("coat", "cost"), ("glass", "glasses"),
    ("men", "women"), ("mens", "womens"), ("male", "female"), ("form", "from"), ("sale", "sales"), ("good", "goods"),
    ("lite", "life"), ("cloth", "clothes"), ("clothing", "clothes"),
]}
_VOWELS = set("aeiou")
_NUM = re.compile(r"\d")


def _tokens(keyword: str) -> list[str]:
    t = str(keyword).lower().replace("’", "'").replace("'", "")
    t = re.sub(r"[-_/]", " ", t)
    t = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", t)  # keep 1.5 and 1,000, drop other dots and commas
    t = re.sub(r"[^\w$%£€.,\s]", " ", t)
    return [w for w in t.split() if w not in FILLER]


def base_form(word: str, vocab: set[str] | None = None) -> str:
    """Rough base form, used only for matching (never shown)."""
    w = word
    if _NUM.search(w) or len(w) <= 3 or w in KEEP_EXACT:
        return w
    if w.endswith("ies") and len(w) > 4:
        w = w[:-3] + "y"
    elif w.endswith(("ches", "shes", "sses", "xes", "zes")):
        w = w[:-2]
    elif w.endswith("s") and not w.endswith(("ss", "us", "is")):
        w = w[:-1]
    # silky -> silk only when "silk" is a word elsewhere in the list (so "party" never becomes "part").
    if vocab is not None and w.endswith("y") and len(w) >= 5 and w[-2] not in _VOWELS and w[:-1] in vocab:
        w = w[:-1]
    return w


def _numbers(words: list[str]) -> tuple[str, ...]:
    return tuple(sorted(w for w in words if _NUM.search(w)))


def _word_pairs_ok(a: list[str], b: list[str], cutoff: float) -> bool:
    """The words only in a, and only in b, are a spacing change or close spellings."""
    if not a or not b:
        return False  # an extra word changes the meaning
    if any(frozenset((x, y)) in NEVER_MERGE for x in a for y in b):
        return False
    if "".join(a) == "".join(b) or "".join(sorted(a)) == "".join(sorted(b)):
        return True
    if len(a) != len(b):
        return False
    used: set[int] = set()
    for x in a:
        best = max(((fuzz.ratio(x, y), j) for j, y in enumerate(b) if j not in used), default=(0, -1))
        if best[0] < cutoff or x[0] != b[best[1]][0] or _NUM.search(x):
            return False
        used.add(best[1])
    return True


class _Groups:
    def __init__(self, n: int):
        self.parent = list(range(n))

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def union(self, a: int, b: int) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[max(ra, rb)] = min(ra, rb)


def _rank(r: dict, i: int) -> tuple:
    pos = r.get("Position")
    return (-(r.get("Search Volume") or 0), pos if pos is not None else 10**6, i)


def merge_variants(rows: list[dict], cutoff: float = DEFAULT_CUTOFF) -> tuple[list[dict], list[dict]]:
    """Return (kept rows in their original order, merged rows).

    Each merged row: {"Merged Keyword", "Kept Keyword", "Reason", "Similarity", "Search Volume",
    "Position", "URL", "Kept Search Volume", "Kept Position"}.
    """
    n = len(rows)
    raw = [_tokens(r["Keyword"]) for r in rows]
    vocab = {w for ws in raw for w in ws}
    words = [[base_form(w, vocab) for w in ws] for ws in raw]
    groups = _Groups(n)

    # Layer 1: same fingerprint.
    first: dict[tuple, int] = {}
    for i, ws in enumerate(words):
        if not ws:
            continue
        fp = tuple(sorted(ws))
        if fp in first:
            groups.union(i, first[fp])
        else:
            first[fp] = i

    # Layer 2: RapidFuzz on one keyword per layer-1 group, within candidate blocks.
    reps = list(first.values())
    blocks: dict[tuple, set[int]] = {}
    for i in reps:
        nums = _numbers(words[i])
        for w in set(words[i]):
            if not _NUM.search(w):
                blocks.setdefault((nums, "w", w), set()).add(i)
                blocks.setdefault((nums, "p", w[:3]), set()).add(i)
    seen: set[tuple[int, int]] = set()
    for members in blocks.values():
        if len(members) < 2 or len(members) > 400:  # a very common word is no use as a block
            continue
        for i, j in combinations(sorted(members), 2):
            if (i, j) in seen:
                continue
            seen.add((i, j))
            a, b = words[i], words[j]
            if _numbers(a) != _numbers(b):
                continue
            score = fuzz.token_sort_ratio(" ".join(a), " ".join(b))
            if score < cutoff:
                continue
            sa, sb = set(a), set(b)
            if _word_pairs_ok([w for w in a if w not in sb], [w for w in b if w not in sa], cutoff):
                groups.union(i, j)

    members: dict[int, list[int]] = {}
    for i in range(n):
        members.setdefault(groups.find(i), []).append(i)

    keep: set[int] = set()
    merged: list[dict] = []
    for idx in members.values():
        best = min(idx, key=lambda i: _rank(rows[i], i))
        keep.add(best)
        fp_best = tuple(sorted(words[best]))
        for i in sorted(idx, key=lambda i: _rank(rows[i], i)):
            if i == best:
                continue
            if tuple(sorted(words[i])) == fp_best:
                why, sim = "Same words (plural, word form, filler word or word order)", 100.0
            else:
                why = "Close spelling or spacing"
                sim = round(fuzz.token_sort_ratio(" ".join(words[i]), " ".join(words[best])), 1)
            r, k = rows[i], rows[best]
            merged.append({
                "Merged Keyword": r["Keyword"], "Kept Keyword": k["Keyword"], "Reason": why, "Similarity": sim,
                "Search Volume": r.get("Search Volume"), "Position": r.get("Position"), "URL": r.get("URL"),
                "Kept Search Volume": k.get("Search Volume"), "Kept Position": k.get("Position"),
            })
    kept = [r for i, r in enumerate(rows) if i in keep]
    return kept, merged


MERGED_COLUMNS = ["Merged Keyword", "Kept Keyword", "Reason", "Similarity", "Search Volume", "Position", "URL",
                  "Kept Search Volume", "Kept Position"]


def apply(rows: list[dict], limit: int, cutoff: float = DEFAULT_CUTOFF) -> tuple[list[dict], list[dict]]:
    """Merge, then keep the first `limit` rows (rows arrive in the API's order: best position first).
    Merged rows whose kept keyword fell past the limit are dropped too."""
    kept, merged = merge_variants(rows, cutoff)
    kept = kept[:limit]
    kept_kw = {r["Keyword"] for r in kept}
    merged = [m for m in merged if m["Kept Keyword"] in kept_kw]
    merged.sort(key=lambda m: (-(m["Kept Search Volume"] or 0), str(m["Kept Keyword"]), -(m["Search Volume"] or 0)))
    return kept, merged
