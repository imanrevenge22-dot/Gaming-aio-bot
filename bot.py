import asyncio
import html
import json
import os
import secrets
import time
from urllib.parse import quote
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, Optional

import aiohttp
from aiohttp import web
from aiogram import BaseMiddleware, Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InlineQueryResultArticle,
    InputTextMessageContent,
    KeyboardButton,
    ReplyKeyboardMarkup,
    ReplyKeyboardRemove,
    TelegramObject,
    WebAppInfo,
)

from storage import SupabaseStore, load_env_file

load_env_file()

# ================= تنظیمات اولیه (قابل تغییر در Render یا همینجا) =================
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "imanxbnd").strip().lstrip("@").lower()
ADMIN_PANEL_CMD = "panel"
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "").strip()
ADMIN_CHAT_ID = None
ADMIN_AUTH_USER_ID = None
ADMIN_LOGIN_ATTEMPTS = {}
ADMIN_LOGIN_PENDING = set()

# اختیاری: آیدی عددی یک کانال خصوصی (مثلاً -1001234567890) برای بکاپ خودکار دیتابیس در Render رایگان
DB_CHANNEL_ID = os.getenv("DB_CHANNEL_ID", "").strip()

# اختیاری: کلید رایگان Google AI Studio برای ترجمه هوشمند و روان اخبار به فارسی
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()

WEBAPP_URL = os.getenv(
    "WEBAPP_URL", "https://imanrevenge22-dot.github.io/gaming-ai-studio/gta-vi-database/"
)
DB_FILE = "emix_db.json"

# اگر هر دو مقدار تنظیم شوند، ربات همان دیتابیس Supabase نسخه Cloudflare را استفاده می‌کند
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "").strip()
SUPABASE = SupabaseStore(SUPABASE_URL, SUPABASE_KEY) if SUPABASE_URL and SUPABASE_KEY else None
SUPABASE_LOCK = asyncio.Lock()
BACKGROUND_TASKS: set = set()

# آیدی ایموجی‌های پرمیوم (با فرستادن ایموجی پرمیوم به ربات، آیدی آن را بگیرید)
PREMIUM_EMOJIS = {
    "fire": "",
    "car": "",
    "map": "",
    "star": "",
    "check": "",
    "lock": "",
    "camera": "",
    "news": "",
}
# ==============================================================================

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()

DEFAULT_DB: Dict[str, Any] = {
    "settings": {
        "force_sub": True,
        "sub_channel": "@emiroxg",
        "force_phone": False,
        "target_channel": "@emiroxg",
        "news_channel": "@emiroxg",
        "require_approval": False,
        "maintenance": False,
        "auto_news": True,
        "news_hour_utc": 14,
        "rss_url": "https://graph.rockstargames.com/",
        "news_initialized": False,
        "online_countdown_text": "⏳ بخش آنلاین GTA VI و نسخه PC به‌زودی منتشر می‌شوند! اخبار لحظه‌ای در کانال قرار می‌گیرد.",
        "webapp_url": WEBAPP_URL,
    },
    "users": {},  # str(user_id): {"name": str, "phone": str, "banned": bool, "refs": int, "referred_by": str}
    "vehicles": {
        "vitello": {
            "name": "Pegassi Vitello",
            "category": "سوپراسپرت",
            "speed": "345 km/h",
            "location_text": "وایس سیتی - بلوار اوشن درایو (روبه‌روی هتل کازینو)",
            "car_photo": "https://images.unsplash.com/photo-1544636331-e26879cd4d9b?w=900",
            "map_photo": "https://images.unsplash.com/photo-1524661135-423995f22d0b?w=900",
            "query": "?vehicle=vitello",
        },
        "sfb1000": {
            "name": "Nagasaki SFB 1000",
            "category": "موتورسیکلت مسابقه‌ای",
            "speed": "318 km/h",
            "location_text": "بندر گلهورن - اسکله شمالی",
            "car_photo": "https://images.unsplash.com/photo-1558981806-ec527fa84c39?w=900",
            "map_photo": "https://images.unsplash.com/photo-1569336415962-a4bd9f69cd83?w=900",
            "query": "?vehicle=sfb1000",
        },
        "tulip": {
            "name": "Declasse '72 Tulip",
            "category": "ماسل کلاسیک",
            "speed": "255 km/h",
            "location_text": "لئونیدا کیز - جاده ساحلی",
            "car_photo": "https://images.unsplash.com/photo-1552519507-da3b142c6e3d?w=900",
            "map_photo": "https://images.unsplash.com/photo-1524661135-423995f22d0b?w=900",
            "query": "?vehicle=tulip",
        },
        "sanchez": {
            "name": "Maibatsu Sanchez",
            "category": "موتور کراس / آفرود",
            "speed": "215 km/h",
            "location_text": "کوهستان کالاگا - مسیر خاکی قله",
            "car_photo": "https://images.unsplash.com/photo-1568772585407-9361f9bf3a87?w=900",
            "map_photo": "https://images.unsplash.com/photo-1569336415962-a4bd9f69cd83?w=900",
            "query": "?vehicle=sanchez",
        },
    },
    "cheats": [
        {
            "id": "c1",
            "platform": "PS5",
            "title": "کاهش سطح تعقیب پلیس",
            "code": "R1, R1, Circle, R2, Right, Left, Right, Left",
        },
        {
            "id": "c2",
            "platform": "PS5",
            "title": "پر شدن جان و جلیقه ضدگلوله",
            "code": "Circle, L1, Triangle, R2, X, Square, Circle, Right",
        },
        {
            "id": "c3",
            "platform": "Xbox",
            "title": "کاهش سطح تعقیب پلیس",
            "code": "RB, RB, B, RT, Right, Left, Right, Left",
        },
        {
            "id": "c4",
            "platform": "Xbox",
            "title": "اسپاون موتور کراس Sanchez",
            "code": "B, A, LB, B, B, LB, B, RB, RT, LT, LB, LB",
        },
    ],
    "tutorials": [
        {
            "id": "t1",
            "title": "🎬 آموزش پولدار شدن سریع در ابتدای بازی",
            "type": "link",
            "content": "https://t.me/emiroxg",
            "desc": "بهترین روش‌های کسب درآمد در ساعات اولیه ورود به وایس سیتی",
        }
    ],
    "votes": {},  # message_key: {"count": int, "voters": [user_id]}
    "posted_news_links": [],
    "news_initialized_sources": [],
    "last_news_date": "",
}


def fill_defaults(data: Dict[str, Any]) -> Dict[str, Any]:
    for k, v in DEFAULT_DB.items():
        if k not in data:
            data[k] = json.loads(json.dumps(v))
    for sk, sv in DEFAULT_DB["settings"].items():
        data["settings"].setdefault(sk, sv)
    return data


def load_db() -> Dict[str, Any]:
    if os.path.exists(DB_FILE):
        try:
            with open(DB_FILE, "r", encoding="utf-8") as f:
                return fill_defaults(json.load(f))
        except Exception as e:
            # ادامه با داده پیش‌فرض باعث پاک‌شدن داده‌های واقعی می‌شود
            raise RuntimeError(f"{DB_FILE} is damaged, fix or restore it first: {e}") from e
    return json.loads(json.dumps(DEFAULT_DB))


DB: Dict[str, Any] = load_db()
ADMIN_AUTHENTICATED = False


async def backup_db_to_telegram():
    if not DB_CHANNEL_ID:
        return
    try:
        raw = json.dumps(DB, ensure_ascii=False, indent=2).encode("utf-8")
        doc = BufferedInputFile(raw, filename=DB_FILE)
        msg = await bot.send_document(
            chat_id=int(DB_CHANNEL_ID),
            document=doc,
            caption=f"🗄 بکاپ خودکار دیتابیس EmiX.VI\n🕒 {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        )
        await bot.pin_chat_message(
            chat_id=int(DB_CHANNEL_ID), message_id=msg.message_id, disable_notification=True
        )
    except Exception as e:
        print(f"Telegram DB backup warning: {e}")


async def restore_db_from_telegram():
    global DB
    if not DB_CHANNEL_ID or os.path.exists(DB_FILE):
        return
    try:
        chat = await bot.get_chat(int(DB_CHANNEL_ID))
        if chat.pinned_message and chat.pinned_message.document:
            file_info = await bot.get_file(chat.pinned_message.document.file_id)
            bio = await bot.download_file(file_info.file_path)
            content = bio.read().decode("utf-8")
            DB = json.loads(content)
            with open(DB_FILE, "w", encoding="utf-8") as f:
                json.dump(DB, f, ensure_ascii=False, indent=2)
            print("Database restored from Telegram backup channel.")
    except Exception as e:
        print(f"Telegram DB restore warning: {e}")


async def sync_supabase():
    if not SUPABASE:
        return
    async with SUPABASE_LOCK:
        try:
            await SUPABASE.save(DB)
        except Exception as e:
            print(f"Supabase save warning (will retry): {e}")


async def supabase_flush_loop():
    while True:
        await asyncio.sleep(60)
        await sync_supabase()


def run_in_background(coro):
    task = asyncio.get_running_loop().create_task(coro)
    BACKGROUND_TASKS.add(task)
    task.add_done_callback(BACKGROUND_TASKS.discard)


def save_db(sync_cloud: bool = True):
    tmp = DB_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(DB, f, ensure_ascii=False, indent=2)
    os.replace(tmp, DB_FILE)
    if SUPABASE:
        try:
            run_in_background(sync_supabase())
        except RuntimeError:
            pass
    if sync_cloud and DB_CHANNEL_ID:
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(backup_db_to_telegram())
        except RuntimeError:
            pass


def pe(key: str, fallback: str) -> str:
    emoji_id = PREMIUM_EMOJIS.get(key, "").strip()
    if emoji_id:
        return f'<tg-emoji emoji-id="{emoji_id}">{fallback}</tg-emoji>'
    return fallback


def btn(
    text: str,
    callback_data: Optional[str] = None,
    url: Optional[str] = None,
    web_app: Optional[WebAppInfo] = None,
    switch_inline_query_current_chat: Optional[str] = None,
    style: Optional[str] = None,
    emoji_key: Optional[str] = None,
) -> InlineKeyboardButton:
    kwargs: Dict[str, Any] = {"text": text}
    if callback_data:
        kwargs["callback_data"] = callback_data
    elif url:
        kwargs["url"] = url
    elif web_app:
        kwargs["web_app"] = web_app
    elif switch_inline_query_current_chat is not None:
        kwargs["switch_inline_query_current_chat"] = switch_inline_query_current_chat

    fields = getattr(InlineKeyboardButton, "model_fields", {})
    if style and "style" in fields:
        kwargs["style"] = style
    if emoji_key and "icon_custom_emoji_id" in fields:
        eid = PREMIUM_EMOJIS.get(emoji_key, "").strip()
        if eid:
            kwargs["icon_custom_emoji_id"] = eid

    return InlineKeyboardButton(**kwargs)


class States(StatesGroup):
    # قفل شماره و جستجو و پشتیبانی
    waiting_phone = State()
    waiting_search = State()
    waiting_support = State()
    # ارسال پست توسط کاربر
    sub_type = State()
    sub_photo = State()
    sub_title = State()
    sub_caption = State()
    sub_confirm = State()
    # ورود به پنل ادمین
    admin_username = State()
    admin_password = State()
    # تنظیمات متنی ادمین
    admin_set_sub_channel = State()
    admin_set_target_channel = State()
    admin_set_news_channel = State()
    admin_set_countdown = State()
    admin_set_webapp = State()
    admin_broadcast = State()
    admin_ban_user = State()
    admin_reply_user = State()
    # افزودن ماشین جدید در پنل ادمین
    admin_v_name = State()
    admin_v_cat = State()
    admin_v_speed = State()
    admin_v_loc_text = State()
    admin_v_car_photo = State()
    admin_v_map_photo = State()
    # افزودن چیت در پنل ادمین
    admin_c_platform = State()
    admin_c_title = State()
    admin_c_code = State()
    # افزودن آموزش در پنل ادمین
    admin_t_title = State()
    admin_t_desc = State()
    admin_t_media = State()


def register_user(user: types.User, ref_by: Optional[str] = None):
    uid = str(user.id)
    if uid not in DB["users"]:
        DB["users"][uid] = {
            "name": user.full_name,
            "username": user.username or "",
            "phone": "",
            "banned": False,
            "refs": 0,
            "referred_by": "",
            "registered_at": datetime.now(timezone.utc).isoformat(),
            "last_active_at": datetime.now(timezone.utc).isoformat(),
        }
        if ref_by and ref_by != uid and ref_by in DB["users"]:
            DB["users"][uid]["referred_by"] = ref_by
            DB["users"][ref_by]["refs"] = DB["users"][ref_by].get("refs", 0) + 1
        save_db(sync_cloud=False)
    else:
        DB["users"][uid]["name"] = user.full_name
        DB["users"][uid]["username"] = user.username or ""
        DB["users"][uid]["last_active_at"] = datetime.now(timezone.utc).isoformat()


async def check_channel_sub(user_id: int) -> bool:
    if not DB["settings"].get("force_sub", True):
        return True
    ch = DB["settings"].get("sub_channel", "@emiroxg").strip()
    if not ch:
        return True
    try:
        member = await bot.get_chat_member(chat_id=ch, user_id=user_id)
        return member.status in ["member", "administrator", "creator"]
    except Exception as e:
        print(f"Sub check warning: {e}")
        return False


def join_keyboard() -> InlineKeyboardMarkup:
    ch = DB["settings"].get("sub_channel", "@emiroxg").lstrip("@")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                btn(
                    text="📢 عضویت در کانال EmiX Game",
                    url=f"https://t.me/{ch}",
                    style="primary",
                    emoji_key="star",
                )
            ],
            [
                btn(
                    text="✅ عضو شدم (تأیید عضویت)",
                    callback_data="check_sub",
                    style="success",
                    emoji_key="check",
                )
            ],
        ]
    )


