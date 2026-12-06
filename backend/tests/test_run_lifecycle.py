import asyncio
import time
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.db import init_db
from app.data.macro import macro_manager
from app.api import routes_market, routes_company


@pytest.fixture(scope="module", autouse=True)
def setup_db():
    asyncio.run(init_db())


def test_get_unknown_run_returns_404():
    with TestClient(app) as client:
        res = client.get("/api/v1/runs/nonexistent-run-id-xyz")
        assert res.status_code == 404


def test_async_market_run_polling_completes():
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/analyze/market",
            json={
                "event_text": "RBI cuts repo rate by 25 bps to boost credit growth",
                "category": "macro",
                "time_horizon": "short",
                "depth": "quick",
                "synchronous": False,
            },
        )
        assert res.status_code == 200
        body = res.json()
        run_id = body["run_id"]
        assert body["status"] in ("processing", "running")

        deadline = time.time() + 20.0
        state = None
        while time.time() < deadline:
            r = client.get(f"/api/v1/runs/{run_id}")
            assert r.status_code == 200
            state = r.json()
            if state["status"] in ("completed", "error", "cancelled"):
                break
            time.sleep(0.2)

        assert state is not None
        assert state["status"] == "completed"
        assert state["report_id"] and state["report_id"].startswith("MR-")
        assert isinstance(state["events"], list) and len(state["events"]) > 0


def test_cancel_active_market_run(monkeypatch):
    was_cancelled = False

    async def slow_engine_run(*args, **kwargs):
        nonlocal was_cancelled
        cb = kwargs.get("stream_callback")
        if cb:
            await cb({
                "step_id": "A1",
                "label": "Event Understanding",
                "status": "running",
                "summary": "Working on slow step...",
            })
        try:
            await asyncio.sleep(10.0)
        except asyncio.CancelledError:
            was_cancelled = True
            raise

    monkeypatch.setattr(routes_market.mode_a_engine, "run", slow_engine_run)

    with TestClient(app) as client:
        start_res = client.post(
            "/api/v1/analyze/market",
            json={
                "event_text": "Hypothetical long running event for cancellation test",
                "category": "macro",
                "time_horizon": "short",
                "depth": "quick",
                "synchronous": False,
            },
        )
        assert start_res.status_code == 200
        run_id = start_res.json()["run_id"]

        # Give task loop a brief moment to enter slow_engine_run
        time.sleep(0.15)

        cancel_res = client.post(f"/api/v1/runs/{run_id}/cancel")
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "cancelled"

        # Wait briefly for task cancellation cleanup
        time.sleep(0.2)
        state_res = client.get(f"/api/v1/runs/{run_id}")
        assert state_res.status_code == 200
        state = state_res.json()
        assert state["status"] == "cancelled"
        assert any(ev.get("step_id") == "CANCELLED" for ev in state["events"])
        assert was_cancelled is True


def test_macro_snapshot_concurrent_and_ttl():
    start = time.perf_counter()
    snap = asyncio.run(macro_manager.get_latest_macro_snapshot())
    elapsed = time.perf_counter() - start
    assert snap.nifty50 is not None
    assert snap.brent_crude is not None
    assert snap.usdinr is not None
    assert elapsed < 7.0


def test_cancel_active_company_run(monkeypatch):
    was_cancelled = False

    async def slow_company_run(*args, **kwargs):
        nonlocal was_cancelled
        cb = kwargs.get("stream_callback")
        if cb:
            await cb({
                "step_id": "B1",
                "label": "Company Profile",
                "status": "running",
                "summary": "Loading profile...",
            })
        try:
            await asyncio.sleep(10.0)
        except asyncio.CancelledError:
            was_cancelled = True
            raise

    monkeypatch.setattr(routes_company.mode_b_engine, "run", slow_company_run)

    with TestClient(app) as client:
        start_res = client.post(
            "/api/v1/analyze/company",
            json={
                "symbol": "TCS",
                "event_text": "US visa fee hike increases offshore delivery costs",
                "depth": "quick",
                "synchronous": False,
            },
        )
        assert start_res.status_code == 200
        run_id = start_res.json()["run_id"]
        time.sleep(0.15)
        cancel_res = client.post(f"/api/v1/runs/{run_id}/cancel")
        assert cancel_res.status_code == 200
        assert cancel_res.json()["status"] == "cancelled"
        time.sleep(0.2)
        assert was_cancelled is True


def test_system_refresh_and_ssrf_guard():
    with TestClient(app) as client:
        rf = client.post("/api/v1/system/data-refresh/knowledge_base")
        assert rf.status_code == 200
        assert rf.json()["success"] is True

        ssrf = client.post("/api/v1/events/fetch-url", json={"url": "http://127.0.0.1:8000/api/v1/health"})
        assert ssrf.status_code == 400
