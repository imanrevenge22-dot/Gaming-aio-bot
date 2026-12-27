"""Optional Telegram adapter using python-telegram-bot v21+."""

from __future__ import annotations

from .api_client import EmiXApiClient
from .commands import BotCommandRouter
from .config import BotConfig


def run_telegram_bot() -> None:
    config = BotConfig.from_env()
    if not config.telegram_token:
        raise RuntimeError("متغیر محیطی TELEGRAM_BOT_TOKEN تنظیم نشده است.")

    try:
        from telegram import Update
        from telegram.ext import Application, CommandHandler, ContextTypes
    except ImportError as exc:
        raise RuntimeError(
            "کتابخانه python-telegram-bot نصب نیست. اجرا کنید: pip install 'python-telegram-bot>=21.0'"
        ) from exc

    router = BotCommandRouter(EmiXApiClient(config))

    async def dispatch(update: Update, _context: ContextTypes.DEFAULT_TYPE) -> None:
        if update.message and update.message.text:
            reply = router.handle(update.message.text)
            await update.message.reply_text(reply)

    app = Application.builder().token(config.telegram_token).build()
    for name in ("start", "help", "status", "vehicles", "vehicle", "map", "guides", "guide"):
        app.add_handler(CommandHandler(name, dispatch))

    app.run_polling()


if __name__ == "__main__":
    run_telegram_bot()