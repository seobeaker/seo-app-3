from app.variants import apply, base_form, merge_variants


def row(k, vol, pos=5):
    return {"Keyword": k, "Search Volume": vol, "Position": pos, "URL": "https://x.com/"}


def pairs(rows, **kw):
    _, merged = merge_variants(rows, **kw)
    return {m["Merged Keyword"]: m["Kept Keyword"] for m in merged}


def test_base_form():
    assert [base_form(w) for w in ("bags", "ladies", "dresses", "boxes", "glass", "status", "jersey", "$50", "size")] == [
        "bag", "lady", "dress", "box", "glass", "status", "jersey", "$50", "size"]
    assert base_form("silky", {"silk"}) == "silk" and base_form("party", {"part"}) == "party"


def test_layer1_plural_filler_order_punctuation():
    p = pairs([row("xmas gifts $50", 500, 3), row("xmas gift $50", 500, 4), row("xmas gifts for $50", 90),
               row("white silk camisole", 300), row("white silky camisole", 200),
               row("men's tote bags", 100, 6), row("mens tote bag", 100, 2), row("tote bags men", 40)])
    assert p == {"xmas gift $50": "xmas gifts $50", "xmas gifts for $50": "xmas gifts $50",
                 "white silky camisole": "white silk camisole",
                 "men's tote bags": "mens tote bag", "tote bags men": "mens tote bag"}


def test_keeps_highest_volume_then_best_position_in_original_wording():
    kept, merged = merge_variants([row("Red Dresses", 50, 9), row("red dress", 90, 12), row("red-dress", 90, 4)])
    assert [r["Keyword"] for r in kept] == ["red-dress"]
    assert {m["Merged Keyword"] for m in merged} == {"Red Dresses", "red dress"}


def test_layer2_fuzzy_spelling_and_spacing():
    p = pairs([row("health insurance", 900), row("helth insurance", 20),
               row("fitted white t-shirt", 80), row("fitted white tshirt", 70)])
    assert p == {"helth insurance": "health insurance", "fitted white tshirt": "fitted white t-shirt"}
    assert pairs([row("health insurance", 900), row("helth insurance", 20)], cutoff=100) == {}


def test_never_merges():
    rows = [row("gift $50", 9), row("gift $100", 9), row("boots size 9", 9), row("boots size 10", 9),
            row("white shirt", 9), row("white skirt", 9), row("red dress", 9), row("red dressing", 9),
            row("linen pants", 9), row("linen pants sale", 9), row("mens shoes", 9), row("womens shoes", 9),
            row("wine glasses", 9), row("wine glass", 9), row("party dress", 9), row("part dress", 9)]
    assert pairs(rows) == {}


def test_apply_keeps_top_limit_and_drops_orphans():
    rows = [row("red shoes", 9, 1), row("blue shoes", 9, 2), row("black shoes", 9, 3), row("black shoe", 1, 4)]
    kept, merged = apply(rows, limit=2)
    assert [r["Keyword"] for r in kept] == ["red shoes", "blue shoes"] and merged == []
    kept, merged = apply(rows, limit=3)
    assert len(kept) == 3 and merged[0]["Merged Keyword"] == "black shoe"