def phone_request_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(
                    text="📱 ارسال شماره موبایل و تأیید حساب",
                    request_contact=True,
                )
            ]
        ],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


# ================= میان‌افزار امنیتی سراسری (بن، تعمیرات، جوین اجباری، شماره) =================
class SecurityMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if not user or user.is_bot:
            return await handler(event, data)

        register_user(user)
        uid = str(user.id)

        # اجازه عبور دستور ورود و مراحل احراز هویت پنل از محدودیت‌های عمومی
        if isinstance(event, types.Message) and event.text:
            command = event.text.split(maxsplit=1)[0].split("@")[0]
            if command == "/panel" or event.text.strip().casefold() in {"پنل", "پنل مدیریت"}:
                return await handler(event, data)
        if user.id == ADMIN_AUTH_USER_ID:
            return await handler(event, data)
        if user.id in ADMIN_LOGIN_PENDING:
            fsm_context = data.get("state")
            current_state = await fsm_context.get_state() if fsm_context else None
            if current_state in (States.admin_username.state, States.admin_password.state):
                return await handler(event, data)
            ADMIN_LOGIN_PENDING.discard(user.id)

        # حساب تلگرام تعیین‌شده برای مدیریت از محدودیت‌های عمومی معاف است
        if (user.username or "").lower() == ADMIN_USERNAME:
            return await handler(event, data)

        # ۱. بررسی مسدودیت (Ban)
        if DB["users"].get(uid, {}).get("banned", False):
            if isinstance(event, types.Message):
                await event.answer("⛔ حساب شما توسط مدیریت مسدود شده است.")
            elif isinstance(event, types.CallbackQuery):
                await event.answer("⛔ حساب شما مسدود است.", show_alert=True)
            return

        # ۲. بررسی حالت تعمیرات
        if DB["settings"].get("maintenance", False):
            msg_text = "🛠 <b>ربات در حال به‌روزرسانی و تعمیرات است.</b>\nلطفاً دقایقی دیگر مجدداً تلاش کنید."
            if isinstance(event, types.Message):
                await event.answer(msg_text)
            elif isinstance(event, types.CallbackQuery):
                await event.answer("🛠 ربات در حالت تعمیرات است.", show_alert=True)
            return

        # ۳. اجازه به دکمه بررسی عضویت
        if isinstance(event, types.CallbackQuery) and event.data == "check_sub":
            return await handler(event, data)

        # ۴. قفل جوین اجباری
        if not await check_channel_sub(user.id):
            ch = DB["settings"].get("sub_channel", "@emiroxg")
            lock_text = (
                f"{pe('lock', '🔒')} <b>قفل عضویت اجباری فعال است</b>\n\n"
                f"برای دسترسی به نقشه GTA VI، گالری کامل ماشین‌ها و مکان اسپاون‌ها، "
                f"ابتدا در کانال {html.escape(ch)} عضو شوید:"
            )
            if isinstance(event, types.Message):
                await event.answer(lock_text, reply_markup=join_keyboard())
            elif isinstance(event, types.CallbackQuery):
                await event.answer("❌ ابتدا باید در کانال عضو شوید!", show_alert=True)
                if event.message:
                    await event.message.answer(lock_text, reply_markup=join_keyboard())
            return

        # ۵. قفل دریافت شماره تماس (در صورت فعال بودن توسط ادمین)
        if DB["settings"].get("force_phone", False):
            has_phone = bool(DB["users"].get(uid, {}).get("phone"))
            if not has_phone:
                if isinstance(event, types.Message) and event.contact:
                    return await handler(event, data)
                phone_text = (
                    "📱 <b>تأیید شماره موبایل</b>\n\n"
                    "برای جلوگیری از اسپم و استفاده از امکانات ربات، روی دکمه زیر بزنید تا شماره شما تأیید شود:"
                )
                if isinstance(event, types.Message):
                    await event.answer(phone_text, reply_markup=phone_request_keyboard())
                elif isinstance(event, types.CallbackQuery):
                    await event.answer("ابتدا شماره موبایل خود را تأیید کنید.", show_alert=True)
                    if event.message:
                        await event.message.answer(
                            phone_text, reply_markup=phone_request_keyboard()
                        )
                return

        return await handler(event, data)


dp.message.middleware(SecurityMiddleware())
dp.callback_query.middleware(SecurityMiddleware())


def cancel_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[[btn("❌ لغو عملیات", callback_data="cancel_op", style="danger")]]
    )


def main_reply_kb() -> ReplyKeyboardMarkup:
    webapp = DB["settings"].get("webapp_url", WEBAPP_URL)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🗺️ مینی‌اپ نقشه تعاملی GTA VI", web_app=WebAppInfo(url=webapp))],
            [
                KeyboardButton(text="🚘 گالری ماشین‌ها و مکان‌ها"),
                KeyboardButton(text="📸 ارسال عکس به چنل"),
            ],
            [
                KeyboardButton(text="🎮 کد تقلب‌ها (Cheats)"),
                KeyboardButton(text="🎓 آموزش‌های بازی"),
            ],
            [
                KeyboardButton(text="📰 اخبار و آنلاین"),
                KeyboardButton(text="🎁 دعوت دوستان"),
                KeyboardButton(text="💬 پشتیبانی"),
            ],
        ],
        resize_keyboard=True,
    )


def main_inline_kb() -> InlineKeyboardMarkup:
    webapp = DB["settings"].get("webapp_url", WEBAPP_URL)
    ch = DB["settings"].get("sub_channel", "@emiroxg").lstrip("@")
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                btn(
                    text="🗺️ باز کردن نقشه تعاملی GTA VI",
                    web_app=WebAppInfo(url=webapp),
                    style="primary",
                    emoji_key="map",
                )
            ],
            [
                btn(
                    text="🚘 گالری کامل ماشین‌ها",
                    callback_data="browse_vehicles",
                    style="success",
                    emoji_key="car",
                ),
                btn(
                    text="🔍 جست‌وجوی سریع",
                    switch_inline_query_current_chat="",
                ),
            ],
            [
                btn(
                    text="🎮 کد تقلب‌ها (PS5 / Xbox)",
                    callback_data="menu_cheats",
                ),
                btn(
                    text="🎓 آموزش‌های بازی",
                    callback_data="menu_tutorials",
                ),
            ],
            [
                btn(
                    text="📸 ارسال عکس ماشین / راز مخفی",
                    callback_data="start_submit",
                    emoji_key="camera",
                )
            ],
            [
                btn(text="📰 اخبار و وضعیت آنلاین", callback_data="menu_news", emoji_key="news"),
                btn(text="✈️ کانال رسمی", url=f"https://t.me/{ch}"),
            ],
        ]
    )


# ================= دریافت شماره تماس =================
@dp.message(F.contact)
async def handle_contact(message: types.Message):
    if message.contact.user_id != message.from_user.id:
        await message.answer("⚠️ لطفاً فقط شماره خودتان را با دکمه زیر ارسال کنید.")
        return
    uid = str(message.from_user.id)
    register_user(message.from_user)
    DB["users"][uid]["phone"] = message.contact.phone_number
    save_db()
    await message.answer(
        f"{pe('check', '✅')} شماره موبایل شما با موفقیت تأیید شد!",
        reply_markup=main_reply_kb(),
    )
    await message.answer("👇 منوی اصلی ربات:", reply_markup=main_inline_kb())


