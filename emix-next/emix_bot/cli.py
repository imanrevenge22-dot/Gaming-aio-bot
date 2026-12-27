"""Interactive CLI runner for verifying the EmiX.VI bot without external tokens."""

from __future__ import annotations

import sys

from .api_client import EmiXApiClient
from .commands import BotCommandRouter
from .config import BotConfig


def main() -> int:
    config = BotConfig.from_env()
    client = EmiXApiClient(config)
    router = BotCommandRouter(client)

    print("EmiX.VI Bot CLI — برای خروج exit یا Ctrl+C را بزنید.")
    print(router.handle("/help"))

    while True:
        try:
            raw = input("\nemix> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nخروج از ربات.")
            return 0
        if raw.lower() in ("exit", "quit"):
            return 0
        print(router.handle(raw))


if __name__ == "__main__":
    sys.exit(main())