"""Persian message formatters matching the EmiX.VI website and central URL registry."""

from typing import Any

from .urls import events_url, guide_detail_url, map_pin_url, vehicle_on_map_url

VEHICLE_CLASS_FA = {
    "sport": "اسپرت",
    "suv": "شاسی‌بلند",
    "sedan": "سدان",
    "offroad": "آفرود",
    "utility": "کاربردی",
    "motorcycle": "موتورسیکلت",
}

MAP_CATEGORY_FA = {
    "garage": "گاراژ",
    "mission": "مأموریت",
    "landmark": "نقطه شاخص",
    "service": "خدمات",
    "route": "مسیر",
}

EVENT_STATUS_FA = {
    "upcoming": "پیش‌رو",
    "active": "در حال برگزاری",
    "ended": "پایان‌یافته",
}

CADENCE_FA = {
    "daily": "روزانه",
    "weekly": "هفتگی",
    "special": "ویژه",
}


def format_help() -> str:
    return "\n".join(
        [
            "فرمان‌های اکوسیستم EmiX.VI:",
            "/status — وضعیت API مشترک و آمار رکوردها",
            "/vehicles [عبارت] — فهرست ماشین‌ها",
            "/vehicle <کد یا نام> — جزئیات ماشین و لینک نقشه",
            "/map [عبارت] — نقاط ثبت‌شده روی نقشه",
            "/guides [عبارت] — آموزش‌های منتشرشده",
            "/guide <اسلاگ یا نام> — مراحل یک آموزش",
            "/events — رویدادهای فعال و پیش‌رو",
            "/leaderboard [weekly|monthly|all_time] — لیگ کاربران",
            "/missions — مأموریت‌ها و دستاوردها",
            "/link <کد اتصال> — اتصال امن حساب تلگرام به سایت",
            "/ai <سوال> — پرسش از دستیار EmiX AI",
        ]
    )


def format_health(payload: dict[str, Any]) -> str:
    counts = payload.get("counts", {})
    env = payload.get("environment", "sandbox")
    env_label = "آزمایشی (ایزوله از Production)" if env == "sandbox" else str(env)
    return "\n".join(
        [
            f"وضعیت سرویس: {payload.get('status', 'unknown')}",
            f"دامنه اصلی: {payload.get('siteUrl', 'https://emixvi.ir/')}",
            f"محیط: {env_label}",
            f"ماشین‌ها: {counts.get('vehicles', 0)}",
            f"نقاط نقشه: {counts.get('locations', 0)}",
            f"آموزش‌های منتشرشده: {counts.get('guides', 0)}",
            f"رویدادها: {counts.get('events', 0)}",
            f"رکوردهای آزمایشی: {counts.get('sampleRecords', 0)}",
        ]
    )


def format_vehicle_list(items: list[dict[str, Any]]) -> str:
    if not items:
        return "هیچ خودرویی با این عبارت یافت نشد."
    lines = [f"یافت شد ({len(items)} مورد):"]
    for item in items:
        cls = VEHICLE_CLASS_FA.get(str(item.get("vehicleClass", "")), str(item.get("vehicleClass", "")))
        sample = " · داده آزمایشی" if item.get("isSampleData") else ""
        lines.append(f"• {item.get('code')} — {item.get('name')} ({cls}{sample})")
    return "\n".join(lines)


def format_vehicle_detail(item: dict[str, Any], site_url: str | None = None) -> str:
    cls = VEHICLE_CLASS_FA.get(str(item.get("vehicleClass", "")), str(item.get("vehicleClass", "")))
    state = "داده آزمایشی (غیرواقعی)" if item.get("isSampleData") else "ثبت‌شده توسط مدیر"
    seats = item.get("seats") if item.get("seats") is not None else "ثبت‌نشده"
    parts = [
        f"{item.get('name')} ({item.get('code')})",
        f"کلاس: {cls}",
        f"وضعیت داده: {state}",
        f"ظرفیت: {seats} | سرعت: {item.get('topSpeedNote') or 'ثبت‌نشده'}",
    ]
    if item.get("notes"):
        parts.append(f"توضیحات: {item['notes']}")
    real_map_url = item.get("mapUrl") or vehicle_on_map_url(
        str(item.get("code", "")),
        item.get("locationCode"),
        site_url,
    )
    if real_map_url:
        parts.append(f"مشاهده روی نقشه: {real_map_url}")
    return "\n".join(parts)