# ================= استارت و تأیید عضویت =================
@dp.message(CommandStart())
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    args = message.text.split(maxsplit=1)
    ref_by = args[1].strip() if len(args) > 1 and args[1].strip().isdigit() else None
    register_user(message.from_user, ref_by=ref_by)

    welcome = (
        f"{pe('fire', '🔥')} سلام <b>{html.escape(message.from_user.first_name)}</b> عزیز!\n\n"
        f"به مرجع کامل <b>EmiX.VI | GTA VI</b> خوش آمدید {pe('star', '🎮')}\n\n"
        f"• مشاهده <b>عکس تمام خودروها و موتورها</b> به همراه <b>عکس دقیق مکان اسپاون</b> روی نقشه\n"
        f"• کد تقلب‌های PS5 و Xbox و آموزش‌های کامل بازی\n"
        f"• ارسال عکس ماشین یا ایستر اگ‌های کشف‌شده مستقیم به کانال"
    )
    await message.answer(welcome, reply_markup=main_reply_kb())
    await message.answer(f"{pe('star', '👇')} <b>از منوی زیر انتخاب کنید:</b>", reply_markup=main_inline_kb())


@dp.callback_query(F.data == "check_sub")
async def check_sub_cb(callback: types.CallbackQuery):
    if await check_channel_sub(callback.from_user.id):
        await callback.message.delete()
        await callback.message.answer(
            f"{pe('check', '✅')} عضویت شما تأیید شد!", reply_markup=main_reply_kb()
        )
        await callback.message.answer("👇 منوی اصلی:", reply_markup=main_inline_kb())
    else:
        await callback.answer("❌ هنوز در کانال عضو نشده‌اید!", show_alert=True)


@dp.callback_query(F.data == "cancel_op")
async def cancel_op_cb(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("❌ عملیات لغو شد.")
    await callback.answer()


# ================= گالری کامل خودروها از دیتابیس سایت =================
VEHICLE_DATA_URL = "https://raw.githubusercontent.com/imanrevenge22-dot/gaming-ai-studio/main/gta-vi-database/safe-map-data.json"
VEHICLE_CACHE: list[dict[str, Any]] = []
VEHICLE_CACHE_AT = 0.0
VEHICLE_CACHE_TTL = 600
VEHICLES_PER_PAGE = 10


def vehicle_category(item: dict[str, Any]) -> str:
    value = " ".join(str(item.get(k, "")) for k in ("name", "type", "description")).lower()
    if any(word in value for word in (
        "motorcycle", "motorbike", "scooter", "bike", "manchez", "avarus",
        "daemon", "carbon rs", "bati", "faggio", "sanchez", "nagasaki",
        "dirt bike", "dirtbike", "chopper", "موتور"
    )):
        return "moto"
    if any(word in value for word in (
        "boat", "dinghy", "jet ski", "seashark", "yacht", "tug", "marquis",
        "watercraft", "helicopter", "plane", "aircraft", "volatus", "mammatus",
        "maverick", "frogger", "buzzard", "hydra", "hangar", "قایق", "هواپیما"
    )):
        return "other"
    return "car"


async def get_site_vehicles(force: bool = False) -> list[dict[str, Any]]:
    global VEHICLE_CACHE, VEHICLE_CACHE_AT
    now = time.monotonic()
    if VEHICLE_CACHE and not force and now - VEHICLE_CACHE_AT < VEHICLE_CACHE_TTL:
        return VEHICLE_CACHE
    timeout = aiohttp.ClientTimeout(total=18)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(VEHICLE_DATA_URL) as response:
                response.raise_for_status()
                payload = await response.json(content_type=None)
        records = payload.get("locations", []) if isinstance(payload, dict) else []
        if isinstance(payload, dict):
            records = records or payload.get("places", [])
        VEHICLE_CACHE = [
            item for item in records
            if isinstance(item, dict) and item.get("kind") == "vehicle" and item.get("id")
        ]
        VEHICLE_CACHE.sort(key=lambda item: str(item.get("name", "")).casefold())
        VEHICLE_CACHE_AT = now
    except Exception:
        if not VEHICLE_CACHE:
            # اگر دیتابیس سایت موقتاً در دسترس نبود، فهرست محلی قدیمی همچنان قابل استفاده است.
            VEHICLE_CACHE = [
                {"id": key, "name": value.get("name", key), "type": value.get("category", ""),
                 "description": value.get("location_text", ""), "kind": "vehicle"}
                for key, value in DB.get("vehicles", {}).items()
            ]
    return VEHICLE_CACHE


def vehicles_category_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [btn("🚘 ماشین‌ها", callback_data="vehpg:car:0"),
         btn("🏍️ موتورها", callback_data="vehpg:moto:0")],
        [btn("🚤 سایر وسایل", callback_data="vehpg:other:0"),
         btn("🌐 همه وسایل", callback_data="vehpg:all:0")],
        [btn("🗺️ باز کردن نقشه سایت", url=WEBAPP_URL.rstrip("/") + "/map.html")],
    ])


def vehicles_page_keyboard(items: list[dict[str, Any]], category: str, page: int, total_pages: int) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        name = str(item.get("name") or "وسیله نقلیه بدون نام")
        vid = str(item.get("id", ""))
        icon = "🏍️" if vehicle_category(item) == "moto" else ("🚤" if vehicle_category(item) == "other" else "🚘")
        rows.append([btn(f"{icon} {name[:48]}", callback_data=f"vehdb:{vid}")])
    nav = []
    if page > 0:
        nav.append(btn("⬅️ قبلی", callback_data=f"vehpg:{category}:{page-1}"))
    nav.append(btn(f"📄 {page+1}/{max(total_pages, 1)}", callback_data="veh_noop"))
    if page + 1 < total_pages:
        nav.append(btn("بعدی ➡️", callback_data=f"vehpg:{category}:{page+1}"))
    rows.append(nav)
    rows.append([btn("🔙 دسته‌بندی‌ها", callback_data="browse_vehicles")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


async def send_vehicle_page(message: types.Message, category: str, page: int):
    all_items = await get_site_vehicles()
    items = all_items if category == "all" else [x for x in all_items if vehicle_category(x) == category]
    total_pages = max(1, (len(items) + VEHICLES_PER_PAGE - 1) // VEHICLES_PER_PAGE)
    page = max(0, min(page, total_pages - 1))
    current = items[page * VEHICLES_PER_PAGE:(page + 1) * VEHICLES_PER_PAGE]
    labels = {"all": "همه وسایل", "car": "ماشین‌ها", "moto": "موتورها", "other": "سایر وسایل"}
    text = (
        f"🚘 <b>گالری {labels.get(category, 'وسایل نقلیه')} GTA VI</b>\n"
        f"📦 تعداد در این دسته: <b>{len(items)}</b> از {len(all_items)} وسیله\n\n"
        "برای دیدن مشخصات هر وسیله روی دکمه نام آن بزن؛ سپس می‌توانی همان مورد را روی نقشه باز کنی."
    )
    await message.answer(text, reply_markup=vehicles_page_keyboard(current, category, page, total_pages))


@dp.callback_query(F.data == "browse_vehicles")
@dp.message(F.text == "🚘 گالری ماشین‌ها و مکان‌ها")
async def show_vehicles_menu(event: types.Message | types.CallbackQuery):
    items = await get_site_vehicles()
    text = (
        "🚘 <b>گالری خودروها و وسایل نقلیه GTA VI</b>\n\n"
        f"📚 آرشیو سایت: <b>{len(items)}</b> وسیله نقلیه\n"
        "دسته‌بندی موردنظرت را انتخاب کن. هر صفحه چند وسیله دارد و با زدن نام هرکدام، مشخصات و لینک نقشه همان وسیله نمایش داده می‌شود."
    )
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text, reply_markup=vehicles_category_keyboard())
        await event.answer()
    else:
        await event.answer(text, reply_markup=vehicles_category_keyboard())


@dp.callback_query(F.data.startswith("vehpg:"))
async def show_vehicles_page(callback: types.CallbackQuery):
    _, category, page_text = callback.data.split(":", 2)
    if category not in {"all", "car", "moto", "other"}:
        await callback.answer("دسته‌بندی نامعتبر است.", show_alert=True)
        return
    await send_vehicle_page(callback.message, category, int(page_text))
    await callback.answer()


@dp.callback_query(F.data == "veh_noop")
async def vehicle_page_noop(callback: types.CallbackQuery):
    await callback.answer()


@dp.callback_query(F.data.startswith("vehdb:"))
async def show_site_vehicle_detail(callback: types.CallbackQuery):
    vid = callback.data.split(":", 1)[1]
    vehicles = await get_site_vehicles()
    item = next((x for x in vehicles if str(x.get("id")) == vid), None)
    if not item:
        await callback.answer("این وسیله در دیتابیس پیدا نشد؛ گالری را دوباره باز کن.", show_alert=True)
        return
    name = str(item.get("name") or "وسیله نقلیه")
    category = vehicle_category(item)
    category_label = {"car": "ماشین", "moto": "موتور", "other": "سایر وسیله نقلیه"}[category]
    description = str(item.get("description") or "توضیحات بیشتری در دیتابیس ثبت نشده است.")
    region = str(item.get("region") or "ثبت نشده")
    item_type = str(item.get("type") or "وسیله نقلیه")
    x, y = item.get("x"), item.get("y")
    webapp = DB.get("settings", {}).get("webapp_url", WEBAPP_URL).rstrip("/")
    map_url = f"{webapp}/map.html?vehicle={quote(vid)}"
    caption = (
        f"🚘 <b>{html.escape(name)}</b>\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"🏷 <b>دسته:</b> {category_label}\n"
        f"🚗 <b>نوع:</b> {html.escape(item_type)}\n"
        f"📍 <b>منطقه:</b> {html.escape(region)}\n"
        f"📝 <b>توضیحات:</b> {html.escape(description[:700])}\n"
        f"🧭 <b>مختصات:</b> {html.escape(str(x))} ، {html.escape(str(y))}\n"
        f"🆔 <code>{html.escape(vid)}</code>\n\n"
        "برای دیدن موقعیت همین وسیله، دکمه زیر را بزن."
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("📍 نمایش همین وسیله روی نقشه", url=map_url, style="success")],
        [btn("🔙 بازگشت به همه دسته‌ها", callback_data="browse_vehicles")],
    ])
    await callback.message.answer(caption, reply_markup=kb, disable_web_page_preview=True)
    await callback.answer()


@dp.callback_query(F.data.startswith("veh:"))
async def show_legacy_vehicle_detail(callback: types.CallbackQuery):
    vid = callback.data.split(":", 1)[1]
    v = DB.get("vehicles", {}).get(vid)
    if not v:
        await callback.answer("❌ این وسیله یافت نشد.", show_alert=True)
        return
    webapp = DB.get("settings", {}).get("webapp_url", WEBAPP_URL).rstrip("/")
    map_url = f"{webapp}/map.html?vehicle_name={quote(v['name'])}"
    caption = (
        f"🚘 <b>{html.escape(v['name'])}</b>\n"
        f"🏷 دسته‌بندی: {html.escape(v.get('category', 'نامشخص'))}\n"
        f"📍 منطقه: {html.escape(v.get('location_text', 'نامشخص'))}"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [btn("📍 نمایش روی نقشه سایت", url=map_url, style="success")],
        [btn("🔙 بازگشت", callback_data="browse_vehicles")],
    ])
    try:
        await callback.message.answer_photo(v["car_photo"], caption=caption, reply_markup=kb)
    except Exception:
        await callback.message.answer(caption, reply_markup=kb)
    await callback.answer()


