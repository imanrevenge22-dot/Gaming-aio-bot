import json
import unittest

from emix_bot.aiogram_adapter import MAIN_MENU_BUTTONS
from emix_bot.api_client import EmiXApiClient, EmiXApiError, compute_hmac_signature
from emix_bot.commands import BotCommandRouter, parse_command
from emix_bot.config import BotConfig
from emix_bot.urls import get_site_base_url, vehicle_on_map_url


def _base_config(cache_ttl: str = "30") -> BotConfig:
    return BotConfig.from_env(
        {
            "EMIX_API_BASE_URL": "http://localhost:3000/api/v1",
            "EMIX_SITE_URL": "https://emixvi.ir",
            "EMIX_BOT_API_KEY": "emx_test_key",
            "EMIX_WEBHOOK_SECRET": "test-secret",
            "EMIX_BOT_TIMEOUT_SECONDS": "5",
            "EMIX_BOT_CACHE_TTL_SECONDS": cache_ttl,
        }
    )


class TestEmiXBotEcosystem(unittest.TestCase):
    def test_urls_registry_and_no_fabricated_map_link(self) -> None:
        self.assertEqual(get_site_base_url("invalid"), "https://emixvi.ir")
        self.assertEqual(get_site_base_url("https://emixvi.ir/some/path"), "https://emixvi.ir")
        self.assertIsNone(vehicle_on_map_url("SMPL-SD3", None))
        self.assertEqual(
            vehicle_on_map_url("SMPL-GT1", "SMPL-MAP1"),
            "https://emixvi.ir/map?pin=SMPL-MAP1&vehicle=SMPL-GT1",
        )

    def test_parse_command_strips_mention(self) -> None:
        self.assertEqual(parse_command("/vehicle@EmiXBot SMPL-GT1"), ("/vehicle", "SMPL-GT1"))
        self.assertEqual(parse_command(""), ("/help", ""))

    def test_hmac_signature_format(self) -> None:
        sig = compute_hmac_signature("secret", "1700000000", '{"command":"/status"}')
        self.assertTrue(sig.startswith("sha256="))
        self.assertEqual(len(sig), 7 + 64)

    def test_ttl_cache_reuses_get_response(self) -> None:
        calls = 0

        def transport(method, url, headers, body, timeout):
            nonlocal calls
            calls += 1
            return 200, json.dumps({"items": [{"code": "SMPL-GT1", "name": "Test GT", "vehicleClass": "sport"}]})

        client = EmiXApiClient(_base_config("60"), transport=transport, max_retries=0)
        first = client.list_vehicles()
        second = client.list_vehicles()
        self.assertEqual(calls, 1)
        self.assertEqual(first, second)

    def test_transient_retry_recovers_from_503(self) -> None:
        attempts = 0

        def transport(method, url, headers, body, timeout):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return 503, json.dumps({"error": "temporary"})
            return 200, json.dumps({"status": "ok", "counts": {"vehicles": 4}})

        client = EmiXApiClient(_base_config("0"), transport=transport, max_retries=2)
        res = client.health()
        self.assertEqual(attempts, 2)
        self.assertEqual(res["status"], "ok")

    def test_router_ecosystem_commands_and_link_confirm(self) -> None:
        def transport(method, url, headers, body, timeout):
            if "/vehicles" in url:
                return 200, json.dumps(
                    {
                        "items": [
                            {
                                "code": "SMPL-GT1",
                                "name": "کوپه آزمایشی",
                                "vehicleClass": "sport",
                                "locationCode": "SMPL-MAP1",
                                "isSampleData": True,
                            }
                        ]
                    }
                )
            if "/events" in url:
                return 200, json.dumps({"items": [{"title": "تست رویداد", "status": "upcoming", "participantUserIds": ["u1"], "isSampleData": True}]})
            if "/leaderboard" in url:
                return 200, json.dumps({"period": "weekly", "rankings": [{"rank": 1, "displayName": "Ali", "username": "ali", "points": 250, "level": 2}]})
            if "/missions" in url:
                return 200, json.dumps({"items": [{"title": "حضور روزانه", "cadence": "daily", "pointsReward": 20}]})
            if "/account/link-confirm" in url and method == "POST":
                payload = json.loads(body.decode("utf-8"))
                self.assertEqual(payload["code"], "LK-12345678")
                return 200, json.dumps({"linked": True, "user": {"username": "ali"}})
            if "/ai/ask" in url:
                return 500, json.dumps({"error": "کلید GEMINI_API_KEY تنظیم نشده است."})
            return 404, json.dumps({"error": "not found"})

        client = EmiXApiClient(_base_config("0"), transport=transport, max_retries=0)
        router = BotCommandRouter(client)

        veh_reply = router.handle("/vehicle SMPL-GT1")
        self.assertIn("https://emixvi.ir/map?pin=SMPL-MAP1&vehicle=SMPL-GT1", veh_reply)
        self.assertIn("تست رویداد", router.handle("/events"))
        self.assertIn("250 XP", router.handle("/leaderboard weekly"))
        self.assertIn("حضور روزانه", router.handle("/missions"))
        self.assertIn("@ali", router.handle("/link LK-12345678", external_id="12345", external_username="ali_tg"))
        # Missing AI key must propagate honest error
        ai_reply = router.handle("/ai سلام")
        self.assertIn("GEMINI_API_KEY", ai_reply)

    def test_aiogram_menu_has_12_items(self) -> None:
        flat = [btn for row in MAIN_MENU_BUTTONS for btn in row]
        self.assertEqual(len(flat), 12)
        self.assertIn("🤖 EmiX AI", flat)
        self.assertIn("🚗 ماشین‌ها", flat)

    def test_invalid_config_rejected(self) -> None:
        with self.assertRaises(ValueError):
            BotConfig.from_env({"EMIX_API_BASE_URL": "ftp://invalid"})
        with self.assertRaises(ValueError):
            BotConfig.from_env({"EMIX_BOT_CACHE_TTL_SECONDS": "9999"})


if __name__ == "__main__":
    unittest.main()