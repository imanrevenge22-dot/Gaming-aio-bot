"""Unified command router shared by CLI, aiogram 3, Telegram, and Discord adapters."""

from __future__ import annotations

from .api_client import EmiXApiClient, EmiXApiError
from .formatters import (
    format_ai_answer,
    format_events,
    format_guide_detail,
    format_guide_list,
    format_health,
    format_help,
    format_leaderboard,
    format_location_list,
    format_missions,
    format_vehicle_detail,
    format_vehicle_list,
)


def parse_command(raw_text: str) -> tuple[str, str]:
    cleaned = (raw_text or "").strip()
    if not cleaned:
        return "/help", ""
    normalized = cleaned if cleaned.startswith("/") else f"/{cleaned}"
    parts = normalized.split(maxsplit=1)
    cmd = parts[0].split("@", maxsplit=1)[0].lower()
    args = parts[1].strip() if len(parts) > 1 else ""
    return cmd, args


class BotCommandRouter:
    """Dispatches bot slash commands against the shared EmiX.VI API."""

    def __init__(self, api_client: EmiXApiClient) -> None:
        self.api = api_client

    def handle(
        self,
        raw_text: str,
        external_id: str | None = None,
        external_username: str | None = None,
    ) -> str:
        cmd, args = parse_command(raw_text)
        site_url = self.api.config.site_url
        try:
            if cmd in ("/start", "/help"):
                return format_help()
            if cmd == "/status":
                return format_health(self.api.health())
            if cmd == "/vehicles":
                page_data = self.api.list_vehicles(query=args)
                return format_vehicle_list(list(page_data.get("items", [])))
            if cmd == "/vehicle":
                if not args:
                    return "لطفاً کد یا نام ماشین را وارد کنید. مثال: /vehicle SMPL-GT1"
                matches = list(self.api.list_vehicles(query=args).get("items", []))
                if not matches:
                    return f"ماشینی با شناسه «{args}» پیدا نشد."
                return format_vehicle_detail(matches[0], site_url)
            if cmd == "/map":
                return format_location_list(self.api.list_locations(query=args), site_url)
            if cmd == "/guides":
                page_data = self.api.list_guides(query=args)
                return format_guide_list(list(page_data.get("items", [])), site_url)
            if cmd == "/guide":
                if not args:
                    return "لطفاً اسلاگ یا نام آموزش را وارد کنید. مثال: /guide sample-env-setup"
                matches = list(self.api.list_guides(query=args).get("items", []))
                if not matches:
                    return f"آموزشی با شناسه «{args}» پیدا نشد."
                return format_guide_detail(matches[0], site_url)
            if cmd == "/events":
                return format_events(self.api.list_events(), site_url)
            if cmd == "/leaderboard":
                period = args.lower() if args.lower() in ("weekly", "monthly", "all_time") else "all_time"
                return format_leaderboard(self.api.get_leaderboard(period=period))
            if cmd == "/missions":
                return format_missions(self.api.list_missions())
            if cmd == "/link":
                if not args:
                    return "لطفاً کد اتصال یک‌بارمصرف سایت را وارد کنید. مثال: /link LK-XXXXXXXX"
                if not external_id:
                    return "برای اتصال حساب، این دستور باید از داخل تلگرام یا دیسکورد ارسال شود."
                res = self.api.confirm_link_code(args, external_id, external_username or "user")
                username = res.get("user", {}).get("username", "")
                return f"حساب شما با موفقیت به حساب @{username} در EmiX.VI متصل شد."
            if cmd == "/ai":
                if not args:
                    return "سوال خود را بعد از /ai بنویسید."
                return format_ai_answer(self.api.ask_ai(args))
            return f"فرمان «{cmd}» شناخته نشد. برای فهرست فرمان‌ها از /help استفاده کنید."
        except EmiXApiError as err:
            return f"خطا در دریافت اطلاعات از API مشترک: {err}"