# ================= جست‌وجوی سریع Inline در همه چت‌ها =================
@dp.inline_query()
async def inline_vehicle_search(inline_query: types.InlineQuery):
    q = inline_query.query.lower().strip()
    results = []
    for vid, v in DB["vehicles"].items():
        if not q or q in vid.lower() or q in v["name"].lower() or q in v.get("category", "").lower():
            text = (
                f"🚘 <b>{html.escape(v['name'])}</b> ({html.escape(v.get('category', ''))})\n"
                f"⚡ سرعت: {html.escape(v.get('speed', ''))}\n"
                f"📍 مکان اسپاون: {html.escape(v.get('location_text', ''))}\n"
                f"🔗 {DB['settings'].get('sub_channel', '@emiroxg')}"
            )
            results.append(
                InlineQueryResultArticle(
                    id=vid,
                    title=v["name"],
                    description=f"{v.get('category', '')} | {v.get('location_text', '')}",
                    input_message_content=InputTextMessageContent(message_text=text),
                )
            )
    await inline_query.answer(results[:20], cache_time=5)


# ================= کد تقلب‌ها (Cheats) =================
@dp.callback_query(F.data == "menu_cheats")
@dp.message(F.text == "🎮 کد تقلب‌ها (Cheats)")
async def cheats_menu(event: types.Message | types.CallbackQuery):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                btn("🎮 کدهای PS5", callback_data="cheats:PS5", style="primary"),
                btn("🟢 کدهای Xbox", callback_data="cheats:Xbox", style="success"),
            ]
        ]
    )
    text = f"{pe('star', '🎮')} <b>مرجع کد تقلب‌های GTA VI</b>\n\nپلتفرم خود را انتخاب کنید:"
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text, reply_markup=kb)
        await event.answer()
    else:
        await event.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("cheats:"))
async def show_platform_cheats(callback: types.CallbackQuery):
    plat = callback.data.split(":", 1)[1]
    items = [c for c in DB["cheats"] if c.get("platform", "").lower() == plat.lower()]
    if not items:
        await callback.answer(f"هنوز کد تقلبی برای {plat} ثبت نشده است.", show_alert=True)
        return

    lines = [f"🎮 <b>کد تقلب‌های GTA VI نسخه {html.escape(plat)}:</b>\n"]
    for c in items:
        lines.append(f"🔹 <b>{html.escape(c['title'])}:</b>\n<code>{html.escape(c['code'])}</code>\n")
    await callback.message.answer("\n".join(lines))
    await callback.answer()


# ================= آموزش‌های بازی (پویا از پنل ادمین) =================
@dp.callback_query(F.data == "menu_tutorials")
@dp.message(F.text == "🎓 آموزش‌های بازی")
async def tutorials_menu(event: types.Message | types.CallbackQuery):
    tuts = DB.get("tutorials", [])
    if not tuts:
        msg = "🎓 هنوز آموزشی ثبت نشده است. به‌زودی ویدیوها و راهنماها اضافه می‌شوند."
        if isinstance(event, types.CallbackQuery):
            await event.answer(msg, show_alert=True)
        else:
            await event.answer(msg)
        return

    rows = []
    for t in tuts:
        if t.get("type") == "link":
            rows.append([btn(text=t["title"], url=t["content"], style="primary")])
        else:
            rows.append([btn(text=t["title"], callback_data=f"tut:{t['id']}", style="success")])

    kb = InlineKeyboardMarkup(inline_keyboard=rows)
    text = f"{pe('star', '🎓')} <b>بخش آموزش‌ها و راهنمای GTA VI</b>\n\nروی عنوان آموزش مورد نظر بزنید:"
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text, reply_markup=kb)
        await event.answer()
    else:
        await event.answer(text, reply_markup=kb)


@dp.callback_query(F.data.startswith("tut:"))
async def send_tutorial_video(callback: types.CallbackQuery):
    tid = callback.data.split(":", 1)[1]
    tut = next((t for t in DB.get("tutorials", []) if t["id"] == tid), None)
    if not tut:
        await callback.answer("❌ آموزش یافت نشد.", show_alert=True)
        return

    caption = f"🎓 <b>{html.escape(tut['title'])}</b>\n\n{html.escape(tut.get('desc', ''))}"
    try:
        await callback.message.answer_video(video=tut["content"], caption=caption)
    except Exception:
        await callback.message.answer(f"{caption}\n🔗 {tut['content']}")
    await callback.answer()


# ================= ارسال عکس ماشین یا راز مخفی به چنل + رأی‌گیری =================
@dp.callback_query(F.data == "start_submit")
@dp.message(F.text == "📸 ارسال عکس به چنل")
async def start_submission(event: types.Message | types.CallbackQuery, state: FSMContext):
    await state.clear()
    await state.set_state(States.sub_type)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [btn("🚘 عکس ماشین / موتور", callback_data="subtype:car", style="primary")],
            [btn("🕵️ لوکیشن مخفی / ایستر اگ", callback_data="subtype:secret", style="success")],
            [btn("❌ لغو", callback_data="cancel_op", style="danger")],
        ]
    )
    text = f"{pe('camera', '📸')} <b>ارسال پست به کانال</b>\n\nموضوع عکس شما چیست؟"
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text, reply_markup=kb)
        await event.answer()
    else:
        await event.answer(text, reply_markup=kb)


@dp.callback_query(States.sub_type, F.data.startswith("subtype:"))
async def select_sub_type(callback: types.CallbackQuery, state: FSMContext):
    stype = callback.data.split(":", 1)[1]
    await state.update_data(stype=stype)
    await state.set_state(States.sub_photo)
    await callback.message.edit_text(
        "📸 <b>مرحله ۱ از ۳:</b> لطفاً عکس را ارسال کنید:", reply_markup=cancel_kb()
    )
    await callback.answer()


@dp.message(States.sub_photo, F.photo)
async def receive_sub_photo(message: types.Message, state: FSMContext):
    await state.update_data(photo_id=message.photo[-1].file_id)
    await state.set_state(States.sub_title)
    await message.answer(
        "✍️ <b>مرحله ۲ از ۳:</b> نام ماشین یا عنوان لوکیشن مخفی را بنویسید:",
        reply_markup=cancel_kb(),
    )


@dp.message(States.sub_title, F.text)
async def receive_sub_title(message: types.Message, state: FSMContext):
    await state.update_data(title=message.text.strip()[:80])
    await state.set_state(States.sub_caption)
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [btn("⏭️ بدون کپشن", callback_data="sub_skip_cap", style="primary")],
            [btn("❌ لغو", callback_data="cancel_op", style="danger")],
        ]
    )
    await message.answer(
        "📝 <b>مرحله ۳ از ۳:</b> توضیحات یا آدرس محل عکس را بنویسید:", reply_markup=kb
    )


@dp.callback_query(States.sub_caption, F.data == "sub_skip_cap")
async def skip_sub_cap(callback: types.CallbackQuery, state: FSMContext):
    await state.update_data(caption="")
    await preview_submission(callback.message, callback.from_user, state)
    await callback.answer()


@dp.message(States.sub_caption, F.text)
async def receive_sub_cap(message: types.Message, state: FSMContext):
    await state.update_data(caption=message.text.strip()[:600])
    await preview_submission(message, message.from_user, state)


async def preview_submission(message: types.Message, sender: types.User, state: FSMContext):
    data = await state.get_data()
    tag = "🚘 خودرو / موتور" if data.get("stype") == "car" else "🕵️ لوکیشن مخفی / ایستر اگ"
    sender_name = f"@{sender.username}" if sender.username else html.escape(sender.full_name)
    target_ch = DB["settings"].get("target_channel", "@emiroxg")

    final_cap = f"{pe('car', '🔥')} <b>{html.escape(data['title'])}</b> ({tag})\n"
    if data.get("caption"):
        final_cap += f"\n📝 {html.escape(data['caption'])}\n"
    final_cap += f"\n👤 ارسالی از: {sender_name}\n🎮 {html.escape(target_ch)}"

    await state.update_data(final_cap=final_cap)
    await state.set_state(States.sub_confirm)

    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [btn("✅ تایید و انتشار در چنل", callback_data="sub_publish", style="success")],
            [btn("❌ لغو", callback_data="cancel_op", style="danger")],
        ]
    )
    await message.answer_photo(
        photo=data["photo_id"],
        caption=f"👀 <b>پیش‌نمایش پست شما:</b>\n━━━━━━━━━━━━━━\n{final_cap}",
        reply_markup=kb,
    )


def vote_channel_kb(vote_key: str, count: int = 0) -> InlineKeyboardMarkup:
    webapp = DB["settings"].get("webapp_url", WEBAPP_URL)
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                btn(text=f"🔥 پسندیدم ({count})", callback_data=f"vote:{vote_key}"),
                btn(text="🗺️ نقشه GTA VI", url=webapp),
            ]
        ]
    )


@dp.callback_query(States.sub_confirm, F.data == "sub_publish")
async def publish_submission(callback: types.CallbackQuery, state: FSMContext):
    data = await state.get_data()
    target_ch = DB["settings"].get("target_channel", "@emiroxg")
    vote_key = f"{callback.from_user.id}_{int(datetime.now().timestamp())}"
    DB["votes"][vote_key] = {"count": 0, "voters": []}

    if DB["settings"].get("require_approval", False):
        adm_kb = InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    btn("✅ انتشار در چنل", callback_data=f"adm_pub:{vote_key}", style="success"),
                    btn("🗑 رد کردن", callback_data="adm_rej", style="danger"),
                ]
            ]
        )
        await bot.send_photo(
            chat_id=ADMIN_CHAT_ID,
            photo=data["photo_id"],
            caption=data["final_cap"],
            reply_markup=adm_kb,
        )
        await callback.message.edit_caption(caption="⏳ پست شما برای تایید مدیریت ارسال شد.")
    else:
        try:
            sent = await bot.send_photo(
                chat_id=target_ch,
                photo=data["photo_id"],
                caption=data["final_cap"],
                reply_markup=vote_channel_kb(vote_key, 0),
            )
            save_db()
            ch_clean = target_ch.lstrip("@")
            kb = InlineKeyboardMarkup(
                inline_keyboard=[
                    [btn("👀 مشاهده در چنل", url=f"https://t.me/{ch_clean}/{sent.message_id}")]
                ]
            )
            await callback.message.edit_caption(
                caption="🎉 <b>پست شما با موفقیت در کانال منتشر شد!</b>", reply_markup=kb
            )
        except Exception as e:
            await callback.message.edit_caption(
                caption="❌ خطا در ارسال به چنل! مطمئن شوید ربات در چنل مقصد ادمین است."
            )
            print(f"Publish error: {e}")

    await state.clear()
    await callback.answer()


