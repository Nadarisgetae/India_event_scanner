import pytest
import asyncio
import time
from app.gateway.key_pool import KeyPool, AllKeysExhaustedException, KeyState
from app.gateway.model_picker import ModelPicker
from app.gateway.cache import compute_cache_key
from app.models.enums import EventType, Magnitude, Duration, Certainty, Direction
from app.models.event import ParsedEvent

def test_cache_key_deterministic():
    msgs1 = [{"role": "user", "content": "Hello"}]
    msgs2 = [{"role": "user", "content": "Hello"}]
    assert compute_cache_key(msgs1, temperature=0.2) == compute_cache_key(msgs2, temperature=0.2)
    assert compute_cache_key(msgs1, temperature=0.0) != compute_cache_key(msgs1, temperature=0.5)

@pytest.mark.asyncio
async def test_key_pool_acquire_and_cooldown():
    pool = KeyPool()
    pool.daily_cap = 5
    pool.keys = [
        KeyState(alias="key1", key="k1"),
        KeyState(alias="key2", key="k2")
    ]
    pool._initialized = True

    # 1. Acquire key1
    k = await pool.acquire()
    assert k.alias == "key1"
    assert k.used_today == 1

    # 2. Acquire key2 (load balancing)
    k2 = await pool.acquire()
    assert k2.alias == "key2"
    assert k2.used_today == 1

    # 3. Report 429 on key1
    await pool.report_status(k, 429, retry_after=30)
    assert k.cooldown_until > time.time()

    # 4. Next acquire must pick key2 because key1 is cooling down
    k3 = await pool.acquire()
    assert k3.alias == "key2"

@pytest.mark.asyncio
async def test_key_pool_all_exhausted():
    pool = KeyPool()
    pool.daily_cap = 1
    pool.keys = [KeyState(alias="k1", key="key1")]
    pool._initialized = True

    k = await pool.acquire()
    assert k.used_today == 1

    # Second acquire exceeds daily cap
    with pytest.raises(AllKeysExhaustedException):
        await pool.acquire()

@pytest.mark.asyncio
async def test_model_picker_ranking():
    picker = ModelPicker()
    picker.cached_free_models = [
        "mistralai/mistral-7b-instruct:free",
        "deepseek/deepseek-r1:free",
        "random/unranked-model:free"
    ]
    picker.last_fetch = time.time()
    ranked = await picker.get_ranked_models()
    assert ranked[0] == "deepseek/deepseek-r1:free"
    # Penalizing deepseek keeps preference order unless equal pref_score, verify penalty increments
    picker.penalize("deepseek/deepseek-r1:free")
    assert picker.model_penalties["deepseek/deepseek-r1:free"] == 1


def test_clean_json_markdown_strips_think_tags():
    from app.gateway.chat_gateway import clean_json_markdown

    raw = (
        "<think>\nLet me analyze {some braced thinking}.\n</think>\n"
        "```json\n{\"headline\": \"Oil rises\", \"magnitude\": \"high\"}\n```"
    )
    cleaned = clean_json_markdown(raw, extract_json=True)
    assert cleaned == '{"headline": "Oil rises", "magnitude": "high"}'


@pytest.mark.asyncio
async def test_chat_gateway_retries_without_response_format_on_400(monkeypatch):
    import httpx
    from pydantic import BaseModel
    from app.gateway.chat_gateway import ChatGateway, key_pool, model_picker

    class _MiniOut(BaseModel):
        headline: str

    seen_payloads = []

    class _FakeResp:
        def __init__(self, status_code, data=None, text=""):
            self.status_code = status_code
            self._data = data or {}
            self.text = text
            self.headers = {}

        def json(self):
            return self._data

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, headers=None, json=None):
            seen_payloads.append(json)
            if "response_format" in json:
                return _FakeResp(400, text="response_format json_object unsupported")
            return _FakeResp(
                200,
                data={"choices": [{"message": {"content": '{"headline": "Clean Parse"}'}}]},
            )

    monkeypatch.setattr(httpx, "AsyncClient", _FakeClient)
    monkeypatch.setattr(key_pool, "keys", [KeyState(alias="testkey", key="sk-test")])
    monkeypatch.setattr(key_pool, "_initialized", True)

    async def _fake_report(*args, **kwargs):
        return None

    async def _fake_ranked():
        return ["deepseek/deepseek-r1:free"]

    async def _no_cache(*args, **kwargs):
        return None

    monkeypatch.setattr(key_pool, "report_status", _fake_report)
    monkeypatch.setattr(model_picker, "get_ranked_models", _fake_ranked)
    import app.gateway.chat_gateway as cg_mod
    monkeypatch.setattr(cg_mod, "get_cached_response", _no_cache)
    monkeypatch.setattr(cg_mod, "put_cached_response", _no_cache)

    gw = ChatGateway()
    out = await gw.chat(
        messages=[{"role": "user", "content": "Unique uncached test prompt"}],
        schema=_MiniOut,
        max_attempts=1,
    )
    assert out.headline == "Clean Parse"
    assert len(seen_payloads) == 2
    assert "response_format" in seen_payloads[0]
    assert "response_format" not in seen_payloads[1]
