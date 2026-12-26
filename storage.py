"""Supabase storage shared with the Cloudflare Worker (table emix_bot_state, row id=1)."""
import asyncio
import copy
import os
import random
from datetime import datetime, timezone

import aiohttp


def load_env_file(path: str = ".env") -> None:
    """Read KEY=VALUE lines for hosts without an environment variable screen."""
    if not os.path.exists(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip("'\""))


_MISSING = object()


def merge_state(base, mine, theirs, key=""):
    """Apply only what changed between base and mine on top of theirs."""
    if base == mine:
        return theirs
    if base == theirs:
        return mine
    if key == "posted_news_links" and isinstance(mine, list) and isinstance(theirs, list):
        return list(dict.fromkeys(theirs + mine))[-1000:]
    if isinstance(mine, dict) and isinstance(theirs, dict):
        base = base if isinstance(base, dict) else {}
        out = {}
        for k in {**theirs, **mine}:
            if k in base and (k not in mine or k not in theirs):
                continue
            if k not in mine:
                out[k] = theirs[k]
            elif k not in theirs:
                out[k] = mine[k]
            else:
                out[k] = merge_state(base.get(k, _MISSING), mine[k], theirs[k], k)
        return out
    return mine


class SupabaseStore:
    def __init__(self, url: str, key: str):
        self.url = url.rstrip("/") + "/rest/v1/emix_bot_state"
        # Supabase publishable/secret API keys are not JWTs and must not be sent as Bearer tokens.
        # Legacy service_role keys are JWTs and still require the Authorization header.
        self.headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            self.headers["Authorization"] = f"Bearer {key}"
        self.base = None

    async def _request(self, method: str, **kwargs):
        headers = {**self.headers, **kwargs.pop("headers", {})}
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=25)) as session:
            async with session.request(method, self.url, headers=headers, **kwargs) as r:
                if r.status >= 300:
                    raise RuntimeError(f"Supabase {method} failed: HTTP {r.status}")
                return await r.json()

    async def read_row(self) -> dict:
        rows = await self._request("GET", params={"id": "eq.1", "select": "state,updated_at"})
        if not rows or not isinstance(rows[0].get("state"), dict):
            # Never start from defaults: that would replace real data.
            raise RuntimeError("Supabase row emix_bot_state id=1 was not found. Nothing was written.")
        return rows[0]

    async def load(self) -> dict:
        state = (await self.read_row())["state"]
        self.base = copy.deepcopy(state)
        return state

    async def save(self, state: dict) -> None:
        mine = copy.deepcopy(state)
        if mine == self.base:
            return
        for attempt in range(8):
            row = await self.read_row()
            seen = row.get("updated_at")
            # Succeeds only if nobody else wrote since this read.
            written = await self._request(
                "PATCH",
                params={"id": "eq.1", "updated_at": f"eq.{seen}" if seen else "is.null"},
                headers={"Prefer": "return=representation"},
                json={
                    "state": merge_state(self.base, mine, row["state"]),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            if written:
                self.base = mine
                return
            await asyncio.sleep(random.uniform(0.05, 0.3))
        raise RuntimeError("Supabase write failed: too many concurrent writes")