@dp.callback_query(F.data.startswith("vote:"))
async def channel_vote_cb(callback: types.CallbackQuery):
    vote_key = callback.data.split(":", 1)[1]
    vdata = DB["votes"].setdefault(vote_key, {"count": 0, "voters": []})
    uid = callback.from_user.id
    if uid in vdata["voters"]:
        vdata["voters"].remove(uid)
        vdata["count"] = max(0, vdata["count"] - 1)
        ans = "رأی شما پس گرفته شد."
    else:
        vdata["voters"].append(uid)
        vdata["count"] += 1
        ans = "🔥 رأی شما ثبت شد!"
    save_db(sync_cloud=False)
    try:
        await callback.message.edit_reply_markup(
            reply_markup=vote_channel_kb(vote_key, vdata["count"])
        )
    except Exception:
        pass
    await callback.answer(ans)


@dp.callback_query(F.data.startswith("adm_pub:"))
async def admin_approve_sub(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    vote_key = callback.data.split(":", 1)[1]
    target_ch = DB["settings"].get("target_channel", "@emiroxg")
    cap = callback.message.html_text or callback.message.caption or ""
    await bot.send_photo(
        chat_id=target_ch,
        photo=callback.message.photo[-1].file_id,
        caption=cap,
        reply_markup=vote_channel_kb(vote_key, 0),
    )
    save_db()
    await callback.message.edit_caption(caption=f"{cap}\n\n✅ <b>منتشر شد.</b>")
    await callback.answer("منتشر شد!")


@dp.callback_query(F.data == "adm_rej")
async def admin_reject_sub(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    await callback.message.delete()
    await callback.answer("حذف شد.")


# ================= اخبار، وضعیت آنلاین و دعوت دوستان =================
@dp.callback_query(F.data == "menu_news")
@dp.message(F.text == "📰 اخبار و آنلاین")
async def show_news_and_online(event: types.Message | types.CallbackQuery):
    cd_text = DB["settings"].get("online_countdown_text", "")
    news_ch = DB["settings"].get("news_channel", "@emiroxg")
    text = (
        f"{pe('news', '📰')} <b>وضعیت بخش آنلاین و اخبار GTA VI</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"{html.escape(cd_text)}\n\n"
        f"📡 جدیدترین اخبار فارسی روزانه در کانال {html.escape(news_ch)} منتشر می‌شود."
    )
    if isinstance(event, types.CallbackQuery):
        await event.message.answer(text)
        await event.answer()
    else:
        await event.answer(text)


@dp.message(F.text == "🎁 دعوت دوستان")
async def referral_menu(message: types.Message):
    me = await bot.get_me()
    uid = str(message.from_user.id)
    refs = DB["users"].get(uid, {}).get("refs", 0)
    ref_link = f"https://t.me/{me.username}?start={uid}"
    await message.answer(
        f"🎁 <b>سیستم دعوت دوستان EmiX.VI</b>\n\n"
        f"👥 تعداد دعوت‌های موفق شما: <b>{refs} نفر</b>\n\n"
        f"🔗 لینک اختصاصی شما برای دعوت دوستان:\n<code>{ref_link}</code>"
    )


# ================= پشتیبانی و پاسخ مستقیم ادمین =================
@dp.message(F.text == "💬 پشتیبانی")
async def start_support(message: types.Message, state: FSMContext):
    await state.set_state(States.waiting_support)
    await message.answer(
        "✍️ پیام خود را بنویسید تا مستقیم برای مدیریت ارسال شود:", reply_markup=cancel_kb()
    )


@dp.message(States.waiting_support)
async def send_support_msg(message: types.Message, state: FSMContext):
    u = message.from_user
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [btn("✍️ پاسخ به این کاربر", callback_data=f"adm_reply:{u.id}", style="primary")]
        ]
    )
    if not ADMIN_CHAT_ID:
        await message.answer("⚠️ مدیریت هنوز وارد ربات نشده است. لطفاً بعداً دوباره تلاش کنید.")
        await state.clear()
        return
    await bot.send_message(
        ADMIN_CHAT_ID,
        f"📩 <b>پیام پشتیبانی جدید:</b>\n"
        f"👤 نام: {html.escape(u.full_name)} (<code>{u.id}</code>)\n"
        f"🆔 @{u.username if u.username else 'ندارد'}\n\n"
        f"💬 پیام:\n{html.escape(message.text or '[فایل/رسانه]')}",
        reply_markup=kb,
    )
    await message.answer("✅ پیام شما برای مدیریت ارسال شد.")
    await state.clear()


# ================= گردآورنده اخبار GTA VI و ترجمه فارسی =================
ROCKSTAR_NEWS_QUERY = """
query NewswireList($locale: String!, $page: Int!, $limit: Int) {
    posts(page: $page, locale: $locale, limit: $limit) {
        results {
            id: id_hash
            url
            title
            created
            primary_tags { name }
            secondary_tags { name }
        }
    }
}
"""
ROCKSTAR_POST_QUERY = """
query NewswirePost($id_hash: String!, $locale: String!) {
    post(id_hash: $id_hash, locale: $locale) { subtitle }
}
"""

# فیدهای RSS رسانه‌ها و وب‌سایت‌های رسمی پلتفرم‌ها.
# خبرها فقط وقتی منتشر می‌شوند که عنوان یا توضیحشان به GTA VI اشاره کند.
NEWS_RSS_SOURCES = [
    {"id": "ign", "name": "IGN", "url": "https://www.ign.com/rss/v2/articles/feed", "official": False},
    {"id": "gamespot", "name": "GameSpot", "url": "https://www.gamespot.com/feeds/news/", "official": False},
    {"id": "gamesradar", "name": "GamesRadar+", "url": "https://www.gamesradar.com/feeds.xml", "official": False},
    {"id": "eurogamer", "name": "Eurogamer", "url": "https://www.eurogamer.net/feed", "official": False},
    {"id": "pcgamer", "name": "PC Gamer", "url": "https://www.pcgamer.com/feeds.xml", "official": False},
    {"id": "vgc", "name": "VGC", "url": "https://www.videogameschronicle.com/feed/", "official": False},
    {"id": "rockstarintel", "name": "RockstarINTEL", "url": "https://rockstarintel.com/feed/", "official": False},
    {"id": "gtaboom", "name": "GTA BOOM", "url": "https://www.gtaboom.com/feed/", "official": False},
    {"id": "playstation", "name": "PlayStation Blog", "url": "https://blog.playstation.com/feed/", "official": True},
    {"id": "xbox", "name": "Xbox Wire", "url": "https://news.xbox.com/en-us/feed/", "official": True},
    {"id": "taketwo", "name": "Take-Two Interactive", "url": "https://ir.take2games.com/rss/news-releases.xml?items=15", "official": True},
]

GTA_VI_PATTERN = __import__("re").compile(
    r"\b(?:gta\s*vi|gta\s*6|grand theft auto\s*(?:vi|6))\b", __import__("re").IGNORECASE
)


async def rockstar_graphql(query: str, variables: Dict[str, Any]) -> Dict[str, Any]:
    async with aiohttp.ClientSession() as session:
        async with session.post(
            "https://graph.rockstargames.com/",
            json={"query": query, "variables": variables},
            headers={"User-Agent": "Mozilla/5.0 EmiXVI-NewsBot/1.0"},
            timeout=aiohttp.ClientTimeout(total=25),
        ) as resp:
            if resp.status != 200:
                raise RuntimeError(f"Rockstar Newswire HTTP {resp.status}")
            payload = await resp.json(content_type=None)
    if not payload.get("data"):
        errors = payload.get("errors") or []
        raise RuntimeError("; ".join(str(x.get("message", x)) for x in errors) or "پاسخ خالی از Rockstar")
    return payload["data"]


def rss_child_text(element: ET.Element, *names: str) -> str:
    wanted = {name.casefold() for name in names}
    for child in list(element):
        local = child.tag.rsplit("}", 1)[-1].split(":")[-1].casefold()
        if local in wanted:
            if local == "link" and child.attrib.get("href"):
                return str(child.attrib["href"]).strip()
            return "".join(child.itertext()).strip()
    return ""


def clean_rss_text(value: str) -> str:
    value = __import__("re").sub(r"<[^>]+>", " ", value or "")
    value = html.unescape(value)
    return " ".join(value.split())


def is_gta_vi_text(*values: str) -> bool:
    return bool(GTA_VI_PATTERN.search(" ".join(values or ())))


async def fetch_rss_source(session: aiohttp.ClientSession, source: Dict[str, Any]) -> list[Dict[str, Any]]:
    try:
        async with session.get(
            source["url"],
            headers={"User-Agent": "Mozilla/5.0 EmiXVI-NewsBot/1.0 (+RSS reader)"},
            timeout=aiohttp.ClientTimeout(total=18),
        ) as response:
            response.raise_for_status()
            raw = await response.read()
        root = ET.fromstring(raw)
        entries = [node for node in root.iter() if node.tag.rsplit("}", 1)[-1].casefold() in {"item", "entry"}]
        results = []
        for entry in entries:
            title = clean_rss_text(rss_child_text(entry, "title"))
            link = rss_child_text(entry, "link")
            summary = clean_rss_text(rss_child_text(entry, "description", "summary", "encoded", "content"))
            if not title or not link or not is_gta_vi_text(title, summary):
                continue
            if link.startswith("/"):
                from urllib.parse import urljoin
                link = urljoin(source["url"], link)
            results.append({
                "source_id": source["id"],
                "source_name": source["name"],
                "official": bool(source.get("official")),
                "title": title,
                "summary": summary[:3500],
                "url": link,
            })
        return results
    except Exception as e:
        print(f"RSS source {source['name']} warning: {e}")
        return []


async def translate_news_to_persian(
    title: str, summary: str, source_name: str, official: bool
) -> str:
    if not GEMINI_API_KEY:
        raise RuntimeError("کلید GEMINI_API_KEY در Environment رندر تنظیم نشده است.")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent?key={GEMINI_API_KEY}"
    source_type = "منبع رسمی" if official else "گزارش رسانه خبری"
    prompt = (
        "متن زیر درباره GTA VI است. آن را به فارسی روان و دقیق ترجمه و خلاصه کن. "
        "یک تیتر فارسی و ۲ تا ۳ خط توضیح بنویس. هیچ اطلاعاتی اضافه یا حدس نزن. "
        "اگر متن توضیح خالی بود، فقط تیتر را طبیعی ترجمه کن. "
        "شایعه یا ادعای تأییدنشده را قطعی جلوه نده و لحن متن اصلی را حفظ کن. "
        "خروجی فقط فارسی باشد.\n\n"
        f"نوع منبع: {source_type}\nنام منبع: {source_name}\n"
        f"عنوان اصلی: {title}\nتوضیح: {summary}"
    )
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload, timeout=aiohttp.ClientTimeout(total=35)) as resp:
            result = await resp.json(content_type=None)
            if resp.status != 200:
                message = result.get("error", {}).get("message", f"HTTP {resp.status}")
                raise RuntimeError(f"خطای ترجمه Gemini: {message}")
    try:
        return result["candidates"][0]["content"]["parts"][0]["text"].strip()
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("Gemini متن ترجمه‌شده‌ای برنگرداند.")