def format_location_list(items: list[dict[str, Any]], site_url: str | None = None) -> str:
    if not items:
        return "هیچ نقطه‌ای روی نقشه یافت نشد."
    lines = [f"نقاط نقشه ({len(items)} مورد):"]
    for item in items:
        cat = MAP_CATEGORY_FA.get(str(item.get("category", "")), str(item.get("category", "")))
        sample = " · آزمایشی" if item.get("isSampleData") else ""
        url = item.get("siteUrl") or map_pin_url(str(item.get("code", "")), site_url)
        lines.append(
            f"• {item.get('code')} — {item.get('title')} ({cat} · X:{item.get('xPercent')}% Y:{item.get('yPercent')}%{sample})\n  {url}"
        )
    return "\n".join(lines)


def format_guide_list(items: list[dict[str, Any]], site_url: str | None = None) -> str:
    if not items:
        return "آموزشی با این عبارت یافت نشد."
    lines = [f"آموزش‌ها ({len(items)} مورد):"]
    for item in items:
        sample = " · آزمایشی" if item.get("isSampleData") else ""
        url = item.get("siteUrl") or guide_detail_url(str(item.get("slug", "")), site_url)
        lines.append(
            f"• {item.get('slug')} — {item.get('title')} ({item.get('estimatedMinutes', 0)} دقیقه{sample})\n  {url}"
        )
    return "\n".join(lines)


def format_guide_detail(item: dict[str, Any], site_url: str | None = None) -> str:
    suffix = " (داده آزمایشی)" if item.get("isSampleData") else ""
    lines = [f"{item.get('title')}{suffix}", str(item.get("summary", ""))]
    for idx, step in enumerate(item.get("steps", []), start=1):
        lines.append(f"{idx}. {step.get('title')}: {step.get('detail')}")
    url = item.get("siteUrl") or guide_detail_url(str(item.get("slug", "")), site_url)
    lines.append(f"لینک سایت: {url}")
    return "\n".join(lines)


def format_events(items: list[dict[str, Any]], site_url: str | None = None) -> str:
    if not items:
        return "فعلاً رویدادی ثبت نشده است."
    lines = [f"رویدادهای EmiX ({len(items)} مورد):"]
    for evt in items:
        st = EVENT_STATUS_FA.get(str(evt.get("status", "")), str(evt.get("status", "")))
        participants = len(evt.get("participantUserIds", []))
        sample = " · آزمایشی" if evt.get("isSampleData") else ""
        lines.append(f"• {evt.get('title')} ({st} · {participants} شرکت‌کننده{sample})")
    lines.append(f"مشاهده در سایت: {events_url(site_url)}")
    return "\n".join(lines)


def format_leaderboard(payload: dict[str, Any]) -> str:
    rankings = payload.get("rankings", [])
    period = payload.get("period", "all_time")
    if not rankings:
        return f"هنوز کاربری در لیگ ({period}) ثبت نشده است."
    lines = [f"لیگ کاربران ({period}):"]
    for row in rankings[:10]:
        lines.append(
            f"{row.get('rank')}. {row.get('displayName')} (@{row.get('username')}) — {row.get('points')} XP | Lv.{row.get('level')}"
        )
    return "\n".join(lines)


def format_missions(payload: dict[str, Any]) -> str:
    items = payload.get("items", [])
    if not items:
        return "مأموریت فعالی وجود ندارد."
    lines = ["مأموریت‌های فعال EmiX:"]
    for m in items:
        cadence = CADENCE_FA.get(str(m.get("cadence", "")), str(m.get("cadence", "")))
        lines.append(f"• {m.get('title')} ({cadence}) — +{m.get('pointsReward', 0)} XP")
    return "\n".join(lines)


def format_ai_answer(payload: dict[str, Any]) -> str:
    lines = [str(payload.get("answer", ""))]
    if payload.get("sampleDataInvolved"):
        lines.append("\nتوجه: بخشی از پاسخ بر اساس داده آزمایشی است.")
    sources = payload.get("sources", [])
    if sources:
        lines.append("\nمنابع:")
        for src in sources[:5]:
            lines.append(f"• {src.get('title')} — {src.get('url')}")
    return "\n".join(lines)