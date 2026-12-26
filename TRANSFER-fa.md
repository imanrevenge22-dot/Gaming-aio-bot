# انتقال ربات به Bot-Hosting

**هنوز انجام نشده.** مراحل ۲ به بعد روی سرویس واقعی اثر دارند.

## ۱. پیش‌نیاز
- Python نسخه ۳.۱۰ یا بالاتر
- فایل‌ها: `bot.py`، `storage.py`، `requirements.txt`، و `.env` (از روی `.env.example`)
- دستور اجرا: `python bot.py`
- اگر پنل `requirements.txt` را خودکار نصب نمی‌کند: `pip install -r requirements.txt`

## ۲. قبل از انتقال
1. در Supabase از جدول `emix_bot_state` خروجی بگیرید و نگه دارید.
2. اگر در Render متغیر `DB_CHANNEL_ID` تنظیم شده، آخرین فایل بکاپ آن کانال را هم نگه دارید. ممکن است بخشی از داده‌ها فقط آنجا باشد.
3. سرویس `gaming-aio-bot` در Render را Suspend کنید.

## ۳. انتقال
1. Cron ورکر `emix-vi-bot` را غیرفعال کنید. وگرنه خبرها دوبار منتشر می‌شوند.
2. در `.env` مقدار `ALLOW_WEBHOOK_TAKEOVER=1` بگذارید و ربات را اجرا کنید.
3. پیام `Database loaded from Supabase` باید دیده شود. `/start` و `/panel` را امتحان کنید.
4. مقدار `ALLOW_WEBHOOK_TAKEOVER` را پاک کنید.

## بازگشت به Cloudflare
1. ربات Bot-Hosting را خاموش کنید.
2. در GitHub Actions، «Deploy EmiX.VI Worker» را با گزینه `register_webhook` اجرا کنید (کد همان Branch انتخابی منتشر می‌شود).
3. اگر Cron غیرفعال شده بود، دوباره فعالش کنید.

## محدودیت‌ها
- هر دو نسخه هم‌زمان اجرا نشوند.
- نسخه Worker مدیریت خودرو، چیت، آموزش و ارسال عکس کاربران را کامل ندارد؛ `bot.py` این بخش‌ها را دارد.
- روی سرویس واقعی تست نشده است.