def is_official_gta_vi_post(post: Dict[str, Any]) -> bool:
    tags = (post.get("primary_tags") or []) + (post.get("secondary_tags") or [])
    tag_names = " ".join(str(tag.get("name", "")) for tag in tags)
    title = str(post.get("title", ""))
    return is_gta_vi_text(tag_names, title)


async def collect_rockstar_news() -> list[Dict[str, Any]]:
    data = await rockstar_graphql(
        ROCKSTAR_NEWS_QUERY, {"locale": "en_us", "page": 1, "limit": 50}
    )
    posts = data.get("posts", {}).get("results") or []
    results = []
    for post in posts:
        if not is_official_gta_vi_post(post) or not post.get("url") or not post.get("id"):
            continue
        link = str(post["url"])
        if link.startswith("/"):
            link = "https://www.rockstargames.com" + link
        results.append({
            "source_id": "rockstar",
            "source_name": "Rockstar Newswire",
            "official": True,
            "title": str(post.get("title", "")),
            "summary": "",
            "url": link,
            "rockstar_id": str(post["id"]),
        })
    return results


async def fetch_and_post_persian_news(force: bool = False) -> str:
    news_ch = DB["settings"].get("news_channel", "@emiroxg").strip()
    if not news_ch:
        return "❌ کانال اخبار تنظیم نشده است."

    collected: list[Dict[str, Any]] = []
    source_errors = 0
    try:
        try:
            collected.extend(await collect_rockstar_news())
        except Exception as e:
            source_errors += 1
            print(f"Rockstar Newswire warning: {e}")

        async with aiohttp.ClientSession() as session:
            results = await asyncio.gather(
                *(fetch_rss_source(session, source) for source in NEWS_RSS_SOURCES),
                return_exceptions=True,
            )
        for result in results:
            if isinstance(result, Exception):
                source_errors += 1
                print(f"RSS collection warning: {result}")
            else:
                collected.extend(result)

        posted = DB.setdefault("posted_news_links", [])
        seen = set(posted)
        initialized = DB.setdefault("news_initialized_sources", [])
        first_time_sources = set()
        candidates = []
        all_source_ids = ["rockstar"] + [source["id"] for source in NEWS_RSS_SOURCES]

        if not collected:
            if not force:
                newly_initialized = [x for x in all_source_ids if x not in initialized]
                if newly_initialized:
                    initialized.extend(newly_initialized)
                    save_db()
            return "ℹ️ فعلاً خبر تازه‌ای درباره GTA VI در منابع بررسی‌شده پیدا نشد."

        # هر منبع در اولین بررسی فقط ثبت می‌شود تا خبرهای قدیمی یک‌جا منتشر نشوند.
        by_source: Dict[str, list[Dict[str, Any]]] = {}
        for item in collected:
            by_source.setdefault(item["source_id"], []).append(item)

        for source_id, items in by_source.items():
            if source_id not in initialized and not force:
                for item in items:
                    if item["url"] not in seen:
                        posted.append(item["url"])
                        seen.add(item["url"])
                first_time_sources.add(source_id)
                continue
            for item in items:
                if item["url"] not in seen:
                    candidates.append(item)

        newly_initialized = []
        if not force:
            # تمام منابع در اولین اجرای موفق ثبت شوند؛ حتی اگر فعلاً خبر GTA VI نداشته باشند.
            newly_initialized = [x for x in all_source_ids if x not in initialized]
            initialized.extend(newly_initialized)
        if first_time_sources or newly_initialized:
            save_db()

        if not candidates:
            if source_errors:
                return f"⚠️ منبع‌ها بررسی شدند، اما {source_errors} منبع پاسخ نداد. منابع فعال ثبت شدند و خبر قدیمی ارسال نشد."
            return "✅ منابع خبری بررسی شدند؛ خبر جدیدی برای انتشار وجود ندارد."

        # حداکثر ۱۲ خبر در هر نوبت؛ فیدها معمولاً جدیدترین موارد را اول برمی‌گردانند.
        sent = 0
        for item in candidates[:12]:
            summary = item.get("summary", "")
            if item.get("source_id") == "rockstar" and item.get("rockstar_id"):
                try:
                    detail = await rockstar_graphql(
                        ROCKSTAR_POST_QUERY,
                        {"id_hash": item["rockstar_id"], "locale": "en_us"},
                    )
                    summary = str((detail.get("post") or {}).get("subtitle", ""))
                except Exception as e:
                    print(f"Rockstar article detail warning: {e}")

            translated = await translate_news_to_persian(
                item["title"], summary, item["source_name"], bool(item.get("official"))
            )
            label = "خبر رسمی" if item.get("official") else "گزارش رسانه"
            post_text = (
                f"{pe('news', '📰')} <b>{label} GTA VI</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"{html.escape(translated)}\n\n"
                f"🗞 منبع: <b>{html.escape(item['source_name'])}</b>\n"
                f"🔗 <a href=\"{html.escape(item['url'], quote=True)}\">مشاهده خبر اصلی</a>\n"
                f"📢 {html.escape(news_ch)}"
            )
            await bot.send_message(
                chat_id=news_ch, text=post_text, disable_web_page_preview=False
            )
            posted.append(item["url"])
            seen.add(item["url"])
            sent += 1
            save_db()
            await asyncio.sleep(1.2)

        if len(posted) > 1000:
            DB["posted_news_links"] = posted[-1000:]
            save_db()
        if source_errors:
            return f"✅ {sent} خبر فارسی منتشر شد؛ {source_errors} منبع در این نوبت پاسخ نداد."
        return f"✅ {sent} خبر فارسی GTA VI منتشر شد."
    except Exception as e:
        print(f"GTA VI multi-source news error: {e}")
        return f"❌ دریافت/ترجمه خبر ناموفق بود: {html.escape(str(e))}"


async def daily_news_scheduler():
    # هر ۱۵ دقیقه Rockstar و فیدهای خبری بررسی می‌شوند.
    while True:
        await asyncio.sleep(900)
        if not DB["settings"].get("auto_news", True):
            continue
        try:
            result = await fetch_and_post_persian_news(force=False)
            print(f"News scheduler: {result}")
        except Exception as e:
            print(f"News scheduler warning: {e}")


# ================= استخراج آیدی ایموجی پرمیوم برای ادمین =================
@dp.message(F.entities, ~F.text.startswith("/"))
async def inspect_premium_emoji(message: types.Message, state: FSMContext):
    if await state.get_state() is not None:
        return
    ids = [
        f"<code>{e.custom_emoji_id}</code>"
        for e in message.entities
        if e.type == "custom_emoji" and e.custom_emoji_id
    ]
    if ids:
        await message.reply("✨ <b>آیدی ایموجی پرمیوم:</b>\n" + "\n".join(ids))


# ================= پنل مدیریت اختصاصی /panel =================
def admin_dashboard_text() -> str:
    s = DB["settings"]
    return (
        f"🔐 <b>پنل مدیریت کل EmiX.VI</b>\n"
        f"━━━━━━━━━━━━━━━━━━\n"
        f"👥 کاربران: <b>{len(DB['users'])}</b> | 🚘 خودروها: <b>{len(DB['vehicles'])}</b>\n"
        f"🎮 چیت‌ها: <b>{len(DB['cheats'])}</b> | 🎓 آموزش‌ها: <b>{len(DB['tutorials'])}</b>\n\n"
        f"📢 جوین اجباری: <b>{'روشن ✅' if s['force_sub'] else 'خاموش ❌'}</b> ({html.escape(s['sub_channel'])})\n"
        f"📱 قفل شماره تماس: <b>{'روشن ✅' if s['force_phone'] else 'خاموش ❌'}</b>\n"
        f"📤 چنل مقصد عکس‌ها: <b>{html.escape(s['target_channel'])}</b>\n"
        f"🛡 تایید ادمین قبل پست: <b>{'روشن ✅' if s['require_approval'] else 'خاموش ❌'}</b>\n"
        f"📰 خبرنگار خودکار فارسی: <b>{'روشن ✅' if s['auto_news'] else 'خاموش ❌'}</b> ({html.escape(s['news_channel'])})\n"
        f"🛠 حالت تعمیرات: <b>{'فعال 🟠' if s['maintenance'] else 'غیرفعال 🟢'}</b>"
    )


def admin_dashboard_kb() -> InlineKeyboardMarkup:
    s = DB["settings"]
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                btn(
                    f"📢 جوین اجباری: {'روشن' if s['force_sub'] else 'خاموش'}",
                    callback_data="adm_tog:force_sub",
                    style="primary",
                ),
                btn("✏️ تغییر چنل جوین", callback_data="adm_ask:sub_ch"),
            ],
            [
                btn(
                    f"📱 قفل شماره: {'روشن' if s['force_phone'] else 'خاموش'}",
                    callback_data="adm_tog:force_phone",
                    style="primary",
                ),
                btn(
                    f"🛡 تایید پست: {'روشن' if s['require_approval'] else 'خاموش'}",
                    callback_data="adm_tog:require_approval",
                ),
            ],
            [
                btn("📤 تغییر چنل مقصد عکس‌ها", callback_data="adm_ask:target_ch", style="success"),
                btn("🌐 تغییر لینک مینی‌اپ", callback_data="adm_ask:webapp"),
            ],
            [
                btn("🚘 مدیریت خودروها و مکان‌ها", callback_data="adm_veh_menu", style="primary"),
            ],
            [
                btn("🎮 مدیریت چیت‌ها", callback_data="adm_cheat_menu"),
                btn("🎓 مدیریت آموزش‌ها", callback_data="adm_tut_menu"),
            ],
            [
                btn(
                    f"📰 خبر خودکار: {'روشن' if s['auto_news'] else 'خاموش'}",
                    callback_data="adm_tog:auto_news",
                ),
                btn("⚡ ارسال فوری خبر فارسی", callback_data="adm_news_now", style="success"),
            ],
            [
                btn("✏️ تغییر چنل اخبار", callback_data="adm_ask:news_ch"),
                btn("⏳ متن بخش آنلاین", callback_data="adm_ask:countdown"),
            ],
            [
                btn("📣 پیام همگانی", callback_data="adm_ask:broadcast"),
                btn("🚫 مسدود/آزاد کردن کاربر", callback_data="adm_ask:ban"),
            ],
            [
                btn(
                    f"🛠 تعمیرات: {'فعال' if s['maintenance'] else 'غیرفعال'}",
                    callback_data="adm_tog:maintenance",
                    style="danger",
                ),
                btn("🔒 قفل کردن پنل", callback_data="adm_lock", style="danger"),
            ],
        ]
    )


