# How seo-app-3 works

## DataForSEO calls

| When | Endpoint | Cost |
| --- | --- | --- |
| Country list (cached 30 days) | `GET /v3/dataforseo_labs/locations_and_languages` | free |
| Test connection | `GET /v3/appendix/user_data` | free |
| Fetch keywords | `POST /v3/dataforseo_labs/google/ranked_keywords/live` | per request + per keyword |

The Fetch request is the same one the v8 notebook sends:

```json
[{
  "target": "ahm.com.au", "location_code": 2036, "language_code": "en", "limit": 1000,
  "order_by": ["ranked_serp_element.serp_item.rank_group,asc", "keyword_data.keyword_info.search_volume,desc"],
  "item_types": ["organic"],
  "filters": [["ranked_serp_element.serp_item.rank_group", "<=", 100], "and",
              ["keyword_data.keyword", "not_regex", "(?i)(ahm\\.com\\.au|ahm)"]]
}]
```

With **Merge near-duplicates** on (the default), a second request with `"offset": 1000, "limit": 300`
follows when `total_count` is over 1,000, so about 1,300 rows go into the merge and the top 1,000
kept keywords come out. The cost of both requests is added together.

Brand terms are regex-escaped and matched anywhere in the keyword, so `ahm` also catches words that
contain it. The pattern must stay under 1,000 characters.

## Field mapping (Keywords tab)

| Column | Source |
| --- | --- |
| Position | `ranked_serp_element.serp_item.rank_group` (falls back to `rank_absolute`) |
| Abs Position | `ranked_serp_element.serp_item.rank_absolute` |
| Search Volume, CPC | `keyword_data.keyword_info.search_volume`, `.cpc` |
| URL, ETV | `ranked_serp_element.serp_item.url`, `.etv` |
| Rank Checked, Rank Checked Before | `ranked_serp_element.last_updated_time`, `.previous_updated_time` |
| Volume Data Updated | `keyword_data.keyword_info.last_updated_time` |
| Days Old | now minus Rank Checked |
| Search Intent | `keyword_data.search_intent_info.main_intent` |

**Not yet checked against a live response:** that `search_intent_info.main_intent` comes back in
Ranked Keywords results. If it doesn't, the column stays blank, the app says so, and no extra paid
call is made. The first real fetch will show which it is.

## Analysis (no API calls)

- **Near-duplicate merging** (`backend/app/variants.py`) runs first, so every count, chart and tab
  uses the merged list. Layer 1 is an exact fingerprint (lower case, no punctuation, no filler words,
  base forms, words sorted, numbers kept as they are). Layer 2 is RapidFuzz `token_sort_ratio` on one
  keyword per layer-1 group, compared only inside blocks that share the same numbers and a word or
  word start, and accepted only when the differing words are a spacing change or close spellings that
  also pass the cutoff. Groups are joined with union-find. The kept keyword is the highest search
  volume, then the best position. Removed rows go to the Merged Variants tab.
- **Split Keywords, Unique Words, Bigram, Trigram** follow the Keyword Splitter notebook. Words are
  lower-cased and split on spaces, and each word or phrase gets a Count (every appearance counts).
- **Summary** adds Average Abs Position under keyword statistics and an Abs Position breakdown
  (1-3, 4-10, 11-20, 21-50, 51-100, 100+) under the Position breakdown.
- **FAQ Keywords** lists every keyword. Is FAQ uses the notebook's starter words, but checks the first
  whole word, so "doctor" no longer counts as a "do" question. Original/Duplicate marks a repeat of an
  earlier keyword (ignoring case and extra spaces). DataForSEO normally returns each keyword once per
  domain, so expect almost all Original.
- **Clusters** group keywords by shared words. Common filler words (the, for, how, what...) are ignored.
  A word found in more than 40% of all keywords (like "insurance" on an insurance site) is too broad to
  be a cluster alone but can be part of a two-word cluster ("travel insurance"). Each round picks the
  word or word pair shared by the most remaining keywords, until nothing is shared by two or more.
  Leftovers go in "Other (no shared words)". It's simple word matching, not AI.

## Storage

`./data/app.db` (SQLite, git-ignored) holds the saved login, the API cache, the spend log, and every
fetch, so the results and the export survive a restart.

## Left out on purpose

Question grouping and the cannibalization check.
