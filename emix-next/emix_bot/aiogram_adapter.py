"""aiogram 3 adapter for the EmiX.VI Telegram ecosystem bot.

Provides the full 12-item Persian menu matching Section 17 of the specification.
Requires optional dependency: pip install "aiogram>=3.10"
"""

from __future__ import annotations

from typing import Any

from .api_client import EmiXApiClient, EmiXApiError
from .commands import BotCommandRouter
from .config import BotConfig
from .urls import vehicle_on_map_url

# Canonical 12-button menu shared with the website Section 17 architecture
MAIN_MENU_BUTTONS: list[list[str]] = [
    ["🚗 ماشین‌ها", "🗺 نقشه"],
    ["📚 آموزش‌ها", "👤 پروفایل من"],
    ["🎯 مأموریت‌ها و دستاوردها", "🏆 لیگ کاربران"],
    ["❤️ علاقه‌مندی‌ها", "🔔 اعلان‌ها"],
    ["📅 رویدادها", "🎫 پشتیبانی"],
    ["🤖 EmiX AI", "⚙️ تنظیمات"],
]

BUTTON_TO_COMMAND: dict[str, str] = {
    "🚗 ماشین‌ها": "/vehicles",
    "🗺 نقشه": "/map",
    "📚 آموزش‌ها": "/guides",
    "🎯 مأموریت‌ها و دستاوردها": "/missions",
    "🏆 لیگ کاربران": "/leaderboard",
    "📅 رویدادها": "/events",
}


def build_aiogram_router(config: BotConfig) -> Any:
    """Create and configure an aiogram 3 Router connected to the shared EmiX.VI REST API."""
    try:
        from aiogram import F, Router
        from aiogram.filters import Command
        from aiogram.types import (
            InlineKeyboardButton,
            InlineKeyboardMarkup,
            KeyboardButton,
            Message,
            ReplyKeyboardMarkup,
        )
    except ImportError as exc:
        raise RuntimeError(
            'بسته aiogram 3 نصب نیست. برای اجرای این آداپتر اجرا کنید: pip install "aiogram>=3.10"'
        ) from exc

    api = EmiXApiClient(config)
    cmd_router = BotCommandRouter(api)
    router = Router(name="emix_vi_ecosystem")

    main_keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=label) for label in row] for row in MAIN_MENU_BUTTONS],
        resize_keyboard=True,
    )

    @router.message(Command("start", "help"))
    async def handle_start(message: Message) -> None:
        await message.answer(cmd_router.handle("/help"), reply_markup=main_keyboard)

    @router.message(Command("vehicle"))
    async def handle_vehicle(message: Message) -> None:
        text = message.text or ""
        reply = cmd_router.handle(text)
        parts = text.split(maxsplit=1)
        inline_markup = None
        if len(parts) > 1:
            try:
                items = list(api.list_vehicles(query=parts[1].strip()).get("items", []))
                if items:
                    v = items[0]
                    url = v.get("mapUrl") or vehicle_on_map_url(
                        str(v.get("code", "")), v.get("locationCode"), config.site_url
                    )
                    if url:
                        inline_markup = InlineKeyboardMarkup(
                            inline_keyboard=[
                                [InlineKeyboardButton(text="🗺 مشاهده روی نقشه", url=url)]
                            ]
                        )
            except EmiXApiError:
                pass
        await message.answer(reply, reply_markup=inline_markup or main_keyboard)

    @router.message(F.text.in_(set(BUTTON_TO_COMMAND.keys())))
    async def handle_menu_shortcut(message: Message) -> None:
        mapped = BUTTON_TO_COMMAND.get(message.text or "", "/help")
        await message.answer(cmd_router.handle(mapped), reply_markup=main_keyboard)

    @router.message(F.text.in_({"👤 پروفایل من", "❤️ علاقه‌مندی‌ها", "🔔 اعلان‌ها", "🎫 پشتیبانی", "⚙️ تنظیمات"}))
    async def handle_web_section_links(message: Message) -> None:
        await message.answer(
            f"برای مدیریت امن این بخش و همگام‌سازی حساب خود از طریق سایت {config.site_url} وارد شوید.\n"
            "برای اتصال تلگرام، کد دریافتی از پروفایل سایت را با دستور زیر ارسال کنید:\n/link LK-XXXXXXXX",
            reply_markup=main_keyboard,
        )

    @router.message(F.text == "🤖 EmiX AI")
    async def handle_ai_prompt(message: Message) -> None:
        await message.answer(
            "سوال خود را با پیشوند /ai ارسال کنید.\nمثال: /ai کدام ماشین‌ها موقعیت نقشه دارند؟",
            reply_markup=main_keyboard,
        )

    @router.message()
    async def handle_any_command(message: Message) -> None:
        user = message.from_user
        reply = cmd_router.handle(
            message.text or "",
            external_id=str(user.id) if user else None,
            external_username=(user.username or user.first_name) if user else None,
        )
        await message.answer(reply, reply_markup=main_keyboard)

    return router