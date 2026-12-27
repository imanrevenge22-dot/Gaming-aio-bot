"""Shared REST API client with Bearer token, HMAC-SHA256 signing, TTL cache, and retry."""

from __future__ import annotations

import hashlib
import hmac
import json
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .config import BotConfig


class EmiXApiError(RuntimeError):
    """Raised when the shared EmiX.VI API returns an error or cannot be reached."""


def compute_hmac_signature(secret: str, timestamp: str, raw_body: str) -> str:
    """Compute SHA-256 HMAC header compatible with the EmiX.VI Node API."""
    message = f"{timestamp}.{raw_body}".encode("utf-8")
    digest = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


TransportFn = Callable[[str, str, dict[str, str], bytes | None, float], tuple[int, str]]


def _default_transport(
    method: str,
    url: str,
    headers: dict[str, str],
    body: bytes | None,
    timeout: float,
) -> tuple[int, str]:
    req = Request(url=url, data=body, headers=headers, method=method)
    try:
        with urlopen(req, timeout=timeout) as resp:
            return int(resp.status), resp.read().decode("utf-8")
    except HTTPError as err:
        payload = err.read().decode("utf-8", errors="replace")
        return int(err.code), payload
    except URLError as err:
        raise EmiXApiError(f"ارتباط با API مشترک برقرار نشد: {err.reason}") from err


class EmiXApiClient:
    """HTTP client for the shared EmiX.VI REST API with short-lived GET cache & transient retry."""

    def __init__(
        self,
        config: BotConfig,
        transport: TransportFn | None = None,
        max_retries: int = 2,
    ) -> None:
        self.config = config
        self._transport = transport or _default_transport
        self._max_retries = max(0, max_retries)
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}

    def _build_headers(self, raw_body: str) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": "EmiX-VI-PythonBot/2.0",
        }
        if raw_body:
            headers["Content-Type"] = "application/json"
        if self.config.api_key:
            headers["Authorization"] = f"Bearer {self.config.api_key}"
        if self.config.webhook_secret:
            ts = str(int(time.time()))
            headers["X-EmiX-Timestamp"] = ts
            headers["X-EmiX-Signature"] = compute_hmac_signature(
                self.config.webhook_secret,
                ts,
                raw_body,
            )
        return headers

    def clear_cache(self) -> None:
        self._cache.clear()

    def _request(
        self,
        method: str,
        path: str,
        params: dict[str, str] | None = None,
        payload: dict[str, Any] | None = None,
        use_cache: bool = False,
    ) -> dict[str, Any]:
        query = f"?{urlencode(params)}" if params else ""
        url = f"{self.config.api_base_url}{path}{query}"
        cache_key = f"{method}:{url}"

        if use_cache and method == "GET" and self.config.cache_ttl_seconds > 0:
            cached = self._cache.get(cache_key)
            if cached and cached[0] > time.monotonic():
                return cached[1]

        raw_body = json.dumps(payload, ensure_ascii=False) if payload is not None else ""
        body_bytes = raw_body.encode("utf-8") if raw_body else None

        last_err: Exception | None = None
        for attempt in range(self._max_retries + 1):
            headers = self._build_headers(raw_body)
            try:
                status, text = self._transport(
                    method, url, headers, body_bytes, self.config.timeout_seconds
                )
            except EmiXApiError as exc:
                last_err = exc
                if attempt < self._max_retries:
                    time.sleep(0.05 * (attempt + 1))
                    continue
                raise

            if status >= 500 and attempt < self._max_retries:
                time.sleep(0.05 * (attempt + 1))
                continue

            try:
                data = json.loads(text) if text else {}
            except json.JSONDecodeError as exc:
                raise EmiXApiError(f"پاسخ نامعتبر JSON از سرور (کد {status})") from exc

            if status >= 400:
                err_msg = data.get("error") if isinstance(data, dict) else None
                raise EmiXApiError(err_msg or f"خطای API با کد {status}")
            if not isinstance(data, dict):
                raise EmiXApiError("ساختار پاسخ API باید شیء JSON باشد.")

            if use_cache and method == "GET" and self.config.cache_ttl_seconds > 0:
                self._cache[cache_key] = (time.monotonic() + self.config.cache_ttl_seconds, data)
            return data

        raise last_err or EmiXApiError("درخواست API پس از تلاش‌های مجدد ناموفق بود.")

    def health(self) -> dict[str, Any]:
        return self._request("GET", "/health")

    def list_vehicles(
        self,
        query: str = "",
        vehicle_class: str = "all",
        page: int = 1,
        page_size: int = 12,
    ) -> dict[str, Any]:
        params: dict[str, str] = {
            "class": vehicle_class,
            "page": str(page),
            "pageSize": str(page_size),
        }
        if query.strip():
            params["q"] = query.strip()
        return self._request("GET", "/vehicles", params=params, use_cache=True)

    def list_locations(self, query: str = "", category: str = "all") -> list[dict[str, Any]]:
        params: dict[str, str] = {"category": category}
        if query.strip():
            params["q"] = query.strip()
        data = self._request("GET", "/locations", params=params, use_cache=True)
        return list(data.get("items", []))

    def list_guides(
        self,
        query: str = "",
        category: str = "all",
        page: int = 1,
        page_size: int = 12,
    ) -> dict[str, Any]:
        params: dict[str, str] = {
            "category": category,
            "page": str(page),
            "pageSize": str(page_size),
        }
        if query.strip():
            params["q"] = query.strip()
        return self._request("GET", "/guides", params=params, use_cache=True)

    def list_events(self) -> list[dict[str, Any]]:
        data = self._request("GET", "/events", use_cache=True)
        return list(data.get("items", []))

    def get_leaderboard(self, period: str = "all_time") -> dict[str, Any]:
        return self._request("GET", "/leaderboard", params={"period": period}, use_cache=True)

    def list_missions(self) -> dict[str, Any]:
        return self._request("GET", "/missions", use_cache=True)

    def confirm_link_code(
        self,
        code: str,
        external_id: str,
        external_username: str,
    ) -> dict[str, Any]:
        return self._request(
            "POST",
            "/account/link-confirm",
            payload={
                "code": code.strip().upper(),
                "externalId": str(external_id),
                "externalUsername": external_username or "user",
            },
        )

    def ask_ai(self, question: str) -> dict[str, Any]:
        return self._request("POST", "/ai/ask", payload={"question": question})

    def execute_remote_command(self, command: str) -> dict[str, Any]:
        """Execute a command directly against the authenticated /bot/execute endpoint."""
        return self._request("POST", "/bot/execute", payload={"command": command})