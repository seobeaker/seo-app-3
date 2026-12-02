import io

import httpx
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from app.dataforseo import DataForSEOClient
from app.db import Database
from app.main import create_app
from app.services import RankingRequest
from tests.conftest import make_settings

AU = {"location_code": 2036, "language_code": "en"}


def test_health(client):
    j = client.get("/api/health").json()
    assert j["ok"] and j["mock"] and j["keywords_limit"] == 1000 and j["estimate_usd"] == 0.132


def test_markets_default_au(client):
    j = client.get("/api/markets").json()
    assert j["default"]["location_name"] == "Australia" and j["default"]["language_code"] == "en"
    assert any(m["language_code"] == "es" for m in j["markets"])


def test_settings_never_returns_password(client):
    assert client.get("/api/settings").json()["source"] == "none"
    assert client.put("/api/settings", json={"login": "me@example.com", "password": ""}).status_code == 400
    j = client.put("/api/settings", json={"login": "me@example.com", "password": "s3cret"}).json()
    assert j == {"login": "me@example.com", "password_set": True, "source": "app", "mock": True}
    assert "s3cret" not in client.get("/api/settings").text
    # Changing only the login keeps the saved password.
    client.put("/api/settings", json={"login": "new@example.com", "password": ""})
    assert client.app.state.creds.auth() == ("new@example.com", "s3cret")
    assert client.delete("/api/settings").json()["source"] == "none"


def test_test_connection_mock(client):
    j = client.post("/api/settings/test", json={}).json()
    assert j["ok"] and j["balance_usd"] == 48.2


def test_rankings_default_top100(client):
    r = client.post("/api/rankings", json={"domain": "https://www.ahm.com.au/", **AU})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["params"]["domain"] == "ahm.com.au" and j["params"]["location_name"] == "Australia"
    # 53 sample rows, 4 of them near-duplicates merged by default.
    assert len(j["rows"]) == 49 and all(x["Position"] <= 100 for x in j["rows"])
    assert j["summary"]["merged_variants"] == 4 and len(j["merged"]) == 4
    assert j["summary"]["intent_available"] and j["cost"] > 0 and j["cached"] is False
    again = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU}).json()
    assert again["cached"] is True and again["cost"] == 0 and again["id"] != j["id"]


def test_rank_cutoff_and_brand_filters(client):
    top10 = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "max_position": 10}).json()
    assert top10["rows"] and all(x["Position"] <= 10 for x in top10["rows"])
    non = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "max_position": None,
                                             "brand_mode": "nonbranded", "brand_terms": ["AHM, ahm.com.au"]}).json()
    assert non["rows"] and not any("ahm" in x["Keyword"] for x in non["rows"])
    assert non["params"]["brand_terms"] == ["ahm.com.au", "AHM"]
    br = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "brand_mode": "branded",
                                            "brand_terms": ["ahm"]}).json()
    assert br["rows"] and all("ahm" in x["Keyword"] for x in br["rows"])


def test_bad_inputs(client):
    r = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "brand_mode": "branded"})
    assert r.status_code == 400 and "brand terms" in r.json()["detail"]
    assert client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "max_position": 7}).status_code == 422
    assert client.post("/api/rankings", json={"domain": "ahm.com.au", "location_code": 1, "language_code": "en"}).status_code == 400


def test_request_shape(client):
    svc = client.app.state.rankings
    t = svc.task(RankingRequest(domain="x.com", **AU, max_position=20, brand_mode="nonbranded", brand_terms=["ahm"]), "ahm.com.au")
    assert t["limit"] == 1000 and t["item_types"] == ["organic"]
    assert t["order_by"][0] == "ranked_serp_element.serp_item.rank_group,asc"
    assert t["filters"] == [["ranked_serp_element.serp_item.rank_group", "<=", 20], "and",
                            ["keyword_data.keyword", "not_regex", "(?i)(ahm)"]]
    assert "include_clickstream_data" not in t
    t2 = svc.task(RankingRequest(domain="x.com", **AU, max_position=None), "ahm.com.au")
    assert "filters" not in t2