@dp.message(F.text.in_({"پنل", "پنل مدیریت"}))
@dp.message(Command(ADMIN_PANEL_CMD))
async def cmd_admin_entry(message: types.Message, state: FSMContext):
    await state.clear()
    if ADMIN_AUTHENTICATED and ADMIN_AUTH_USER_ID == message.from_user.id:
        await message.answer(admin_dashboard_text(), reply_markup=admin_dashboard_kb())
        return
    if not ADMIN_PASSWORD:
        await message.answer("⚠️ رمز مدیریت در تنظیمات Render ثبت نشده است. ابتدا متغیر ADMIN_PASSWORD را تنظیم کنید.")
        return
    ADMIN_LOGIN_PENDING.add(message.from_user.id)
    await state.set_state(States.admin_username)
    await message.answer("🔐 <b>ورود به پنل مدیریت</b>\n\nلطفاً نام کاربری مدیریت را وارد کنید:")

@dp.message(States.admin_username, F.text)
async def verify_admin_username(message: types.Message, state: FSMContext):
    try:
        await message.delete()
    except Exception:
        pass
    if message.text.strip().lstrip("@").lower() == ADMIN_USERNAME:
        await state.set_state(States.admin_password)
        await message.answer("✅ نام کاربری تأیید شد. حالا رمز عبور را وارد کنید:")
    else:
        ADMIN_LOGIN_PENDING.discard(message.from_user.id)
        await state.clear()
        await message.answer("❌ نام کاربری اشتباه است. دوباره /panel را بزنید.")

@dp.message(States.admin_password, F.text)
async def verify_admin_password(message: types.Message, state: FSMContext):
    global ADMIN_AUTHENTICATED, ADMIN_AUTH_USER_ID, ADMIN_CHAT_ID
    try:
        await message.delete()
    except Exception:
        pass
    uid = message.from_user.id
    attempt_data = ADMIN_LOGIN_ATTEMPTS.get(uid, {"count": 0, "locked_until": 0})
    locked_until = float(attempt_data.get("locked_until", 0))
    if locked_until > time.time():
        remaining = max(1, int((locked_until - time.time()) / 60) + 1)
        ADMIN_LOGIN_PENDING.discard(uid)
        await state.clear()
        await message.answer(f"⛔ ورود موقتاً قفل شده است. {remaining} دقیقه دیگر دوباره تلاش کنید.")
        return

    password_ok = bool(ADMIN_PASSWORD) and secrets.compare_digest(
        message.text.strip(), ADMIN_PASSWORD
    )
    if password_ok:
        ADMIN_LOGIN_ATTEMPTS.pop(uid, None)
        ADMIN_LOGIN_PENDING.discard(uid)
        ADMIN_AUTHENTICATED = True
        ADMIN_AUTH_USER_ID = uid
        ADMIN_CHAT_ID = message.chat.id
        await state.clear()
        await message.answer(admin_dashboard_text(), reply_markup=admin_dashboard_kb())
    else:
        count = int(attempt_data.get("count", 0)) + 1
        if count >= 5:
            ADMIN_LOGIN_ATTEMPTS[uid] = {"count": 0, "locked_until": time.time() + 900}
            ADMIN_LOGIN_PENDING.discard(uid)
            await state.clear()
            await message.answer("⛔ پنج تلاش ناموفق ثبت شد. ورود برای ۱۵ دقیقه قفل شد.")
        else:
            ADMIN_LOGIN_ATTEMPTS[uid] = {"count": count, "locked_until": 0}
            await message.answer(f"❌ رمز اشتباه است. {5 - count} تلاش باقی مانده:")

def is_admin_ready(user_id: int) -> bool:
    return ADMIN_AUTHENTICATED and user_id == ADMIN_AUTH_USER_ID

