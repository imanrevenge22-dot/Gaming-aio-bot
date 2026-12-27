# EmiX.VI Python Bot (`aiogram 3` + Shared API)

ربات مستقل EmiX.VI که از طریق API مشترک و امن (`/api/v1`) با وب‌سایت هماهنگ است.

## نصب و اجرا

```bash
cd bot
python3 -m venv .venv
source .venv/bin/activate
cp .env.example .env
# مقدار EMIX_BOT_API_KEY را از پنل مدیریت سایت دریافت و تنظیم کنید
python3 -m emix_bot.cli /status
```

برای استفاده از آداپتر پیشنهادی `aiogram 3`:

```bash
pip install "aiogram>=3.10"
```

## فایل‌های کلیدی

- `emix_bot/urls.py` — رجیستری مرکزی لینک‌ها (`EMIX_SITE_URL`، پیش‌فرض `https://emixvi.ir`)
- `emix_bot/api_client.py` — کلاینت REST با Bearer Token، امضای اختیاری HMAC، کش کوتاه‌مدت (TTL) و Retry
- `emix_bot/commands.py` — روتر مشترک فرمان‌ها (`/status`, `/vehicles`, `/vehicle`, `/map`, `/guides`, `/guide`, `/events`, `/leaderboard`, `/missions`, `/link`, `/ai`)
- `emix_bot/aiogram_adapter.py` — آداپتر `aiogram 3` با منوی ۱۲ دکمه‌ای فارسی و دکمه شیشه‌ای «مشاهده روی نقشه»
- `emix_bot/telegram_adapter.py` و `emix_bot/discord_adapter.py` — آداپترهای جایگزین

## اجرای تست‌ها

```bash
python3 -m unittest discover -s tests -v
```