def test_runs_workbook_and_xlsx(client):
    run = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU}).json()
    assert client.get("/api/runs").json()[0]["id"] == run["id"]
    wb = client.get(f"/api/runs/{run['id']}/workbook").json()
    assert wb["filename"].startswith("ranked_keywords_ahm_com_au_Australia_")
    names = [t["name"] for t in wb["tabs"]]
    r = client.get(f"/api/runs/{run['id']}/export.xlsx")
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    book = load_workbook(io.BytesIO(r.content))
    assert book.sheetnames == names
    kw = book["Keywords"]
    assert [c.value for c in kw[1]][-1] == "Search Intent" and kw.max_row == 50
    faq = book["FAQ Keywords"]
    assert [c.value for c in faq[1]] == ["Keyword", "Is FAQ", "Original/Duplicate", "Position", "Abs Position",
                                          "Bucket", "Search Volume"]
    assert faq.max_row == 50
    mv = book["Merged Variants"]
    assert [c.value for c in mv[1]][:3] == ["Merged Keyword", "Kept Keyword", "Reason"] and mv.max_row == 5
    merged = {mv.cell(row=i, column=1).value: mv.cell(row=i, column=2).value for i in range(2, 6)}
    assert merged["pet insurance dog"] == "pet insurance for dogs" and merged["extra cover"] == "extras cover"
    assert [c.value for c in book["Bigram"][1]] == ["Bigram", "Count"]
    cl = [c.value for c in book["Clusters"][1]]
    assert cl[:2] == ["Cluster Topic", "Keywords in Cluster"] and cl[-1] == "Cluster Keywords"
    labels = [c.value for c in book["Summary"]["A"]]
    assert "Average Abs Position" in labels and "ABS POSITION BREAKDOWN" in labels
    assert "NEAR-DUPLICATE MERGING" in labels and "Variants merged" in labels
    assert book["Summary"]["A1"].value == "Ranked Keywords Report"
    assert client.get("/api/runs/999/workbook").status_code == 404


def test_merge_off_and_cutoff(client):
    off = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "merge_variants": False}).json()
    assert len(off["rows"]) == 53 and off["merged"] == [] and off["params"]["merge_variants"] is False
    strict = client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "fuzzy_cutoff": 100}).json()
    # At 100 the misspelling stays; the same-fingerprint variants still merge.
    assert "ahm helth insurance" in {r["Keyword"] for r in strict["rows"]} and len(strict["rows"]) == 50
    assert client.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "fuzzy_cutoff": 50}).status_code == 422


def test_overfetch_second_page(tmp_path):
    # Scaled down: 20 per request, 26 when merging, so the 53 sample rows need a second request.
    app = create_app(make_settings(tmp_path, keywords_limit=20, merge_fetch_limit=26))
    with TestClient(app) as c:
        assert c.get("/api/health").json()["merge_extra_usd"] == round(0.012 + 0.00012 * 6, 4)
        j = c.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "max_position": None}).json()
        assert len(j["rows"]) == 20 and j["summary"]["fetched_rows"] == 26
        assert j["cost"] == round(0.012 + 0.00012 * 20 + 0.012 + 0.00012 * 6, 5)
        off = c.post("/api/rankings", json={"domain": "ahm.com.au", **AU, "max_position": None,
                                            "merge_variants": False}).json()
        assert len(off["rows"]) == 20 and off["summary"]["fetched_rows"] == 20


def test_spend_cap(tmp_path):
    app = create_app(make_settings(tmp_path, daily_spend_cap_usd=0.05))
    with TestClient(app) as c:
        r = c.post("/api/rankings", json={"domain": "ahm.com.au", **AU})
        assert r.status_code == 402 and "cap" in r.json()["detail"]


def test_live_client_uses_saved_credentials(tmp_path):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.url.path, request.headers.get("authorization")))
        return httpx.Response(200, json={"status_code": 20000, "cost": 0, "tasks": [
            {"status_code": 20000, "result": [{"login": "me@example.com", "money": {"balance": 12.5}}]}]})

    s = make_settings(tmp_path, dataforseo_mock=False)
    db = Database(str(tmp_path / "x.db"))
    http = httpx.AsyncClient(base_url=s.dataforseo_base_url, transport=httpx.MockTransport(handler))
    app = create_app(s, client=DataForSEOClient(s, db, http=http))
    with TestClient(app) as c:
        assert c.post("/api/settings/test", json={}).status_code == 400
        c.put("/api/settings", json={"login": "me@example.com", "password": "pw"})
        j = c.post("/api/settings/test", json={}).json()
        assert j["balance_usd"] == 12.5
        # A login typed on the page but not saved yet is tested without saving it.
        c.post("/api/settings/test", json={"login": "other@example.com", "password": "pw2"})
        assert c.get("/api/settings").json()["login"] == "me@example.com"
    import base64
    assert seen[0][0] == "/v3/appendix/user_data"
    assert base64.b64decode(seen[0][1].split()[1]).decode() == "me@example.com:pw"
    assert base64.b64decode(seen[1][1].split()[1]).decode() == "other@example.com:pw2"
