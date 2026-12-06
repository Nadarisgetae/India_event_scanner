import asyncio
import time
import httpx
from typing import List, Dict, Optional
from app.config import settings

_BUILTIN_FREE_PRIORITY = [
    "openrouter/free",
    "nvidia/nemotron-3.5-lightning:free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3.5-super-vl:free",
    "meta-llama/llama-3.3-70b-instruct:free",
    "qwen/qwen-2.5-72b-instruct:free",
    "deepseek/deepseek-r1:free",
]


class ModelPicker:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.banned_models: Dict[str, float] = {}  # model_id -> ban_until timestamp
        self.model_penalties: Dict[str, int] = {}
        self.cached_free_models: List[str] = []
        self.last_fetch: float = 0.0

    async def get_ranked_models(self) -> List[str]:
        """Returns active zero-cost models ranked by preference and health."""
        async with self.lock:
            now = time.time()
            # Clean expired bans
            self.banned_models = {m: t for m, t in self.banned_models.items() if t > now}

            # Fetch free models catalogue if older than 12 hours
            if not self.cached_free_models or (now - self.last_fetch > 43200):
                await self._fetch_catalogue()

            # Rank available models
            candidates = [m for m in self.cached_free_models if m not in self.banned_models]
            if not candidates:
                # Fallback to configured preferences if fetch returned empty
                candidates = [m for m in settings.model_preferences if m not in self.banned_models]

            # Filter out known experimental, stealth, audio, or tiny test endpoints when real instruct models exist
            filtered = [
                m for m in candidates
                if not any(bad in m.lower() for bad in ("stealth/", "~", "lyria", "scaledown/", "particle-ai/", "recursive/", "liquid/lfm"))
            ]
            if filtered:
                candidates = filtered

            combined_prefs = list(dict.fromkeys(settings.model_preferences + _BUILTIN_FREE_PRIORITY))

            # Sort by user preference + curated live free-tier priority, then lowest penalty
            def sort_key(model_name: str):
                pref_score = 999
                m_low = model_name.lower()
                for i, pref in enumerate(combined_prefs):
                    p_low = pref.lower()
                    if p_low == m_low or p_low in m_low or m_low.startswith(p_low.split(':')[0]):
                        pref_score = i
                        break
                penalty = self.model_penalties.get(model_name, 0)
                return (pref_score, penalty)

            candidates.sort(key=sort_key)
            return candidates or settings.model_preferences

    async def _fetch_catalogue(self):
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(12.0, connect=5.0)) as client:
                r = await client.get("https://openrouter.ai/api/v1/models")
                if r.status_code == 200:
                    data = r.json()
                    free_list = []
                    for m in data.get("data", []):
                        pricing = m.get("pricing", {}) or {}
                        m_id = m.get("id", "")
                        if not m_id:
                            continue
                        arch = m.get("architecture", {}) or {}
                        modality = (arch.get("modality") or "").lower()
                        if modality and "text" not in modality:
                            continue
                        try:
                            is_zero = float(pricing.get("prompt", 1)) == 0.0 and float(pricing.get("completion", 1)) == 0.0
                        except (TypeError, ValueError):
                            is_zero = False
                        if is_zero and (m_id.endswith(":free") or m_id == "openrouter/free"):
                            free_list.append(m_id)
                    if free_list:
                        self.cached_free_models = free_list
                        self.last_fetch = time.time()
                        return
        except Exception:
            pass
        # Fall back to settings preferences and back off 5 minutes before retrying network fetch
        if not self.cached_free_models:
            self.cached_free_models = list(settings.model_preferences)
        self.last_fetch = time.time() - 43200 + 300

    def ban(self, model: str, duration_seconds: float = 21600):
        """Temporarily bans a model (e.g. 404/service unavailable) for 6 hours."""
        self.banned_models[model] = time.time() + duration_seconds

    def penalize(self, model: str):
        """Increments penalty for malformed responses or timeouts."""
        self.model_penalties[model] = self.model_penalties.get(model, 0) + 1

model_picker = ModelPicker()