@dp.callback_query(F.data == "adm_home")
async def adm_home_cb(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        await callback.answer("ابتدا با /panel وارد شوید.", show_alert=True)
        return
    await state.clear()
    await callback.message.edit_text(admin_dashboard_text(), reply_markup=admin_dashboard_kb())
    await callback.answer()


@dp.callback_query(F.data == "adm_lock")
async def adm_lock_cb(callback: types.CallbackQuery, state: FSMContext):
    global ADMIN_AUTHENTICATED, ADMIN_AUTH_USER_ID
    if not is_admin_ready(callback.from_user.id):
        return
    ADMIN_AUTHENTICATED = False
    ADMIN_AUTH_USER_ID = None
    await state.clear()
    await callback.message.edit_text("🔒 پنل مدیریت قفل شد. برای ورود مجدد /panel را بزنید.")
    await callback.answer()


@dp.callback_query(F.data.startswith("adm_tog:"))
async def adm_toggle_setting(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    key = callback.data.split(":", 1)[1]
    DB["settings"][key] = not DB["settings"].get(key, False)
    save_db()
    await callback.message.edit_text(admin_dashboard_text(), reply_markup=admin_dashboard_kb())
    await callback.answer("✅ تغییر ذخیره شد.")


@dp.callback_query(F.data == "adm_news_now")
async def adm_trigger_news_now(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    await callback.answer("⏳ در حال دریافت و ترجمه خبر...", show_alert=False)
    res = await fetch_and_post_persian_news(force=True)
    await callback.message.answer(res)


@dp.callback_query(F.data.startswith("adm_ask:"))
async def adm_ask_input(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        return
    action = callback.data.split(":", 1)[1]
    mapping = {
        "sub_ch": (States.admin_set_sub_channel, "📢 یوزرنیم جدید کانال جوین اجباری را بفرستید (مثلاً <code>@emiroxg</code>):"),
        "target_ch": (States.admin_set_target_channel, "📤 یوزرنیم یا آیدی عددی چنل مقصد عکس‌ها را بفرستید (مثلاً <code>@emiroxg</code>):"),
        "news_ch": (States.admin_set_news_channel, "📰 یوزرنیم چنل انتشار اخبار فارسی را بفرستید:"),
        "webapp": (States.admin_set_webapp, "🌐 لینک جدید مینی‌اپ (HTTPS) را بفرستید:"),
        "countdown": (States.admin_set_countdown, "⏳ متن جدید بخش وضعیت آنلاین / نسخه PC را بفرستید:"),
        "broadcast": (States.admin_broadcast, "📣 متن پیام همگانی برای همه کاربران را بفرستید:"),
        "ban": (States.admin_ban_user, "🚫 آیدی عددی کاربر را بفرستید تا وضعیت مسدودیتش تغییر کند:"),
    }
    st, prompt = mapping[action]
    await state.set_state(st)
    await callback.message.answer(prompt, reply_markup=cancel_kb())
    await callback.answer()


@dp.message(States.admin_set_sub_channel, F.text)
async def save_sub_ch(message: types.Message, state: FSMContext):
    DB["settings"]["sub_channel"] = message.text.strip()
    save_db()
    await state.clear()
    await message.answer("✅ کانال جوین اجباری تغییر کرد.", reply_markup=admin_dashboard_kb())


@dp.message(States.admin_set_target_channel, F.text)
async def save_target_ch(message: types.Message, state: FSMContext):
    DB["settings"]["target_channel"] = message.text.strip()
    save_db()
    await state.clear()
    await message.answer("✅ چنل مقصد پست‌ها تغییر کرد.", reply_markup=admin_dashboard_kb())


@dp.message(States.admin_set_news_channel, F.text)
async def save_news_ch(message: types.Message, state: FSMContext):
    DB["settings"]["news_channel"] = message.text.strip()
    save_db()
    await state.clear()
    await message.answer("✅ چنل اخبار تغییر کرد.", reply_markup=admin_dashboard_kb())


@dp.message(States.admin_set_webapp, F.text)
async def save_webapp(message: types.Message, state: FSMContext):
    DB["settings"]["webapp_url"] = message.text.strip()
    save_db()
    await state.clear()
    await message.answer("✅ لینک مینی‌اپ به‌روزرسانی شد.", reply_markup=admin_dashboard_kb())


@dp.message(States.admin_set_countdown, F.text)
async def save_countdown(message: types.Message, state: FSMContext):
    DB["settings"]["online_countdown_text"] = message.text.strip()
    save_db()
    await state.clear()
    await message.answer("✅ متن وضعیت آنلاین تغییر کرد.", reply_markup=admin_dashboard_kb())


@dp.message(States.admin_ban_user, F.text)
async def toggle_ban_user(message: types.Message, state: FSMContext):
    uid = message.text.strip()
    if uid not in DB["users"]:
        DB["users"][uid] = {"name": "کاربر", "banned": True}
    else:
        DB["users"][uid]["banned"] = not DB["users"][uid].get("banned", False)
    status = "مسدود 🚫" if DB["users"][uid]["banned"] else "آزاد ✅"
    save_db()
    await state.clear()
    await message.answer(f"وضعیت کاربر <code>{uid}</code> تغییر کرد به: <b>{status}</b>")


@dp.message(States.admin_broadcast)
async def run_broadcast(message: types.Message, state: FSMContext):
    sent = 0
    for uid in list(DB["users"].keys()):
        try:
            await message.copy_to(chat_id=int(uid))
            sent += 1
            await asyncio.sleep(0.05)
        except Exception:
            pass
    await state.clear()
    await message.answer(f"✅ پیام همگانی برای <b>{sent}</b> کاربر ارسال شد.")


@dp.callback_query(F.data.startswith("adm_reply:"))
async def start_reply_user(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        return
    target_uid = callback.data.split(":", 1)[1]
    await state.update_data(reply_uid=target_uid)
    await state.set_state(States.admin_reply_user)
    await callback.message.answer(f"✍️ پاسخ خود را برای کاربر <code>{target_uid}</code> بنویسید:")
    await callback.answer()


@dp.message(States.admin_reply_user)
async def send_reply_to_user(message: types.Message, state: FSMContext):
    if not is_admin_ready(message.from_user.id):
        await state.clear()
        return
    data = await state.get_data()
    try:
        await bot.send_message(
            int(data["reply_uid"]),
            f"📩 <b>پاسخ پشتیبانی EmiX.VI:</b>\n\n{html.escape(message.text or '')}",
        )
        await message.answer("✅ پاسخ برای کاربر ارسال شد.")
    except Exception:
        await message.answer("❌ ارسال پاسخ ناموفق بود (احتمالاً کاربر ربات را بلاک کرده است).")
    await state.clear()


# ================= مدیریت خودروها و عکس مکان اسپاون در پنل ادمین =================
@dp.callback_query(F.data == "adm_veh_menu")
async def adm_veh_menu(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    rows = [[btn("➕ افزودن ماشین / موتور جدید", callback_data="adm_v_add", style="success")]]
    for vid, v in DB["vehicles"].items():
        rows.append([btn(f"🗑 حذف {v['name']}", callback_data=f"adm_v_del:{vid}", style="danger")])
    rows.append([btn("🔙 بازگشت به پنل اصلی", callback_data="adm_home")])
    await callback.message.edit_text(
        "🚘 <b>مدیریت وسایل نقلیه و مکان اسپاون</b>\n\nمی‌توانید خودروی جدید با عکس ماشین و عکس مکان روی نقشه اضافه یا حذف کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("adm_v_del:"))
async def adm_v_delete(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    vid = callback.data.split(":", 1)[1]
    DB["vehicles"].pop(vid, None)
    save_db()
    await callback.answer("🗑 حذف شد.")
    await adm_veh_menu(callback)


@dp.callback_query(F.data == "adm_v_add")
async def adm_v_add_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        return
    await state.set_state(States.admin_v_name)
    await callback.message.answer("1️⃣ نام ماشین یا موتور را بنویسید (مثلاً <code>Grotti Cheetah</code>):", reply_markup=cancel_kb())
    await callback.answer()


@dp.message(States.admin_v_name, F.text)
async def adm_v_step_name(message: types.Message, state: FSMContext):
    await state.update_data(v_name=message.text.strip())
    await state.set_state(States.admin_v_cat)
    await message.answer("2️⃣ دسته‌بندی را بنویسید (مثلاً <code>سوپراسپرت</code>):")


@dp.message(States.admin_v_cat, F.text)
async def adm_v_step_cat(message: types.Message, state: FSMContext):
    await state.update_data(v_cat=message.text.strip())
    await state.set_state(States.admin_v_speed)
    await message.answer("3️⃣ حداکثر سرعت را بنویسید (مثلاً <code>340 km/h</code>):")


@dp.message(States.admin_v_speed, F.text)
async def adm_v_step_speed(message: types.Message, state: FSMContext):
    await state.update_data(v_speed=message.text.strip())
    await state.set_state(States.admin_v_loc_text)
    await message.answer("4️⃣ آدرس متنی محل اسپاون را بنویسید:")


@dp.message(States.admin_v_loc_text, F.text)
async def adm_v_step_loctext(message: types.Message, state: FSMContext):
    await state.update_data(v_loc_text=message.text.strip())
    await state.set_state(States.admin_v_car_photo)
    await message.answer("5️⃣ حالا <b>عکس خود ماشین</b> را بفرستید:")


@dp.message(States.admin_v_car_photo, F.photo)
async def adm_v_step_carphoto(message: types.Message, state: FSMContext):
    await state.update_data(v_car_photo=message.photo[-1].file_id)
    await state.set_state(States.admin_v_map_photo)
    await message.answer("6️⃣ حالا <b>عکس مکان اسپاون روی نقشه</b> را بفرستید:")


@dp.message(States.admin_v_map_photo, F.photo)
async def adm_v_step_mapphoto(message: types.Message, state: FSMContext):
    data = await state.get_data()
    vid = f"v_{int(datetime.now().timestamp())}"
    DB["vehicles"][vid] = {
        "name": data["v_name"],
        "category": data["v_cat"],
        "speed": data["v_speed"],
        "location_text": data["v_loc_text"],
        "car_photo": data["v_car_photo"],
        "map_photo": message.photo[-1].file_id,
        "query": "",
    }
    save_db()
    await state.clear()
    await message.answer(
        f"✅ خودروی <b>{html.escape(data['v_name'])}</b> به همراه عکس ماشین و عکس مکان اسپاون ذخیره شد!",
        reply_markup=admin_dashboard_kb(),
    )


# ================= مدیریت چیت‌ها در پنل ادمین =================
@dp.callback_query(F.data == "adm_cheat_menu")
async def adm_cheat_menu(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    rows = [[btn("➕ افزودن کد تقلب جدید", callback_data="adm_c_add", style="success")]]
    for c in DB["cheats"]:
        rows.append([btn(f"🗑 [{c['platform']}] {c['title']}", callback_data=f"adm_c_del:{c['id']}", style="danger")])
    rows.append([btn("🔙 بازگشت به پنل اصلی", callback_data="adm_home")])
    await callback.message.edit_text(
        "🎮 <b>مدیریت کد تقلب‌ها</b>", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("adm_c_del:"))
async def adm_c_delete(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    cid = callback.data.split(":", 1)[1]
    DB["cheats"] = [c for c in DB["cheats"] if c["id"] != cid]
    save_db()
    await callback.answer("🗑 حذف شد.")
    await adm_cheat_menu(callback)


@dp.callback_query(F.data == "adm_c_add")
async def adm_c_add_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        return
    await state.set_state(States.admin_c_platform)
    await callback.message.answer("پلتفرم را بنویسید (<code>PS5</code> یا <code>Xbox</code>):", reply_markup=cancel_kb())
    await callback.answer()


@dp.message(States.admin_c_platform, F.text)
async def adm_c_plat(message: types.Message, state: FSMContext):
    await state.update_data(c_plat=message.text.strip())
    await state.set_state(States.admin_c_title)
    await message.answer("عنوان کد تقلب را بنویسید (مثلاً <code>نامرئی شدن</code>):")


@dp.message(States.admin_c_title, F.text)
async def adm_c_title(message: types.Message, state: FSMContext):
    await state.update_data(c_title=message.text.strip())
    await state.set_state(States.admin_c_code)
    await message.answer("دکمه‌ها یا کد تقلب را بنویسید:")


@dp.message(States.admin_c_code, F.text)
async def adm_c_code(message: types.Message, state: FSMContext):
    data = await state.get_data()
    DB["cheats"].append(
        {
            "id": f"c_{int(datetime.now().timestamp())}",
            "platform": data["c_plat"],
            "title": data["c_title"],
            "code": message.text.strip(),
        }
    )
    save_db()
    await state.clear()
    await message.answer("✅ کد تقلب جدید اضافه شد!", reply_markup=admin_dashboard_kb())


# ================= مدیریت دکمه‌های آموزش در پنل ادمین =================
@dp.callback_query(F.data == "adm_tut_menu")
async def adm_tut_menu(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    rows = [[btn("➕ افزودن دکمه آموزش جدید", callback_data="adm_t_add", style="success")]]
    for t in DB["tutorials"]:
        rows.append([btn(f"🗑 {t['title']}", callback_data=f"adm_t_del:{t['id']}", style="danger")])
    rows.append([btn("🔙 بازگشت به پنل اصلی", callback_data="adm_home")])
    await callback.message.edit_text(
        "🎓 <b>مدیریت دکمه‌های آموزش بازی</b>\n\nمی‌توانید دکمه‌های جدید بسازید و به هر کدام ویدیو یا لینک وصل کنید:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("adm_t_del:"))
async def adm_t_delete(callback: types.CallbackQuery):
    if not is_admin_ready(callback.from_user.id):
        return
    tid = callback.data.split(":", 1)[1]
    DB["tutorials"] = [t for t in DB["tutorials"] if t["id"] != tid]
    save_db()
    await callback.answer("🗑 حذف شد.")
    await adm_tut_menu(callback)


@dp.callback_query(F.data == "adm_t_add")
async def adm_t_add_start(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin_ready(callback.from_user.id):
        return
    await state.set_state(States.admin_t_title)
    await callback.message.answer("1️⃣ متن دکمه آموزش را بنویسید (مثلاً <code>🎬 آموزش کامل گاراژها</code>):", reply_markup=cancel_kb())
    await callback.answer()


@dp.message(States.admin_t_title, F.text)
async def adm_t_step_title(message: types.Message, state: FSMContext):
    await state.update_data(t_title=message.text.strip())
    await state.set_state(States.admin_t_desc)
    await message.answer("2️⃣ توضیح کوتاه زیر ویدیو را بنویسید:")


@dp.message(States.admin_t_desc, F.text)
async def adm_t_step_desc(message: types.Message, state: FSMContext):
    await state.update_data(t_desc=message.text.strip())
    await state.set_state(States.admin_t_media)
    await message.answer("3️⃣ حالا <b>ویدیوی آموزشی</b> را آپلود کنید یا <b>لینک آموزش</b> (https://...) را بفرستید:")


@dp.message(States.admin_t_media)
async def adm_t_step_media(message: types.Message, state: FSMContext):
    data = await state.get_data()
    if message.video:
        m_type = "video"
        m_content = message.video.file_id
    elif message.text and message.text.strip().startswith("http"):
        m_type = "link"
        m_content = message.text.strip()
    else:
        await message.answer("⚠️ لطفاً یک فایل ویدیو ارسال کنید یا یک لینک معتبر با http/https بفرستید:")
        return

    DB["tutorials"].append(
        {
            "id": f"t_{int(datetime.now().timestamp())}",
            "title": data["t_title"],
            "desc": data["t_desc"],
            "type": m_type,
            "content": m_content,
        }
    )
    save_db()
    await state.clear()
    await message.answer("✅ دکمه آموزش جدید ساخته شد!", reply_markup=admin_dashboard_kb())


# ================= وب‌سرور زنده نگه داشتن ربات روی Render =================
async def health_check(request: web.Request) -> web.Response:
    return web.Response(text="EmiX.VI Bot is alive!")


async def start_web_server():
    app = web.Application()
    app.router.add_get("/", health_check)
    runner = web.AppRunner(app)
    await runner.setup()
    port = int(os.environ.get("PORT") or os.environ.get("SERVER_PORT") or 8080)
    site = web.TCPSite(runner, "0.0.0.0", port)
    await site.start()


def webhook_takeover_enabled() -> bool:
    """Take over Telegram polling only after an explicit opt-in."""
    setting = os.getenv("TAKEOVER_WEBHOOK", "false").strip().lower()
    return setting in {"1", "true", "yes", "on"} or os.getenv("ALLOW_WEBHOOK_TAKEOVER", "").strip() == "1"


async def main():
    global DB
    if not BOT_TOKEN:
        raise RuntimeError("Set BOT_TOKEN in the environment or in the .env file.")

    # Always expose the health endpoint. In standby mode this service must never
    # start polling or modify the Cloudflare Worker webhook.
    await start_web_server()
    if not webhook_takeover_enabled():
        print("EmiX.VI is in standby mode. Telegram webhook and polling were left untouched.")
        await asyncio.Event().wait()
        return

    if bool(SUPABASE_URL) != bool(SUPABASE_KEY):
        raise RuntimeError("Set both SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY, or neither.")
    if SUPABASE:
        DB = fill_defaults(await SUPABASE.load())
        print("Database loaded from Supabase.")
    else:
        await restore_db_from_telegram()

    info = await bot.get_webhook_info()
    if info.url:
        # Preserve queued updates when intentionally switching from webhook to polling.
        await bot.delete_webhook(drop_pending_updates=False)

    run_in_background(daily_news_scheduler())
    if SUPABASE:
        run_in_background(supabase_flush_loop())
    print("EmiX.VI Bot is running in polling mode...")
    try:
        await dp.start_polling(bot)
    finally:
        await sync_supabase()


if __name__ == "__main__":
    asyncio.run(main())
