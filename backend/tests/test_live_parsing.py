from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_parse_custom_regulatory_event_no_generic_fallback():
    res = client.post(
        "/api/v1/analyze/parse",
        json={"event_text": "SEBI raises equity F&O contract lot sizes and increases STT on index options"}
    )
    assert res.status_code == 200
    data = res.json()
    pe = data["parsed_event"]
    assert "Generic" not in pe["headline"]
    assert "Fallback" not in pe["headline"]
    assert len(data["channels"]) >= 1
    assert any(c["channel_id"] == "regulatory_compliance" for c in data["channels"])
    assert data["parse_source"] in ("llm", "deterministic_kb")
    assert all("Quantified parameters referenced" not in f for f in pe["key_facts"])
    assert all("Persistence of the primary shock" not in u for u in pe["unknowns"])


def test_parse_political_and_disaster_events_route_accurately():
    p_res = client.post("/api/v1/analyze/parse", json={"event_text": "PM Narendra Modi DIES"})
    assert p_res.status_code == 200
    p_data = p_res.json()
    p_cids = [c["channel_id"] for c in p_data["channels"]]
    assert "input_costs" not in p_cids
    assert p_data["parsed_event"]["direction_for_india"] == "negative"

    d_res = client.post("/api/v1/analyze/parse", json={"event_text": "massive tsunami in japan whole japan is now underwater"})
    assert d_res.status_code == 200
    d_data = d_res.json()
    d_cids = [c["channel_id"] for c in d_data["channels"]]
    assert "input_costs" not in d_cids
    assert "supply_chain" in d_cids


def test_parse_custom_hindi_event_with_company_intersection():
    res = client.post(
        "/api/v1/analyze/parse",
        json={
            "event_text": "कच्चे तेल की कीमतों में 20% की बढ़ोतरी और रुपया कमजोर",
            "symbol": "ASIANPAINT"
        }
    )
    assert res.status_code == 200
    data = res.json()
    pe = data["parsed_event"]
    assert pe["original_language"] == "hi"
    assert len(data["channels"]) >= 1
    assert "company_profile" in data
    assert data["company_profile"]["symbol"] == "ASIANPAINT"


def test_market_analysis_respects_user_confirmed_overrides():
    res = client.post(
        "/api/v1/analyze/market",
        json={
            "event_text": "SEBI imposes tighter derivatives rules",
            "depth": "quick",
            "synchronous": True,
            "parsed_event_override": {
                "headline": "Confirmed Custom Headline: SEBI Derivatives Tightening",
                "event_type": "policy_change",
                "geographies": ["India"],
                "magnitude": "high",
                "duration": "medium",
                "certainty": "high",
                "direction_for_india": "negative",
                "key_facts": ["Lot sizes raised"],
                "unknowns": ["Volume impact over 90 days"],
            },
        },
    )
    assert res.status_code == 200
    rep = res.json()["report"]
    assert rep["event"]["headline"] == "Confirmed Custom Headline: SEBI Derivatives Tightening"
    assert rep["macro_backdrop"]["timestamp"]
    assert len(rep["companies"]) <= 15  # quick depth cap


def test_sectors_and_system_live_endpoints():
    s_res = client.get("/api/v1/sectors")
    assert s_res.status_code == 200
    assert s_res.json()["count"] >= 15

    m_res = client.get("/api/v1/system/models")
    assert m_res.status_code == 200
    assert m_res.json()["count"] >= 1

    d_res = client.get("/api/v1/system/data-status")
    assert d_res.status_code == 200
    assert "sources" in d_res.json()
    assert "knowledge_base" in d_res.json()["sources"]

    t_res = client.post("/api/v1/system/keys/test", json={"alias": "nonexistent_alias"})
    assert t_res.status_code == 200
    assert t_res.json()["success"] is False
