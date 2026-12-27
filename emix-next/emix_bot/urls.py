"""Central URL registry for the EmiX.VI Python bot.

Always resolves links against EMIX_SITE_URL (default: https://emixvi.ir).
Never hardcodes legacy GitHub Pages URLs or fabricated coordinates.
"""

from __future__ import annotations

import os
from urllib.parse import quote, urlparse

DEFAULT_SITE_URL = "https://emixvi.ir"


def get_site_base_url(configured: str | None = None) -> str:
    raw = (configured if configured is not None else os.environ.get("EMIX_SITE_URL") or DEFAULT_SITE_URL).strip()
    try:
        parsed = urlparse(raw)
        if parsed.scheme in ("https", "http") and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
    except ValueError:
        pass
    return DEFAULT_SITE_URL


def vehicle_detail_url(code: str, base_url: str | None = None) -> str:
    return f"{get_site_base_url(base_url)}/vehicles?code={quote(code, safe='')}"


def map_pin_url(pin_code: str | None = None, base_url: str | None = None) -> str:
    root = f"{get_site_base_url(base_url)}/map"
    if not pin_code:
        return root
    return f"{root}?pin={quote(pin_code, safe='')}"


def vehicle_on_map_url(
    vehicle_code: str,
    location_code: str | None = None,
    base_url: str | None = None,
) -> str | None:
    """Return a map link only when a real DB location code is attached to the vehicle."""
    if not location_code:
        return None
    return (
        f"{get_site_base_url(base_url)}/map"
        f"?pin={quote(location_code, safe='')}&vehicle={quote(vehicle_code, safe='')}"
    )


def guide_detail_url(slug: str, base_url: str | None = None) -> str:
    return f"{get_site_base_url(base_url)}/guides?slug={quote(slug, safe='')}"


def events_url(base_url: str | None = None) -> str:
    return f"{get_site_base_url(base_url)}/events"