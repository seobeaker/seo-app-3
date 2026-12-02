# Search Lab: Domain Keyword Ranking (seo-app-3)

See every keyword a domain ranks for in one country, then download one Excel workbook that also
splits and analyses those keywords. It combines your two Colab notebooks (Domain Keyword Ranking v8
and the Keyword Splitter) in one app, in the Search Lab theme.

![Screenshot (sample data)](docs/screenshot.png)

- **Ranking:** pick a country and language, enter a domain, choose a rank cutoff (top 3, 10, 20, 50,
  100 or all) and a brand filter (all, non-branded or branded, using your brand terms). The app pulls
  up to 1,000 keywords from the DataForSEO Labs **Ranked Keywords** endpoint. Both filters run on the
  DataForSEO side, so the 1,000 are keywords that really meet them. You see summary cards, a
  position-bucket breakdown, a search-intent split and the full table.
- **Merge near-duplicates (on by default):** plural and singular versions, word order, filler words
  and close spellings of the same search count as one keyword ("xmas gifts $50" and "xmas gift for
  $50"). See [Near-duplicate merging](#near-duplicate-merging) below.
- **Export:** one `.xlsx` with 9 tabs: Summary, Keywords, Split Keywords, Unique Words, Bigram,
  Trigram, FAQ Keywords, Clusters and Merged Variants. The Export page previews each tab first.
- **Settings:** your DataForSEO API login and password, with a free **Test connection** button.

Tech: Python FastAPI + httpx + SQLite + openpyxl for the backend, React + TypeScript + Vite for the
frontend, Caddy in Docker. The same setup as seo-app-1 and seo-app-2.

## 1. Start it (Docker, simplest)

Open Docker Desktop first, then in Terminal:

```bash
cd ~/Documents/SEO_Apps          # or wherever you keep the apps
git clone https://github.com/seobeaker/seo-app-3.git
cd seo-app-3
docker compose up -d --build
```

Open **http://localhost:8082**. It uses 8082 so it can run next to seo-app-1 (8080) and
seo-app-2 (8081). After the first build you can start and stop it from Docker Desktop.

## 2. Add your DataForSEO login

Open the **Settings** page (the gear icon), paste your **API** login and **API** password from
https://app.dataforseo.com/api-access, press **Test connection** (free), then **Save**.

The login is saved only in `./data/app.db` on your computer. It is never committed to GitHub and the
browser never receives the password back. You don't need a `.env` file for this. If you prefer the
apps 1 and 2 way, `cp .env.example .env` and fill in `DATAFORSEO_LOGIN` / `DATAFORSEO_PASSWORD`;
a login saved on the Settings page takes priority.

To click around for free first, create `.env` with `DATAFORSEO_MOCK=true` and run
`docker compose up -d --build` again. The app then uses built-in sample data for whatever domain you
type and shows a yellow "Sample data mode" badge.

## 3. Cost

- About **$0.012 per fetch plus $0.00012 per keyword returned**, so at most about $0.13 for 1,000
  keywords. Check https://dataforseo.com/pricing for current rates.
- The real cost of every fetch is read from the DataForSEO response and shown next to the results.
- The same fetch within 7 days comes from the local cache for $0. Tick "Ignore the cache" to pay
  for fresh data.
- A daily cap (default $2, `DAILY_SPEND_CAP_USD` in `.env`) blocks fetches once it would be passed.
- With **Merge near-duplicates** on, the app asks for up to 1,300 keywords so that about 1,000 are
  left after merging. One DataForSEO request returns at most 1,000, so the extra 300 come from a
  second request that costs at most about **$0.05** more ($0.012 + 300 × $0.00012 = $0.048). It is
  only sent when the domain has more than 1,000 matching keywords. Turn merging off to skip it.
- Search intent, merging and the analysis tabs make no extra API calls. Clickstream data is not used.

## The Excel tabs

| Tab | What's in it |
| --- | --- |
| Summary | Domain, country, language, rank range, brand filter and terms, API cost, keyword stats (including average Abs Position), data freshness, Position breakdown, Abs Position breakdown, search intent counts |
| Keywords | Domain, Country, Keyword, Position, Abs Position, Bucket, Search Volume, CPC (USD), URL, ETV (USD), Rank Checked (UTC), Days Old, Rank Checked Before, Volume Data Updated, **Search Intent**. Colours match the notebook. |
| Split Keywords | Keyword, Word 1, Word 2 and so on, one keyword per row |
| Unique Words / Bigram / Trigram | Each word or phrase with its Count, as in the Keyword Splitter notebook |
| FAQ Keywords | All keywords with Is FAQ (TRUE when the first word is how, what, is, do, where, can, who, when, why, does or are), Original/Duplicate, Position, Abs Position, Bucket, Search Volume |
| Clusters | Keywords grouped by shared words: Cluster Topic, Keywords in Cluster, Total Search Volume, Avg Position, Best Position, Best-ranking URL, Best-ranking Keyword, and Cluster Keywords (the keywords in the group) |
| Merged Variants | Each near-duplicate that was removed, the keyword it was merged into, the reason, the similarity score, and both keywords' search volume and position. Empty when merging is off. |

## Near-duplicate merging

Runs on the app side after the fetch, before the results, charts and every Excel tab are built.

1. **Same words.** Each keyword is lower-cased, punctuation is removed (so "men's" = "mens" and
   "t-shirt" = "t shirt"), the filler words *for, the, a, an, of, to* are dropped, each word is reduced
   to a simple base form ("bags" → "bag", "ladies" → "lady", "silky" → "silk" when "silk" is also in
   the list), and the words are sorted so word order doesn't matter. Keywords that end up the same are
   one keyword.
2. **Close spellings** ([RapidFuzz](https://github.com/rapidfuzz/RapidFuzz), token-sort score). What's
   left is compared only within small candidate groups, for speed. Two keywords merge when they score
   at least the **Match cutoff** (default 90, range 80 to 100) *and* the words that differ are a
   spacing change ("tshirt" / "t shirt") or a near-identical spelling ("helth" / "health").
   An extra word ("linen pants" / "linen pants sale") never merges.
3. **Never merged:** keywords with different numbers, sizes or prices ($50 / $100, size 9 / size 10),
   and a short safety list of look-alike words (dress / dressing, shirt / skirt, mens / womens,
   glass / glasses and a few more, in `backend/app/variants.py`).
4. **Which one stays:** the keyword with the highest search volume, ties going to the best position,
   in its original wording. Search volumes are not added together, because Google already reports
   close variants of a search under one volume.

The Ranking page shows how many variants were merged, and the Summary tab lists rows fetched,
variants merged and keywords kept.

Things to know: sorting the words means a reordering with a different meaning would merge too (for
example a brand name that is also two ordinary words). Check the Merged Variants tab, and turn
merging off for that fetch if it caught something it shouldn't have. Merging uses only the keyword
text, so it costs nothing to re-run: the same fetch with a different cutoff comes from the cache.

## Run without Docker (while developing)

Needs Python 3.11+ and Node 20+.

```bash
# Terminal 1, the API
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8002
```

```bash
# Terminal 2, the web app
cd frontend
npm install
npm run dev
```

Open http://localhost:5175.

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest
cd frontend && npm test
```

The tests run on sample data, with no DataForSEO login.

More detail: [docs/PLAN.md](docs/PLAN.md). Hosting on a VPS later: [docs/DEPLOY.md](docs/DEPLOY.md).
