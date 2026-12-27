"""Environment-only configuration loader for the EmiX.VI Python bot."""

from dataclasses import dataclass
import os
from urllib.parse import urlparse

from .urls import get_site_base_url


@dataclass(frozen=True)
class BotConfig:
    api_base_url: str
    site_url: str
    api_key: str
    webhook_secret: str
    timeout_seconds: float
    cache_ttl_seconds: float
    platform: str
    telegram_token: str
    discord_token: str

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "BotConfig":
        source = os.environ if env is None else env
        raw_url = (source.get("EMIX_API_BASE_URL") or "http://localhost:3000/api/v1").strip()
        parsed = urlparse(raw_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("EMIX_API_BASE_URL must be a valid http:// or https:// URL.")

        raw_timeout = (source.get("EMIX_BOT_TIMEOUT_SECONDS") or "10").strip()
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise ValueError("EMIX_BOT_TIMEOUT_SECONDS must be a numeric value.") from exc
        if timeout <= 0 or timeout > 120:
            raise ValueError("EMIX_BOT_TIMEOUT_SECONDS must be between 0 and 120.")

        raw_cache_ttl = (source.get("EMIX_BOT_CACHE_TTL_SECONDS") or "20").strip()
        try:
            cache_ttl = float(raw_cache_ttl)
        except ValueError as exc:
            raise ValueError("EMIX_BOT_CACHE_TTL_SECONDS must be a numeric value.") from exc
        if cache_ttl < 0 or cache_ttl > 600:
            raise ValueError("EMIX_BOT_CACHE_TTL_SECONDS must be between 0 and 600.")

        return cls(
            api_base_url=raw_url.rstrip("/"),
            site_url=get_site_base_url(source.get("EMIX_SITE_URL")),
            api_key=(source.get("EMIX_BOT_API_KEY") or "").strip(),
            webhook_secret=(source.get("EMIX_WEBHOOK_SECRET") or "").strip(),
            timeout_seconds=timeout,
            cache_ttl_seconds=cache_ttl,
            platform=(source.get("EMIX_BOT_PLATFORM") or "cli").strip().lower(),
            telegram_token=(source.get("TELEGRAM_BOT_TOKEN") or "").strip(),
            discord_token=(source.get("DISCORD_BOT_TOKEN") or "").strip(),
        )