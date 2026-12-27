"""Optional Discord adapter using discord.py v2.4+."""

from __future__ import annotations

from .api_client import EmiXApiClient
from .commands import BotCommandRouter
from .config import BotConfig


def run_discord_bot() -> None:
    config = BotConfig.from_env()
    if not config.discord_token:
        raise RuntimeError("متغیر محیطی DISCORD_BOT_TOKEN تنظیم نشده است.")

    try:
        import discord
    except ImportError as exc:
        raise RuntimeError(
            "کتابخانه discord.py نصب نیست. اجرا کنید: pip install 'discord.py>=2.4.0'"
        ) from exc

    router = BotCommandRouter(EmiXApiClient(config))
    intents = discord.Intents.default()
    intents.message_content = True
    client = discord.Client(intents=intents)

    @client.event
    async def on_message(message: discord.Message) -> None:
        if message.author.bot:
            return
        content = (message.content or "").strip()
        if content.startswith("/"):
            reply = router.handle(content)
            await message.channel.send(reply)

    client.run(config.discord_token)


if __name__ == "__main__":
    run_discord_bot()