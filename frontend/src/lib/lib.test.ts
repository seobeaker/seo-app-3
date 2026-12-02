import { describe, expect, it } from "vitest";
import type { KeywordRow } from "../types";
import { ageClass, bucketShort, clampCutoff, cleanDomain, mergeLabel, filterRows, parseTerms, posClass, sortRows } from "./lib";

const r = (Keyword: string, Position: number | null, vol: number): KeywordRow => ({
  Domain: "x.com", Country: "Australia", Keyword, Position, "Abs Position": Position, Bucket: "Position 21-50",
  "Search Volume": vol, "CPC (USD)": 0, URL: `https://x.com/${Keyword}`, "ETV (USD)": 0, "Rank Checked (UTC)": null,
  "Days Old": null, "Rank Checked Before": null, "Volume Data Updated": null, "Search Intent": null,
});

describe("lib", () => {
  it("clamps the near-duplicate cutoff", () => {
    expect([clampCutoff(95), clampCutoff("70"), clampCutoff(120), clampCutoff(""), clampCutoff("abc"), clampCutoff(88.6)])
      .toEqual([95, 80, 100, 90, 90, 89]);
  });
  it("labels merging", () => {
    expect(mergeLabel({ merge_variants: true }, 1)).toBe("1 variant merged");
    expect(mergeLabel({ merge_variants: true }, 1200)).toBe("1,200 variants merged");
    expect(mergeLabel({})).toBe("Near-duplicates kept");
  });
  it("parses brand terms", () => {
    expect(parseTerms(" ahm, ahm.com.au ,, ahm ")).toEqual(["ahm", "ahm.com.au"]);
  });
  it("cleans domains", () => {
    expect(cleanDomain("https://www.AHM.com.au/health")).toBe("ahm.com.au");
  });
  it("shortens bucket labels", () => {
    expect(bucketShort("Top 3 (Position 1-3)")).toEqual(["Top 3", "b1"]);
    expect(bucketShort("Unknown")[0]).toBe("Unknown");
  });
  it("colours age and position like the Excel file", () => {
    expect([ageClass(5), ageClass(60), ageClass(120), ageClass(null)]).toEqual(["age-ok", "age-mid", "age-old", ""]);
    expect([posClass(3), posClass(15), posClass(40)]).toEqual(["pos-top", "pos-p2", ""]);
  });
  it("sorts numbers with blanks last and filters", () => {
    const rows = [r("b", 5, 10), r("a", null, 30), r("c", 1, 20)];
    expect(sortRows(rows, "Position", 1).map((x) => x.Keyword)).toEqual(["c", "b", "a"]);
    expect(sortRows(rows, "Search Volume", -1).map((x) => x.Keyword)).toEqual(["a", "c", "b"]);
    expect(sortRows(rows, "Keyword", 1).map((x) => x.Keyword)).toEqual(["a", "b", "c"]);
    expect(filterRows(rows, "B").map((x) => x.Keyword)).toEqual(["b"]);
  });
});
