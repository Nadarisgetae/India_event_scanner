import asyncio
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db
from app.engines.monte_carlo import MonteCarloEngine
from app.gateway.multilingual import MultiLingualProcessor


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    asyncio.run(init_db())


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def test_monte_carlo_simulation():
    engine = MonteCarloEngine()
    sim = engine.simulate_company_shock("ASIANPAINT", simulations_count=10000)

    assert sim.simulations_count == 10000
    assert sim.base_margin_pct > 0
    assert sim.expected_margin_pct > 0
    assert sim.var_95_drawdown_pct >= 0
    assert sim.ebitda_drawdown_p5_cr >= 0
    assert len(sim.distribution_bins) == 12
    assert 0 <= sim.prob_covenant_breach_pct <= 100
    assert len(sim.summary_interpretation) > 20


def test_multilingual_devanagari_detection_and_translation():
    hindi_text = "कच्चे तेल की कीमतों में 20% की बढ़ोतरी हुई है और भारतीय रिजर्व बैंक रेपो रेट बढ़ा सकता है।"
    assert MultiLingualProcessor.is_devanagari(hindi_text) is True

    english = MultiLingualProcessor.offline_translate(hindi_text)
    assert "crude oil" in english.lower()
    assert "20%" in english
    assert "reserve bank of india" in english.lower() or "rbi" in english.lower()

    eng_text = "Brent crude spikes by 15%"
    assert MultiLingualProcessor.is_devanagari(eng_text) is False


def test_printable_html_and_pdf_export_and_removed_endpoints(client):
    res_html = client.get("/api/v1/reports/nonexistent/export-html")
    assert res_html.status_code == 404

    mkt_res = client.post(
        "/api/v1/analyze/market",
        json={
            "event_text": "Crude oil surges 15% on Red Sea disruptions",
            "depth": "quick",
            "synchronous": True,
        },
    )
    assert mkt_res.status_code == 200
    rep_id = mkt_res.json()["report_id"]

    res_live_html = client.get(f"/api/v1/reports/{rep_id}/export-html")
    assert res_live_html.status_code == 200
    assert "MARKET IMPACT REPORT" in res_live_html.text
    assert "What the Problem Is:" in res_live_html.text
    assert "Real-Life Case Study:" in res_live_html.text

    res_live_pdf = client.get(f"/api/v1/reports/{rep_id}/pdf")
    assert res_live_pdf.status_code == 200
    assert "window.print()" in res_live_pdf.text

    # Removed endpoints must return 404
    assert client.post("/api/v1/portfolio/parse-csv", json={"csv_text": "RELIANCE,1,100"}).status_code == 404
    assert client.get("/api/v1/filings/recent").status_code == 404
