import asyncio
import json
import os
import math
import random
import time
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any

from aiogram import Bot, Dispatcher, F, types
from aiogram.enums import ParseMode, ContentType
from aiogram.types import (
    Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton,
    ChatJoinRequest, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
)
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest
from aiogram.fsm.storage.memory import MemoryStorage

# Logging sozlamalari
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Konfiguratsiya
BOT_TOKEN = "8519080314:AAGimuMUchzZWac6R2mIvbK8u4kuP97RwpY"
ADMIN_ID = 8519862308
BOT_USERNAME = "@EchoKino_bot"

# Fayllar
DATA_FILE = "gates.json"
MOVIES_FILE = "movies.json"
USERS_FILE = "users.json"
BACKUP_DIR = "backups"

# Backup papkasini yaratish
os.makedirs(BACKUP_DIR, exist_ok=True)

# Bot va dispatcher
bot = Bot(
    token=BOT_TOKEN,
    parse_mode=ParseMode.HTML
)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# Admin state
admin_state: Dict[int, Dict] = {}

# ================== FSM STATES ==================
class UserState(StatesGroup):
    waiting_search = State()
    waiting_code = State()

class AdminState(StatesGroup):
    waiting_chat_id = State()
    waiting_link = State()
    waiting_video = State()
    waiting_name = State()
    waiting_lang = State()
    waiting_year = State()
    waiting_quality = State()
    waiting_director = State()
    waiting_actors = State()
    waiting_dubbing = State()
    waiting_keywords = State()
    waiting_custom_id = State()
    waiting_admin_search = State()
    waiting_broadcast = State()
    waiting_broadcast_confirm = State()

# ================== DATA MANAGEMENT ==================
def backup_data():
    """Ma'lumotlarni backup qilish"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    for file in [DATA_FILE, MOVIES_FILE, USERS_FILE]:
        if os.path.exists(file):
            backup_file = os.path.join(BACKUP_DIR, f"{os.path.basename(file)}.{timestamp}.bak")
            with open(file, 'r', encoding='utf-8') as src:
                with open(backup_file, 'w', encoding='utf-8') as dst:
                    dst.write(src.read())

def default_data() -> Dict:
    return {
        "request_gates": [],
        "public_gates": [],
        "verified_users": {},
        "settings": {
            "maintenance_mode": False,
            "max_results": 20,
            "allow_comments": True
        }
    }

def load_data() -> Dict:
    try:
        if not os.path.exists(DATA_FILE):
            save_data(default_data())
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.error(f"{DATA_FILE} korrupsiyalangan, yangi fayl yaratilmoqda")
        backup_data()
        return default_data()
    except Exception as e:
        logger.error(f"Ma'lumot yuklashda xatolik: {e}")
        return default_data()

def save_data(data: Dict) -> bool:
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Ma'lumot saqlashda xatolik: {e}")
        return False

def load_movies() -> Dict:
    try:
        if not os.path.exists(MOVIES_FILE):
            with open(MOVIES_FILE, "w", encoding="utf-8") as f:
                json.dump({"last_id": 0, "movies": {}}, f, indent=2, ensure_ascii=False)
        with open(MOVIES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.error(f"{MOVIES_FILE} korrupsiyalangan, yangi fayl yaratilmoqda")
        backup_data()
        return {"last_id": 0, "movies": {}}
    except Exception as e:
        logger.error(f"Kinolar yuklashda xatolik: {e}")
        return {"last_id": 0, "movies": {}}

def save_movies(data: Dict) -> bool:
    try:
        with open(MOVIES_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Kinolar saqlashda xatolik: {e}")
        return False

def load_users() -> Dict:
    try:
        if not os.path.exists(USERS_FILE):
            with open(USERS_FILE, "w", encoding="utf-8") as f:
                json.dump({}, f, indent=2, ensure_ascii=False)
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError:
        logger.error(f"{USERS_FILE} korrupsiyalangan, yangi fayl yaratilmoqda")
        backup_data()
        return {}
    except Exception as e:
        logger.error(f"Foydalanuvchilar yuklashda xatolik: {e}")
        return {}

def save_users(data: Dict) -> bool:
    try:
        with open(USERS_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        return True
    except Exception as e:
        logger.error(f"Foydalanuvchilar saqlashda xatolik: {e}")
        return False

def register_user(user_id: int) -> None:
    """Yangi foydalanuvchini ro'yxatdan o'tkazish"""
    try:
        users = load_users()
        uid = str(user_id)
        if uid not in users:
            users[uid] = {
                "history": [],
                "favorites": [],
                "joined_date": datetime.now().isoformat(),
                "last_active": datetime.now().isoformat(),
                "username": None,
                "first_name": None
            }
        else:
            users[uid]["last_active"] = datetime.now().isoformat()
        save_users(users)
    except Exception as e:
        logger.error(f"Foydalanuvchi ro'yxatdan o'tkazishda xatolik: {e}")

def update_user_history(user_id: int, movie_id: str) -> None:
    """Foydalanuvchi tarixini yangilash"""
    try:
        users = load_users()
        uid = str(user_id)
        if uid not in users:
            users[uid] = {"history": [], "favorites": []}
        
        if movie_id in users[uid]["history"]:
            users[uid]["history"].remove(movie_id)
        users[uid]["history"].insert(0, movie_id)
        
        if len(users[uid]["history"]) > 50:
            users[uid]["history"] = users[uid]["history"][:50]
        
        save_users(users)
    except Exception as e:
        logger.error(f"Tarix yangilashda xatolik: {e}")

def toggle_user_favorite(user_id: int, movie_id: str) -> bool:
    """Sevimlilar ro'yxatini o'zgartirish"""
    try:
        users = load_users()
        uid = str(user_id)
        if uid not in users:
            users[uid] = {"history": [], "favorites": []}
        
        is_fav = False
        if movie_id in users[uid]["favorites"]:
            users[uid]["favorites"].remove(movie_id)
        else:
            users[uid]["favorites"].insert(0, movie_id)
            is_fav = True
        
        save_users(users)
        return is_fav
    except Exception as e:
        logger.error(f"Sevimlilar o'zgartirishda xatolik: {e}")
        return False

# ================== QISMLAR FUNKSIYASI ==================
def get_movie_parts(main_id: str) -> List[Tuple[str, int, str]]:
    """Berilgan asosiy kino ID bo'yicha barcha qismlarni qaytaradi"""
    try:
        db = load_movies()
        parts = []
        for mid, movie in db["movies"].items():
            if movie.get("parent_id") == main_id:
                parts.append((
                    mid, 
                    movie.get("part_number", 1), 
                    movie.get("part_name", f"{movie.get('part_number', 1)}-qism")
                ))
        parts.sort(key=lambda x: x[1])
        return parts
    except Exception as e:
        logger.error(f"Qismlarni olishda xatolik: {e}")
        return []

def get_main_movie(movie_id: str) -> Optional[Dict]:
    """Qism ID berilganda asosiy kinoni qaytaradi"""
    try:
        db = load_movies()
        movie = db["movies"].get(movie_id)
        if not movie:
            return None
        
        if "parent_id" not in movie or not movie["parent_id"]:
            return movie
        
        return db["movies"].get(movie["parent_id"])
    except Exception as e:
        logger.error(f"Asosiy kinoni olishda xatolik: {e}")
        return None

def is_part_movie(movie_id: str) -> bool:
    """Kino qism ekanligini tekshiradi"""
    try:
        db = load_movies()
        movie = db["movies"].get(movie_id)
        return movie and "parent_id" in movie and movie["parent_id"]
    except Exception as e:
        logger.error(f"Qism tekshirishda xatolik: {e}")
        return False

# ================== ACCESS CONTROL ==================
async def check_user_access(user_id: int) -> Tuple[List, List]:
    """Foydalanuvchining kanallarga a'zoligini tekshirish"""
    data = load_data()
    need_request = []
    need_public = []
    
    for ch in data["request_gates"]:
        cid = str(ch["chat_id"])
        if user_id not in data["verified_users"].get(cid, []):
            need_request.append(ch)
    
    for ch in data["public_gates"]:
        try:
            member = await bot.get_chat_member(ch["chat_id"], user_id)
            if member.status not in ("member", "administrator", "creator"):
                need_public.append(ch)
        except Exception as e:
            logger.error(f"Kanal tekshirishda xatolik: {e}")
            need_public.append(ch)
    
    return need_request, need_public

async def prompt_access(message: Message) -> None:
    """Foydalanuvchiga kanallarga a'zo bo'lishni so'rash"""
    need_request, need_public = await check_user_access(message.from_user.id)
    
    rows = []
    for ch in need_request:
        rows.append([InlineKeyboardButton(text=f"🔒 {ch.get('title', 'Kanal')}", url=ch["link"])])
    for ch in need_public:
        rows.append([InlineKeyboardButton(text=f"🔓 {ch.get('title', 'Kanal')}", url=ch["link"])])
    
    rows.append([InlineKeyboardButton(text="✅ Tekshirish", callback_data="check_access")])
    
    await message.answer(
        "🔒 <b>Botdan foydalanish uchun quyidagi kanallarga a'zo bo'ling:</b>",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
    )

# ================== KEYBOARDS ==================
def main_menu_kb() -> ReplyKeyboardMarkup:
    """Asosiy menyu tugmalari"""
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔎 Qidiruv"), KeyboardButton(text="🎬 Kod")],
            [KeyboardButton(text="🎭 Janrlar"), KeyboardButton(text="📅 Yillar")],
            [KeyboardButton(text="🆕 Yangilar"), KeyboardButton(text="🔥 TOP")],
            [KeyboardButton(text="❤️ Sevimlilar"), KeyboardButton(text="🕘 Tarix")],
            [KeyboardButton(text="🎲 Tasodifiy"), KeyboardButton(text="📊 Statistika")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Menyudan tanlang..."
    )

def admin_panel_kb() -> InlineKeyboardMarkup:
    """Admin panel tugmalari"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats")],
        [InlineKeyboardButton(text="➕ Yopiq kanal", callback_data="add_request"),
         InlineKeyboardButton(text="➕ Ochiq kanal", callback_data="add_public")],
        [InlineKeyboardButton(text="📋 Kanallar", callback_data="list_channels")],
        [InlineKeyboardButton(text="🎬 Kino boshqaruvi", callback_data="movie_set")],
        [InlineKeyboardButton(text="📨 Xabar yuborish", callback_data="broadcast")],
        [InlineKeyboardButton(text="⚙️ Sozlamalar", callback_data="settings")]
    ])

def cancel_kb() -> InlineKeyboardMarkup:
    """Bekor qilish tugmasi"""
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]]
    )

def skip_kb() -> InlineKeyboardMarkup:
    """O'tkazib yuborish tugmasi"""
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="▶️ O'tkazib yuborish", callback_data="skip_step")],
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
    ])

def get_parts_keyboard(main_id: str, current_part_id: str = None) -> Optional[InlineKeyboardMarkup]:
    """Kino qismlari uchun keyboard"""
    parts = get_movie_parts(main_id)
    
    if not parts:
        return None
    
    rows = []
    temp = []
    
    for mid, part_num, part_name in parts:
        prefix = "▶️ " if mid == current_part_id else ""
        btn_text = f"{prefix}{part_name}"
        temp.append(InlineKeyboardButton(text=btn_text, callback_data=f"get_m:{mid}"))
        
        if len(temp) == 3:
            rows.append(temp)
            temp = []
    
    if temp:
        rows.append(temp)
    
    return InlineKeyboardMarkup(inline_keyboard=rows)

# ================== START HANDLER ==================
@dp.message(F.text == "/start")
async def start_command(message: Message, state: FSMContext):
    """Start komandasi"""
    try:
        register_user(message.from_user.id)
        
        if message.from_user.id == ADMIN_ID:
            await message.answer(
                "👑 <b>Admin panel</b>\n/admin - boshqaruv paneli",
                reply_markup=ReplyKeyboardRemove()
            )
            return
        
        need_request, need_public = await check_user_access(message.from_user.id)
        if need_request or need_public:
            await prompt_access(message)
        else:
            await message.answer(
                f"👋 <b>Assalomu alaykum, {message.from_user.first_name}!</b>\n"
                f"Kerakli bo'limni tanlang:",
                reply_markup=main_menu_kb()
            )
    except Exception as e:
        logger.error(f"Start komandasida xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi. Iltimos, qaytadan urinib ko'ring.")

@dp.callback_query(F.data == "check_access")
async def check_access_callback(callback: CallbackQuery):
    """A'zolikni tekshirish"""
    try:
        register_user(callback.from_user.id)
        need_request, need_public = await check_user_access(callback.from_user.id)
        
        if need_request or need_public:
            await callback.answer("❌ Hali barcha shartlar bajarilmadi", show_alert=True)
            return
        
        await callback.message.delete()
        await callback.message.answer(
            "✅ <b>Xush kelibsiz!</b>",
            reply_markup=main_menu_kb()
        )
    except Exception as e:
        logger.error(f"Access checkda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== ADMIN PANEL ==================
@dp.message(F.text == "/admin")
async def admin_panel(message: Message):
    """Admin panel"""
    if message.from_user.id != ADMIN_ID:
        await message.answer("🚫 Siz admin emassiz!")
        return
    
    try:
        await message.answer(
            "⚙️ <b>Admin Panel</b>\n"
            "Kerakli bo'limni tanlang:",
            reply_markup=admin_panel_kb()
        )
    except Exception as e:
        logger.error(f"Admin panelida xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}")

@dp.callback_query(F.data == "back")
async def back_to_admin(callback: CallbackQuery):
    """Admin panelga qaytish"""
    if callback.from_user.id != ADMIN_ID:
        await callback.answer("🚫", show_alert=True)
        return
    
    try:
        await callback.message.edit_text(
            "⚙️ <b>Admin Panel</b>",
            reply_markup=admin_panel_kb()
        )
    except Exception as e:
        logger.error(f"Qaytishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "admin_cancel")
async def admin_cancel(callback: CallbackQuery, state: FSMContext):
    """Admin amalini bekor qilish"""
    try:
        await state.clear()
        if callback.from_user.id in admin_state:
            del admin_state[callback.from_user.id]
        
        try:
            await callback.message.delete()
        except:
            pass
        
        await callback.message.answer(
            "❌ Bekor qilindi.",
            reply_markup=admin_panel_kb()
        )
    except Exception as e:
        logger.error(f"Bekor qilishda xatolik: {e}")

# ================== STATISTIKA ==================
@dp.callback_query(F.data == "admin_stats")
async def show_stats(callback: CallbackQuery):
    """Statistikani ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        start_time = time.time()
        msg = await callback.message.edit_text("🔄 <b>Hisoblanmoqda...</b>")
        end_time = time.time()
        ping = int((end_time - start_time) * 1000)
        
        users = load_users()
        movies_db = load_movies()
        
        total_users = len(users)
        total_movies = len(movies_db["movies"])
        total_views = sum(m.get("views", 0) for m in movies_db["movies"].values())
        
        # Kunlik aktiv foydalanuvchilar
        today = datetime.now().date().isoformat()
        daily_active = sum(
            1 for u in users.values() 
            if u.get("last_active", "").startswith(today)
        )
        
        # Kinolar soni (asosiy va qismlar)
        main_movies = sum(
            1 for m in movies_db["movies"].values() 
            if "parent_id" not in m or not m["parent_id"]
        )
        part_movies = total_movies - main_movies
        
        text = (
            f"📊 <b>BOT STATISTIKASI</b>\n\n"
            f"👥 <b>Foydalanuvchilar:</b>\n"
            f"   • Jami: {total_users} ta\n"
            f"   • Kunlik: {daily_active} ta\n\n"
            f"🎬 <b>Yuklangan kinolar:</b>\n"
            f"   • Jami: {total_movies} ta\n"
            f"   • Asosiy: {main_movies} ta\n"
            f"   • Qismlar: {part_movies} ta\n\n"
            f"👁 <b>Jami ko'rishlar:</b> {total_views}\n"
            f"📶 <b>Ping:</b> {ping}ms"
        )
        
        await msg.edit_text(text, reply_markup=admin_panel_kb())
    except Exception as e:
        logger.error(f"Statistika ko'rsatishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== KANAL QO'SHISH ==================
@dp.callback_query(F.data.in_(["add_request", "add_public"]))
async def add_channel_start(callback: CallbackQuery, state: FSMContext):
    """Kanal qo'shishni boshlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_chat_id)
        await state.update_data(channel_type=callback.data)
        
        await callback.message.answer(
            "📝 <b>Kanal ID sini yuboring:</b>\n"
            "<i>(Masalan: -1001234567890)</i>",
            reply_markup=cancel_kb()
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Kanal qo'shishni boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_chat_id)
async def receive_chat_id(message: Message, state: FSMContext):
    """Kanal ID sini qabul qilish"""
    try:
        chat_id_text = message.text.strip()
        
        # ID tekshirish
        if not chat_id_text.startswith("-100") or not chat_id_text[1:].isdigit():
            await message.answer(
                "❌ <b>Noto'g'ri format!</b>\n"
                "Kanal ID -100 bilan boshlanishi kerak.\n"
                "Qaytadan urinib ko'ring:",
                reply_markup=cancel_kb()
            )
            return
        
        chat_id = int(chat_id_text)
        
        # Kanal mavjudligini tekshirish
        try:
            chat = await bot.get_chat(chat_id)
        except Exception as e:
            await message.answer(
                f"❌ <b>Kanal topilmadi!</b>\n"
                f"Xatolik: {str(e)}\n\n"
                f"Bot kanalga admin qilinganligini tekshiring.",
                reply_markup=cancel_kb()
            )
            return
        
        await state.update_data(chat_id=chat_id, chat_title=chat.title)
        await state.set_state(AdminState.waiting_link)
        
        await message.answer(
            f"✅ <b>Kanal topildi:</b> {chat.title}\n\n"
            f"📎 <b>Kanal linkini yuboring:</b>\n"
            f"<i>(Masalan: https://t.me/kanal_nomi)</i>",
            reply_markup=cancel_kb()
        )
    except Exception as e:
        logger.error(f"ID qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

@dp.message(AdminState.waiting_link)
async def receive_channel_link(message: Message, state: FSMContext):
    """Kanal linkini qabul qilish"""
    try:
        link = message.text.strip()
        
        # Link formatini tekshirish
        if not link.startswith(("https://t.me/", "http://t.me/", "t.me/")):
            await message.answer(
                "❌ <b>Noto'g'ri format!</b>\n"
                "Link t.me/ bilan boshlanishi kerak.\n"
                "Qaytadan urinib ko'ring:",
                reply_markup=cancel_kb()
            )
            return
        
        data = await state.get_data()
        chat_id = data["chat_id"]
        chat_title = data["chat_title"]
        channel_type = data["channel_type"]
        
        # Kanal ma'lumotlarini olish
        try:
            members = await bot.get_chat_member_count(chat_id)
            chat_info = await bot.get_chat(chat_id)
            username = f"@{chat_info.username}" if chat_info.username else "Shaxsiy"
        except Exception as e:
            logger.error(f"Kanal ma'lumotlarini olishda xatolik: {e}")
            members = 0
            username = "Noma'lum"
        
        # Ma'lumotlarni saqlash
        d = load_data()
        channel_data = {
            "chat_id": chat_id,
            "link": link,
            "title": chat_title,
            "username": username,
            "members": members,
            "added_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        key = "request_gates" if channel_type == "add_request" else "public_gates"
        d[key].append(channel_data)
        
        if not save_data(d):
            await message.answer("❌ Ma'lumotlarni saqlashda xatolik!")
            return
        
        await state.clear()
        
        await message.answer(
            f"✅ <b>Kanal muvaffaqiyatli qo'shildi!</b>\n\n"
            f"📢 <b>Nomi:</b> {chat_title}\n"
            f"👤 <b>A'zolar:</b> {members} ta\n"
            f"🔗 <b>Username:</b> {username}\n"
            f"🆔 <b>ID:</b> <code>{chat_id}</code>\n"
            f"📎 <b>Link:</b> {link}\n"
            f"📅 <b>Qo'shilgan:</b> {channel_data['added_time']}",
            reply_markup=admin_panel_kb()
        )
    except Exception as e:
        logger.error(f"Link qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

# ================== KANAL RO'YXATI ==================
@dp.callback_query(F.data == "list_channels")
async def list_channels(callback: CallbackQuery):
    """Kanallar ro'yxatini ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        d = load_data()
        text = "📋 <b>Kanallar ro'yxati:</b>\n\n"
        
        if d["request_gates"]:
            text += "🔒 <b>Yopiq kanallar (A'zo so'rash):</b>\n"
            for idx, ch in enumerate(d["request_gates"], 1):
                text += (
                    f"{idx}. <b>{ch.get('title', 'Nomaʼlum')}</b>\n"
                    f"   👤 {ch.get('members', 0)} ta | {ch.get('username', 'Shaxsiy')}\n"
                    f"   🔗 {ch['link']}\n"
                    f"   🆔 <code>{ch['chat_id']}</code>\n"
                    f"   📅 {ch.get('added_time', 'Nomaʼlum')}\n\n"
                )
        
        if d["public_gates"]:
            text += "🔓 <b>Ochiq kanallar (Obuna tekshirish):</b>\n"
            for idx, ch in enumerate(d["public_gates"], 1):
                text += (
                    f"{idx}. <b>{ch.get('title', 'Nomaʼlum')}</b>\n"
                    f"   👤 {ch.get('members', 0)} ta | {ch.get('username', 'Shaxsiy')}\n"
                    f"   🔗 {ch['link']}\n"
                    f"   🆔 <code>{ch['chat_id']}</code>\n"
                    f"   📅 {ch.get('added_time', 'Nomaʼlum')}\n\n"
                )
        
        if not d["request_gates"] and not d["public_gates"]:
            text = "📭 <b>Kanallar ro'yxati bo'sh</b>"
        
        # Matn juda uzun bo'lsa, qisqartirish
        if len(text) > 4000:
            text = text[:4000] + "...\n\n(Kanallar soni ko'p, to'liq ko'rish uchun o'chirish menyusidan foydalaning)"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🗑 O'chirish", callback_data="delete_channels_menu")],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back")]
        ])
        
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Kanallar ro'yxatini ko'rsatishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "delete_channels_menu")
async def delete_channels_menu(callback: CallbackQuery):
    """Kanal o'chirish menyusi"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        d = load_data()
        kb_buttons = []
        
        # Yopiq kanallar uchun tugmalar
        if d["request_gates"]:
            for ch in d["request_gates"]:
                title = ch.get('title', f"ID: {ch['chat_id']}")
                kb_buttons.append([
                    InlineKeyboardButton(
                        text=f"🗑 🔒 {title[:30]}",
                        callback_data=f"del_ch:request:{ch['chat_id']}"
                    )
                ])
        
        # Ochiq kanallar uchun tugmalar
        if d["public_gates"]:
            for ch in d["public_gates"]:
                title = ch.get('title', f"ID: {ch['chat_id']}")
                kb_buttons.append([
                    InlineKeyboardButton(
                        text=f"🗑 🔓 {title[:30]}",
                        callback_data=f"del_ch:public:{ch['chat_id']}"
                    )
                ])
        
        if not kb_buttons:
            await callback.answer("📭 O'chirish uchun kanallar yo'q", show_alert=True)
            return
        
        kb_buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="list_channels")])
        
        await callback.message.edit_text(
            "🗑 <b>O'chirish uchun kanalni tanlang:</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=kb_buttons)
        )
    except Exception as e:
        logger.error(f"Kanal o'chirish menyusida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("del_ch:"))
async def delete_channel(callback: CallbackQuery):
    """Kanalni o'chirish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        parts = callback.data.split(":")
        if len(parts) != 3:
            await callback.answer("❌ Noto'g'ri ma'lumot", show_alert=True)
            return
        
        ch_type = parts[1]
        chat_id = int(parts[2])
        
        d = load_data()
        
        if ch_type == "request":
            d["request_gates"] = [ch for ch in d["request_gates"] if ch["chat_id"] != chat_id]
        elif ch_type == "public":
            d["public_gates"] = [ch for ch in d["public_gates"] if ch["chat_id"] != chat_id]
        else:
            await callback.answer("❌ Noto'g'ri kanal turi", show_alert=True)
            return
        
        if not save_data(d):
            await callback.answer("❌ Ma'lumotlarni saqlashda xatolik", show_alert=True)
            return
        
        await callback.answer("✅ Kanal o'chirildi", show_alert=True)
        await list_channels(callback)
    except Exception as e:
        logger.error(f"Kanal o'chirishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== KINO SOZLAMALARI ==================
@dp.callback_query(F.data == "movie_set")
async def movie_settings(callback: CallbackQuery):
    """Kino sozlamalari menyusi"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        mv_set = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Asosiy kino qo'shish", callback_data="add_movie")],
            [InlineKeyboardButton(text="➕ Qism qo'shish", callback_data="add_part_movie")],
            [InlineKeyboardButton(text="🔎 Kino qidirish", callback_data="admin_search_movie")],
            [InlineKeyboardButton(text="📋 Kinolar ro'yxati", callback_data="movie_lib")],
            [InlineKeyboardButton(text="🔄 Backup yaratish", callback_data="backup_movies")],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back")]
        ])
        
        await callback.message.edit_text(
            "🎬 <b>Kino boshqaruvi:</b>\n"
            "Kerakli amalni tanlang:",
            reply_markup=mv_set
        )
    except Exception as e:
        logger.error(f"Kino sozlamalarida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "backup_movies")
async def backup_movies(callback: CallbackQuery):
    """Kinolar backupini yaratish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        backup_data()
        await callback.answer("✅ Backup yaratildi!", show_alert=True)
    except Exception as e:
        logger.error(f"Backup yaratishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== ASOSIY KINO QO'SHISH ==================
@dp.callback_query(F.data == "add_movie")
async def add_movie_start(callback: CallbackQuery, state: FSMContext):
    """Kino qo'shishni boshlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_video)
        await callback.message.answer(
            "🎬 <b>Yangi kino qo'shish</b>\n\n"
            "📤 Kino videosini yuboring:",
            reply_markup=cancel_kb()
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Kino qo'shishni boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_video, F.video)
async def receive_movie_video(message: Message, state: FSMContext):
    """Kino videosini qabul qilish"""
    try:
        await state.update_data(
            file_id=message.video.file_id,
            file_name=message.video.file_name,
            file_size=message.video.file_size
        )
        await state.set_state(AdminState.waiting_name)
        
        await message.answer(
            "📝 <b>Kino nomini yozing:</b>\n"
            "<i>(Masalan: O'rgimchak odam)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Video qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

@dp.message(AdminState.waiting_name, F.text)
async def receive_movie_name(message: Message, state: FSMContext):
    """Kino nomini qabul qilish"""
    try:
        name = message.text.strip()
        if not name:
            await message.answer("❌ Nom bo'sh bo'lishi mumkin emas!", reply_markup=skip_kb())
            return
        
        await state.update_data(name=name)
        await state.set_state(AdminState.waiting_lang)
        
        await message.answer(
            "🌍 <b>Kino tilini yozing:</b>\n"
            "<i>(Masalan: O'zbek, Rus, Ingliz)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Nom qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_lang, F.text)
async def receive_movie_lang(message: Message, state: FSMContext):
    """Kino tilini qabul qilish"""
    try:
        lang = message.text.strip()
        await state.update_data(lang=lang if lang else "Noma'lum")
        await state.set_state(AdminState.waiting_year)
        
        await message.answer(
            "📅 <b>Kino yilini yozing:</b>\n"
            "<i>(Masalan: 2023)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Til qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_year, F.text)
async def receive_movie_year(message: Message, state: FSMContext):
    """Kino yilini qabul qilish"""
    try:
        year = message.text.strip()
        await state.update_data(year=year if year else "Noma'lum")
        await state.set_state(AdminState.waiting_quality)
        
        await message.answer(
            "💿 <b>Kino sifatini yozing:</b>\n"
            "<i>(Masalan: HD, FullHD, 4K)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Yil qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_quality, F.text)
async def receive_movie_quality(message: Message, state: FSMContext):
    """Kino sifatini qabul qilish"""
    try:
        quality = message.text.strip()
        await state.update_data(quality=quality if quality else "Noma'lum")
        await state.set_state(AdminState.waiting_director)
        
        await message.answer(
            "🎥 <b>Rejissyorni yozing:</b>\n"
            "<i>(Masalan: Stiven Spilberg)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Sifat qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_director, F.text)
async def receive_movie_director(message: Message, state: FSMContext):
    """Rejissyorni qabul qilish"""
    try:
        director = message.text.strip()
        await state.update_data(director=director if director else "Noma'lum")
        await state.set_state(AdminState.waiting_actors)
        
        await message.answer(
            "👥 <b>Aktyorlarni yozing:</b>\n"
            "<i>(Masalan: Tom Kruz, Uill Smit)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Rejissyor qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_actors, F.text)
async def receive_movie_actors(message: Message, state: FSMContext):
    """Aktyorlarni qabul qilish"""
    try:
        actors = message.text.strip()
        await state.update_data(actors=actors if actors else "Noma'lum")
        await state.set_state(AdminState.waiting_dubbing)
        
        await message.answer(
            "🎙 <b>Dublaj muallifini yozing:</b>\n"
            "<i>(Masalan: UzbekKino, Tarjimon)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Aktyorlar qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_dubbing, F.text)
async def receive_movie_dubbing(message: Message, state: FSMContext):
    """Dublaj muallifini qabul qilish"""
    try:
        dubbing = message.text.strip()
        await state.update_data(dubbing=dubbing if dubbing else "Noma'lum")
        await state.set_state(AdminState.waiting_keywords)
        
        await message.answer(
            "🔑 <b>Kalit so'zlarni yozing:</b>\n"
            "<i>(Qidiruv uchun, vergul bilan ajrating)</i>",
            reply_markup=skip_kb()
        )
    except Exception as e:
        logger.error(f"Dublaj qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.message(AdminState.waiting_keywords, F.text)
async def receive_movie_keywords(message: Message, state: FSMContext):
    """Kalit so'zlarni qabul qilish"""
    try:
        keywords = message.text.strip()
        await state.update_data(keywords=keywords if keywords else "Noma'lum")
        
        # Ma'lumotlarni olish
        data = await state.get_data()
        
        # Avtomatik ID generatsiya
        db = load_movies()
        auto_id = str(db["last_id"] + 1)
        
        # Caption yaratish
        caption = (
            f"🎬 <b>{data.get('name', 'Nomaʼlum')}</b> ({data.get('year', 'Nomaʼlum')})\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🌍 Til: {data.get('lang', 'Nomaʼlum')}\n"
            f"💿 Sifat: {data.get('quality', 'Nomaʼlum')}\n"
            f"🎥 Rejissyor: {data.get('director', 'Nomaʼlum')}\n"
            f"👥 Aktyorlar: {data.get('actors', 'Nomaʼlum')}\n"
            f"🎙 Dublaj: {data.get('dubbing', 'Nomaʼlum')}\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"📌 <b>YANGI KINO: ID {auto_id}</b>\n"
            f"🆔 <b>Kino kodi:</b> {auto_id}\n"
            f"🤖 <b>Bot:</b> {BOT_USERNAME}"
        )
        
        # Preview ko'rsatish
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Saqlash", callback_data="confirm_save_main")],
            [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
        ])
        
        await message.answer_video(
            video=data["file_id"],
            caption=caption,
            reply_markup=kb
        )
        
        # Ma'lumotlarni vaqtincha saqlash
        await state.update_data(auto_id=auto_id, caption=caption)
        
    except Exception as e:
        logger.error(f"Kalit so'zlar qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=skip_kb())

@dp.callback_query(F.data == "confirm_save_main")
async def confirm_save_main_movie(callback: CallbackQuery, state: FSMContext):
    """Asosiy kinoni saqlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = await state.get_data()
        db = load_movies()
        
        final_id = data.get("custom_id", data["auto_id"])
        
        # ID bandligini tekshirish
        if final_id in db["movies"]:
            await callback.message.edit_caption(
                caption="❌ <b>Bu ID band!</b>\nBoshqa ID kiriting yoki avtomatik ID dan foydalaning.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
                    [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
                ])
            )
            return
        
        # Kino ma'lumotlarini tayyorlash
        movie_entry = {
            "file_id": data["file_id"],
            "caption": data["caption"],
            "name": data.get("name", "Nomaʼlum"),
            "lang": data.get("lang", "Nomaʼlum"),
            "year": data.get("year", "Nomaʼlum"),
            "quality": data.get("quality", "Nomaʼlum"),
            "director": data.get("director", "Nomaʼlum"),
            "actors": data.get("actors", "Nomaʼlum"),
            "dubbing": data.get("dubbing", "Nomaʼlum"),
            "keywords": data.get("keywords", "Nomaʼlum"),
            "views": 0,
            "added_time": datetime.now().isoformat()
        }
        
        # Saqlash
        db["movies"][final_id] = movie_entry
        if int(final_id) > db["last_id"]:
            db["last_id"] = int(final_id)
        
        if not save_movies(db):
            await callback.answer("❌ Ma'lumotlarni saqlashda xatolik", show_alert=True)
            return
        
        await state.clear()
        
        await callback.message.edit_caption(
            caption=f"✅ <b>Kino muvaffaqiyatli saqlandi!</b>\n\nID: {final_id}",
            reply_markup=None
        )
        
        await callback.message.answer(
            f"✅ Kino qo'shildi! ID: {final_id}",
            reply_markup=admin_panel_kb()
        )
        
    except Exception as e:
        logger.error(f"Kinoni saqlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== ID O'ZGARTIRISH ==================
@dp.callback_query(F.data == "change_movie_id")
async def change_movie_id_start(callback: CallbackQuery, state: FSMContext):
    """Kino ID sini o'zgartirish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_custom_id)
        await callback.message.edit_caption(
            caption="🔢 <b>Yangi ID kiriting:</b>\n<i>(Faqat raqam)</i>",
            reply_markup=cancel_kb()
        )
    except Exception as e:
        logger.error(f"ID o'zgartirishni boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_custom_id, F.text.regexp(r'^\d+$'))
async def receive_custom_id(message: Message, state: FSMContext):
    """Yangi ID ni qabul qilish"""
    try:
        custom_id = message.text.strip()
        
        # ID bandligini tekshirish
        db = load_movies()
        if custom_id in db["movies"]:
            await message.answer(
                "❌ <b>Bu ID band!</b>\nBoshqa ID kiriting:",
                reply_markup=cancel_kb()
            )
            return
        
        await state.update_data(custom_id=custom_id)
        
        # Preview ni yangilash
        data = await state.get_data()
        old_caption = data["caption"]
        new_caption = old_caption.replace(
            f"ID {data['auto_id']}", f"ID {custom_id}"
        ).replace(
            f"Kino kodi:</b> {data['auto_id']}", f"Kino kodi:</b> {custom_id}"
        )
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Saqlash", callback_data="confirm_save_main")],
            [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
        ])
        
        await message.answer_video(
            video=data["file_id"],
            caption=new_caption,
            reply_markup=kb
        )
        
        await state.update_data(caption=new_caption)
        
    except Exception as e:
        logger.error(f"ID qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

# ================== QISM QO'SHISH ==================
@dp.callback_query(F.data == "add_part_movie")
async def add_part_start(callback: CallbackQuery):
    """Qism qo'shishni boshlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        db = load_movies()
        main_movies = []
        
        for mid, movie in db["movies"].items():
            if "parent_id" not in movie or not movie["parent_id"]:
                main_movies.append((mid, movie["name"]))
        
        if not main_movies:
            await callback.answer("❌ Avval asosiy kino qo'shing!", show_alert=True)
            return
        
        # Oxirgi 50 ta kinoni ko'rsatish
        main_movies = sorted(main_movies, key=lambda x: int(x[0]), reverse=True)[:50]
        
        rows = []
        for mid, name in main_movies:
            parts = get_movie_parts(mid)
            part_count = len(parts)
            btn_text = f"{mid}. {name[:20]} ({part_count} qism)"
            rows.append([InlineKeyboardButton(text=btn_text, callback_data=f"select_for_part:{mid}")])
        
        rows.append([InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")])
        
        await callback.message.edit_text(
            "🎬 <b>Qism qo'shish uchun asosiy kinoni tanlang:</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
    except Exception as e:
        logger.error(f"Qism qo'shishni boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("select_for_part:"))
async def select_movie_for_part(callback: CallbackQuery, state: FSMContext):
    """Qism qo'shish uchun asosiy kinoni tanlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        main_id = callback.data.split(":")[1]
        db = load_movies()
        main_movie = db["movies"].get(main_id)
        
        if not main_movie:
            await callback.answer("❌ Kino topilmadi!", show_alert=True)
            return
        
        parts = get_movie_parts(main_id)
        next_part_num = len(parts) + 1
        new_id = str(db["last_id"] + 1)
        
        # Ma'lumotlarni saqlash
        await state.update_data(
            step="part",
            parent_id=main_id,
            main_movie=main_movie,
            part_number=next_part_num,
            auto_id=new_id
        )
        
        await state.set_state(AdminState.waiting_video)
        
        await callback.message.answer(
            f"🎬 <b>Yangi qism qo'shish</b>\n"
            f"📌 <b>Asosiy kino:</b> {main_movie.get('name', 'Nomaʼlum')}\n"
            f"🔢 <b>Qism raqami:</b> {next_part_num}\n"
            f"🆔 <b>Avtomatik ID:</b> {new_id}\n\n"
            f"📤 Qism videosini yuboring:",
            reply_markup=cancel_kb()
        )
        
        await callback.answer()
    except Exception as e:
        logger.error(f"Asosiy kinoni tanlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_video, F.video)
async def receive_part_video(message: Message, state: FSMContext):
    """Qism videosini qabul qilish"""
    try:
        data = await state.get_data()
        
        if data.get("step") != "part":
            # Bu asosiy kino qo'shish uchun
            return
        
        await state.update_data(
            file_id=message.video.file_id,
            file_name=message.video.file_name
        )
        
        await message.answer(
            "📝 <b>Qism nomini yozing:</b>\n"
            "<i>(Masalan: 2-qism, Davomi, Final)</i>",
            reply_markup=skip_kb()
        )
        
    except Exception as e:
        logger.error(f"Qism video qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

@dp.message(AdminState.waiting_video, lambda m: not m.video)
async def invalid_video(message: Message):
    """Noto'g'ri video formati"""
    await message.answer(
        "❌ <b>Iltimos, video yuboring!</b>",
        reply_markup=cancel_kb()
    )

# ================== QISM NOMI ==================
@dp.message(AdminState.waiting_video, F.text)
async def receive_part_name(message: Message, state: FSMContext):
    """Qism nomini qabul qilish"""
    try:
        data = await state.get_data()
        
        if data.get("step") != "part":
            return
        
        part_name = message.text.strip()
        await state.update_data(part_name=part_name if part_name else f"{data['part_number']}-qism")
        
        # Ma'lumotlarni olish
        data = await state.get_data()
        main_movie = data["main_movie"]
        
        # Meros olish uchun so'rash
        await message.answer(
            "🔄 <b>Ma'lumotlarni meros qilib olish:</b>\n\n"
            f"🎬 <b>Nomi:</b> {main_movie.get('name', 'Nomaʼlum')}\n"
            f"🌍 <b>Til:</b> {main_movie.get('lang', 'Nomaʼlum')}\n"
            f"📅 <b>Yil:</b> {main_movie.get('year', 'Nomaʼlum')}\n"
            f"🎥 <b>Rejissyor:</b> {main_movie.get('director', 'Nomaʼlum')}\n"
            f"👥 <b>Aktyorlar:</b> {main_movie.get('actors', 'Nomaʼlum')}\n"
            f"🎙 <b>Dublaj:</b> {main_movie.get('dubbing', 'Nomaʼlum')}\n\n"
            f"✅ <b>Barcha ma'lumotlarni asosiy kinodan olsam bo'ladimi?</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="✅ Ha, hammasini olish", callback_data="inherit_all")],
                [InlineKeyboardButton(text="✏️ Yo'q, alohida kiritish", callback_data="inherit_manual")],
                [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
            ])
        )
        
    except Exception as e:
        logger.error(f"Qism nomi qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

@dp.callback_query(F.data == "inherit_all")
async def inherit_all_data(callback: CallbackQuery, state: FSMContext):
    """Barcha ma'lumotlarni meros qilib olish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = await state.get_data()
        main_movie = data["main_movie"]
        
        # Asosiy kinodan ma'lumotlarni olish
        part_name = data.get("part_name", f"{data['part_number']}-qism")
        
        # Caption yaratish
        caption = (
            f"🎬 <b>{main_movie.get('name', 'Nomaʼlum')}</b> ({main_movie.get('year', 'Nomaʼlum')})\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🌍 Til: {main_movie.get('lang', 'Nomaʼlum')}\n"
            f"💿 Sifat: {main_movie.get('quality', 'Nomaʼlum')}\n"
            f"🎥 Rejissyor: {main_movie.get('director', 'Nomaʼlum')}\n"
            f"👥 Aktyorlar: {main_movie.get('actors', 'Nomaʼlum')}\n"
            f"🎙 Dublaj: {main_movie.get('dubbing', 'Nomaʼlum')}\n"
            f"➖➖➖➖➖➖➖➖➖➖\n"
            f"🎬 <b>Qism:</b> {part_name}\n"
            f"📌 <b>YANGI QISM: ID {data['auto_id']}</b>\n"
            f"🆔 <b>Kino kodi:</b> {data['auto_id']}\n"
            f"🤖 <b>Bot:</b> {BOT_USERNAME}"
        )
        
        await state.update_data(caption=caption)
        
        # Preview ko'rsatish
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Saqlash", callback_data="confirm_save_part")],
            [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
        ])
        
        await callback.message.delete()
        await callback.message.answer_video(
            video=data["file_id"],
            caption=caption,
            reply_markup=kb
        )
        
    except Exception as e:
        logger.error(f"Meros olishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "inherit_manual")
async def inherit_manual(callback: CallbackQuery, state: FSMContext):
    """Ma'lumotlarni alohida kiritish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_name)
        await callback.message.answer(
            "📝 <b>Kino nomini yozing:</b>",
            reply_markup=skip_kb()
        )
        await callback.message.delete()
    except Exception as e:
        logger.error(f"Alohida kiritishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "confirm_save_part")
async def confirm_save_part(callback: CallbackQuery, state: FSMContext):
    """Qismni saqlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = await state.get_data()
        db = load_movies()
        
        final_id = data.get("custom_id", data["auto_id"])
        
        # ID bandligini tekshirish
        if final_id in db["movies"]:
            await callback.message.edit_caption(
                caption="❌ <b>Bu ID band!</b>\nBoshqa ID kiriting.",
                reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
                    [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
                ])
            )
            return
        
        main_movie = data["main_movie"]
        part_name = data.get("part_name", f"{data['part_number']}-qism")
        
        # Qism ma'lumotlarini tayyorlash
        part_entry = {
            "file_id": data["file_id"],
            "caption": data["caption"],
            "name": main_movie.get("name", "Nomaʼlum"),
            "lang": main_movie.get("lang", "Nomaʼlum"),
            "year": main_movie.get("year", "Nomaʼlum"),
            "quality": main_movie.get("quality", "Nomaʼlum"),
            "director": main_movie.get("director", "Nomaʼlum"),
            "actors": main_movie.get("actors", "Nomaʼlum"),
            "dubbing": main_movie.get("dubbing", "Nomaʼlum"),
            "keywords": main_movie.get("keywords", "Nomaʼlum"),
            "views": 0,
            "parent_id": data["parent_id"],
            "part_number": data["part_number"],
            "part_name": part_name,
            "added_time": datetime.now().isoformat()
        }
        
        # Saqlash
        db["movies"][final_id] = part_entry
        if int(final_id) > db["last_id"]:
            db["last_id"] = int(final_id)
        
        if not save_movies(db):
            await callback.answer("❌ Ma'lumotlarni saqlashda xatolik", show_alert=True)
            return
        
        await state.clear()
        
        await callback.message.edit_caption(
            caption=f"✅ <b>Qism muvaffaqiyatli saqlandi!</b>\n\nID: {final_id}\nQism: {part_name}",
            reply_markup=None
        )
        
        await callback.message.answer(
            f"✅ Qism qo'shildi! ID: {final_id}",
            reply_markup=admin_panel_kb()
        )
        
    except Exception as e:
        logger.error(f"Qismni saqlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== SKIP STEP ==================
@dp.callback_query(F.data == "skip_step")
async def skip_step_handler(callback: CallbackQuery, state: FSMContext):
    """Bosqichni o'tkazib yuborish"""
    try:
        current_state = await state.get_state()
        
        if current_state == AdminState.waiting_name:
            await state.update_data(name="Noma'lum")
            await state.set_state(AdminState.waiting_lang)
            await callback.message.edit_text(
                "🌍 <b>Kino tilini yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_lang:
            await state.update_data(lang="Noma'lum")
            await state.set_state(AdminState.waiting_year)
            await callback.message.edit_text(
                "📅 <b>Kino yilini yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_year:
            await state.update_data(year="Noma'lum")
            await state.set_state(AdminState.waiting_quality)
            await callback.message.edit_text(
                "💿 <b>Kino sifatini yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_quality:
            await state.update_data(quality="Noma'lum")
            await state.set_state(AdminState.waiting_director)
            await callback.message.edit_text(
                "🎥 <b>Rejissyorni yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_director:
            await state.update_data(director="Noma'lum")
            await state.set_state(AdminState.waiting_actors)
            await callback.message.edit_text(
                "👥 <b>Aktyorlarni yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_actors:
            await state.update_data(actors="Noma'lum")
            await state.set_state(AdminState.waiting_dubbing)
            await callback.message.edit_text(
                "🎙 <b>Dublaj muallifini yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_dubbing:
            await state.update_data(dubbing="Noma'lum")
            await state.set_state(AdminState.waiting_keywords)
            await callback.message.edit_text(
                "🔑 <b>Kalit so'zlarni yozing:</b>\n"
                "<i>(O'tkazib yuborildi)</i>",
                reply_markup=skip_kb()
            )
        
        elif current_state == AdminState.waiting_keywords:
            await state.update_data(keywords="Noma'lum")
            # Yakunlash
            data = await state.get_data()
            
            if data.get("step") == "part":
                # Qism uchun
                main_movie = data["main_movie"]
                part_name = data.get("part_name", f"{data['part_number']}-qism")
                
                caption = (
                    f"🎬 <b>{main_movie.get('name', 'Nomaʼlum')}</b> ({main_movie.get('year', 'Nomaʼlum')})\n"
                    f"➖➖➖➖➖➖➖➖➖➖\n"
                    f"🌍 Til: {main_movie.get('lang', 'Nomaʼlum')}\n"
                    f"💿 Sifat: {main_movie.get('quality', 'Nomaʼlum')}\n"
                    f"🎥 Rejissyor: {main_movie.get('director', 'Nomaʼlum')}\n"
                    f"👥 Aktyorlar: {main_movie.get('actors', 'Nomaʼlum')}\n"
                    f"🎙 Dublaj: {main_movie.get('dubbing', 'Nomaʼlum')}\n"
                    f"➖➖➖➖➖➖➖➖➖➖\n"
                    f"🎬 <b>Qism:</b> {part_name}\n"
                    f"📌 <b>YANGI QISM: ID {data['auto_id']}</b>\n"
                    f"🆔 <b>Kino kodi:</b> {data['auto_id']}\n"
                    f"🤖 <b>Bot:</b> {BOT_USERNAME}"
                )
                
                await state.update_data(caption=caption)
                
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="✅ Saqlash", callback_data="confirm_save_part")],
                    [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
                    [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
                ])
                
                await callback.message.delete()
                await callback.message.answer_video(
                    video=data["file_id"],
                    caption=caption,
                    reply_markup=kb
                )
            else:
                # Asosiy kino uchun
                db = load_movies()
                auto_id = str(db["last_id"] + 1)
                
                caption = (
                    f"🎬 <b>{data.get('name', 'Nomaʼlum')}</b> ({data.get('year', 'Nomaʼlum')})\n"
                    f"➖➖➖➖➖➖➖➖➖➖\n"
                    f"🌍 Til: {data.get('lang', 'Nomaʼlum')}\n"
                    f"💿 Sifat: {data.get('quality', 'Nomaʼlum')}\n"
                    f"🎥 Rejissyor: {data.get('director', 'Nomaʼlum')}\n"
                    f"👥 Aktyorlar: {data.get('actors', 'Nomaʼlum')}\n"
                    f"🎙 Dublaj: {data.get('dubbing', 'Nomaʼlum')}\n"
                    f"➖➖➖➖➖➖➖➖➖➖\n"
                    f"📌 <b>YANGI KINO: ID {auto_id}</b>\n"
                    f"🆔 <b>Kino kodi:</b> {auto_id}\n"
                    f"🤖 <b>Bot:</b> {BOT_USERNAME}"
                )
                
                await state.update_data(auto_id=auto_id, caption=caption)
                
                kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text="✅ Saqlash", callback_data="confirm_save_main")],
                    [InlineKeyboardButton(text="📝 ID o'zgartirish", callback_data="change_movie_id")],
                    [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
                ])
                
                await callback.message.delete()
                await callback.message.answer_video(
                    video=data["file_id"],
                    caption=caption,
                    reply_markup=kb
                )
        
        else:
            await callback.answer("Bu bosqichda o'tkazib yuborib bo'lmaydi", show_alert=True)
            
    except Exception as e:
        logger.error(f"Skip stepda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== KINO QIDIRUV (ADMIN) ==================
@dp.callback_query(F.data == "admin_search_movie")
async def admin_search_start(callback: CallbackQuery, state: FSMContext):
    """Admin qidiruvini boshlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_admin_search)
        await callback.message.answer(
            "🔎 <b>Qidiruv matnini kiriting:</b>\n"
            "<i>(Nomi, ID yoki kalit so'z)</i>",
            reply_markup=cancel_kb()
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Admin qidiruvini boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_admin_search, F.text)
async def admin_search_process(message: Message, state: FSMContext):
    """Admin qidiruvini amalga oshirish"""
    try:
        query = message.text.strip().lower()
        db = load_movies()
        
        found = []
        for mid, movie in db["movies"].items():
            name = movie.get("name", "").lower()
            keywords = movie.get("keywords", "").lower()
            
            if query == mid or query in name or query in keywords:
                found.append((mid, movie["name"]))
        
        await state.clear()
        
        if not found:
            await message.answer(
                "❌ Hech narsa topilmadi.",
                reply_markup=admin_panel_kb()
            )
            return
        
        found = found[:20]
        rows = []
        for mid, name in found:
            rows.append([InlineKeyboardButton(
                text=f"{mid}. {name[:30]}",
                callback_data=f"view_movie:{mid}"
            )])
        
        rows.append([InlineKeyboardButton(text="❌ Yopish", callback_data="admin_cancel")])
        
        await message.answer(
            f"🔎 <b>Qidiruv natijalari ({len(found)}):</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        
    except Exception as e:
        logger.error(f"Admin qidiruvida xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=admin_panel_kb())

# ================== KINOLAR RO'YXATI ==================
@dp.callback_query(F.data == "movie_lib")
async def show_movie_library(callback: CallbackQuery):
    """Kinolar ro'yxatini ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await paginate_movies(callback, 0)
    except Exception as e:
        logger.error(f"Kino ro'yxatida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

async def paginate_movies(callback: CallbackQuery, page: int):
    """Kinolar ro'yxatini sahifalash"""
    try:
        db = load_movies()
        
        # Faqat asosiy kinolarni ko'rsatish
        keys = []
        for k, v in db["movies"].items():
            if "parent_id" not in v or not v["parent_id"]:
                keys.append(k)
        
        keys = sorted(keys, key=lambda x: int(x))
        
        if not keys:
            await callback.message.edit_text(
                "📭 <b>Kino bazasi bo'sh</b>",
                reply_markup=admin_panel_kb()
            )
            return
        
        total_pages = math.ceil(len(keys) / 10)
        page = max(0, min(page, total_pages - 1))
        
        start_idx = page * 10
        end_idx = min(start_idx + 10, len(keys))
        chunk = keys[start_idx:end_idx]
        
        text = f"📋 <b>Kinolar ro'yxati</b> ({page + 1}/{total_pages})\n\n"
        
        rows = []
        for k in chunk:
            movie = db["movies"][k]
            parts = get_movie_parts(k)
            part_count = len(parts)
            views = movie.get("views", 0)
            text += f"• {k}. <b>{movie['name']}</b> - 👁 {views} ({part_count} qism)\n"
            rows.append([InlineKeyboardButton(
                text=f"{k}. {movie['name'][:20]} ({part_count})",
                callback_data=f"view_movie:{k}"
            )])
        
        # Navigatsiya tugmalari
        nav_buttons = []
        if page > 0:
            nav_buttons.append(InlineKeyboardButton(text="⬅️", callback_data=f"page_movies:{page - 1}"))
        nav_buttons.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="noop"))
        if page < total_pages - 1:
            nav_buttons.append(InlineKeyboardButton(text="➡️", callback_data=f"page_movies:{page + 1}"))
        
        if nav_buttons:
            rows.append(nav_buttons)
        
        rows.append([
            InlineKeyboardButton(text="🔎 Qidirish", callback_data="admin_search_movie"),
            InlineKeyboardButton(text="🔙 Orqaga", callback_data="movie_set")
        ])
        
        await callback.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        
    except Exception as e:
        logger.error(f"Sahifalashda xatolik: {e}")
        raise

@dp.callback_query(F.data.startswith("page_movies:"))
async def page_movies_handler(callback: CallbackQuery):
    """Sahifalash handleri"""
    try:
        page = int(callback.data.split(":")[1])
        await paginate_movies(callback, page)
    except Exception as e:
        logger.error(f"Sahifa o'tishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("view_movie:"))
async def view_movie_details(callback: CallbackQuery):
    """Kino tafsilotlarini ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        mid = callback.data.split(":")[1]
        db = load_movies()
        movie = db["movies"].get(mid)
        
        if not movie:
            await callback.answer("❌ Kino topilmadi", show_alert=True)
            return
        
        # Qismlarni tekshirish
        parts = get_movie_parts(mid)
        
        kb_buttons = [
            [InlineKeyboardButton(text="✏️ Tahrirlash", callback_data=f"edit_movie:{mid}"),
             InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"del_movie_cnf:{mid}")],
        ]
        
        if parts:
            kb_buttons.append([
                InlineKeyboardButton(text=f"🎬 Qismlar ({len(parts)})", callback_data=f"show_parts:{mid}")
            ])
        else:
            kb_buttons.append([
                InlineKeyboardButton(text="➕ Qism qo'shish", callback_data=f"add_part_to:{mid}")
            ])
        
        kb_buttons.append([InlineKeyboardButton(text="🔙 Orqaga", callback_data="movie_lib")])
        
        kb = InlineKeyboardMarkup(inline_keyboard=kb_buttons)
        
        # Captionni tayyorlash
        caption = movie["caption"]
        if "parent_id" in movie and movie["parent_id"]:
            main_movie = db["movies"].get(movie["parent_id"])
            if main_movie:
                part_name = movie.get("part_name", f"{movie.get('part_number', '?')}-qism")
                caption = f"🎬 <b>{main_movie['name']}</b> - {part_name}\n\n" + caption
        
        await callback.message.answer_video(
            video=movie["file_id"],
            caption=caption,
            reply_markup=kb
        )
        
    except Exception as e:
        logger.error(f"Kino tafsilotlarida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== QISMLARNI KO'RISH ==================
@dp.callback_query(F.data.startswith("show_parts:"))
async def show_parts_list(callback: CallbackQuery):
    """Qismlar ro'yxatini ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        main_id = callback.data.split(":")[1]
        parts = get_movie_parts(main_id)
        
        if not parts:
            await callback.answer("❌ Qismlar topilmadi!", show_alert=True)
            return
        
        db = load_movies()
        main_movie = db["movies"].get(main_id)
        
        text = f"🎬 <b>{main_movie.get('name', 'Nomaʼlum')}</b> qismlari:\n\n"
        
        rows = []
        for mid, part_num, part_name in parts:
            movie = db["movies"].get(mid, {})
            views = movie.get("views", 0)
            text += f"{part_num}. <b>{part_name}</b> — 👁 {views}\n"
            rows.append([InlineKeyboardButton(
                text=f"{part_num}. {part_name[:20]} ({views})",
                callback_data=f"view_part:{mid}"
            )])
        
        rows.append([
            InlineKeyboardButton(text="➕ Qism qo'shish", callback_data=f"add_part_to:{main_id}"),
            InlineKeyboardButton(text="🔙 Orqaga", callback_data=f"view_movie:{main_id}")
        ])
        
        await callback.message.edit_text(
            text,
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        
    except Exception as e:
        logger.error(f"Qismlar ro'yxatida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("view_part:"))
async def view_part_details(callback: CallbackQuery):
    """Qism tafsilotlarini ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        part_id = callback.data.split(":")[1]
        db = load_movies()
        part = db["movies"].get(part_id)
        
        if not part:
            await callback.answer("❌ Qism topilmadi!", show_alert=True)
            return
        
        main_id = part.get("parent_id")
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✏️ Tahrirlash", callback_data=f"edit_movie:{part_id}"),
             InlineKeyboardButton(text="🗑 O'chirish", callback_data=f"del_movie_cnf:{part_id}")],
            [InlineKeyboardButton(text="🔙 Asosiy kinoga", callback_data=f"view_movie:{main_id}")],
            [InlineKeyboardButton(text="🎬 Barcha qismlar", callback_data=f"show_parts:{main_id}")]
        ])
        
        await callback.message.answer_video(
            video=part["file_id"],
            caption=part["caption"],
            reply_markup=kb
        )
        
    except Exception as e:
        logger.error(f"Qism tafsilotlarida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== KINO O'CHIRISH ==================
@dp.callback_query(F.data.startswith("del_movie_cnf:"))
async def delete_movie_confirm(callback: CallbackQuery):
    """Kino o'chirishni tasdiqlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        mid = callback.data.split(":")[1]
        db = load_movies()
        movie = db["movies"].get(mid)
        
        if not movie:
            await callback.answer("❌ Kino topilmadi", show_alert=True)
            return
        
        # Asosiy kino ekanligini tekshirish
        is_main = "parent_id" not in movie or not movie["parent_id"]
        
        warning = ""
        if is_main:
            parts = get_movie_parts(mid)
            if parts:
                warning = f"\n\n⚠️ <b>Ogohlantirish:</b> Bu kino {len(parts)} ta qismga ega. Barcha qismlar ham o'chadi!"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Ha, o'chirish", callback_data=f"exec_del:{mid}"),
             InlineKeyboardButton(text="❌ Yo'q", callback_data=f"view_movie:{mid}")]
        ])
        
        await callback.message.answer(
            f"⚠️ <b>{movie.get('name')}</b> ({mid}) kinosini o'chirasizmi?{warning}",
            reply_markup=kb
        )
        
    except Exception as e:
        logger.error(f"Kino o'chirish tasdiqlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("exec_del:"))
async def execute_delete_movie(callback: CallbackQuery):
    """Kino o'chirishni amalga oshirish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        mid = callback.data.split(":")[1]
        db = load_movies()
        
        if mid not in db["movies"]:
            await callback.answer("❌ Kino topilmadi", show_alert=True)
            return
        
        movie = db["movies"][mid]
        deleted_count = 1
        
        # Agar asosiy kino bo'lsa, barcha qismlarni ham o'chirish
        if "parent_id" not in movie or not movie["parent_id"]:
            parts = get_movie_parts(mid)
            for part_id, _, _ in parts:
                if part_id in db["movies"]:
                    del db["movies"][part_id]
                    deleted_count += 1
        
        del db["movies"][mid]
        
        if not save_movies(db):
            await callback.answer("❌ Ma'lumotlarni saqlashda xatolik", show_alert=True)
            return
        
        await callback.answer(f"✅ {deleted_count} ta kino o'chirildi", show_alert=True)
        
        # Kinolar ro'yxatiga qaytish
        await show_movie_library(callback)
        
    except Exception as e:
        logger.error(f"Kino o'chirishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== USER MENU HANDLERS ==================
@dp.message(F.text == "🎬 Kod")
async def handler_code_info(message: Message, state: FSMContext):
    """Kod orqali qidirish"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    await state.set_state(UserState.waiting_code)
    await message.answer(
        "🔢 <b>Kino kodini yuboring:</b>\n"
        "<i>(Masalan: 45)</i>"
    )

@dp.message(UserState.waiting_code, F.text.regexp(r'^\d+$'))
async def process_code_search(message: Message, state: FSMContext):
    """Kod bo'yicha qidiruvni amalga oshirish"""
    try:
        await state.clear()
        movie_id = message.text.strip()
        await get_movie_logic(message, movie_id)
    except Exception as e:
        logger.error(f"Kod qidiruvida xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "🔎 Qidiruv")
async def handler_search(message: Message, state: FSMContext):
    """Nom bo'yicha qidirish"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    await state.set_state(UserState.waiting_search)
    await message.answer(
        "✍️ <b>Kino nomini yozing:</b>\n"
        "<i>(Masalan: O'rgimchak odam)</i>"
    )

@dp.message(UserState.waiting_search, F.text)
async def process_search(message: Message, state: FSMContext):
    """Nom bo'yicha qidiruvni amalga oshirish"""
    try:
        query = message.text.strip().lower()
        movie_db = load_movies()
        
        found = []
        for mid, movie in movie_db["movies"].items():
            # Faqat asosiy kinolarni qidirish
            if "parent_id" not in movie or not movie["parent_id"]:
                name = movie.get("name", "").lower()
                keywords = movie.get("keywords", "").lower()
                
                if query in name or query in keywords:
                    found.append((mid, movie.get("name")))
        
        await state.clear()
        
        if not found:
            await message.answer("❌ Hech narsa topilmadi.")
            return
        
        # Eng yaxshi natijalarni olish
        found = found[:20]
        rows = []
        for mid, name in found:
            rows.append([InlineKeyboardButton(
                text=f"{mid}. {name[:30]}",
                callback_data=f"get_m:{mid}"
            )])
        
        await message.answer(
            f"🔎 <b>'{message.text}' bo'yicha natijalar:</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        
    except Exception as e:
        logger.error(f"Qidiruvda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "🎭 Janrlar")
async def handler_genres(message: Message):
    """Janrlar bo'yicha"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        movie_db = load_movies()
        genres_set = set()
        
        for movie in movie_db["movies"].values():
            if "parent_id" not in movie or not movie["parent_id"]:
                if "genres" in movie and movie["genres"]:
                    for g in movie["genres"]:
                        genres_set.add(g)
        
        if not genres_set:
            await message.answer("📂 Hozircha janrlar yo'q.")
            return
        
        rows = []
        temp = []
        for g in sorted(genres_set):
            temp.append(InlineKeyboardButton(text=g, callback_data=f"list_genre:{g}"))
            if len(temp) == 2:
                rows.append(temp)
                temp = []
        if temp:
            rows.append(temp)
        
        await message.answer(
            "🎭 <b>Janrni tanlang:</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
    except Exception as e:
        logger.error(f"Janrlar ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.callback_query(F.data.startswith("list_genre:"))
async def show_genre_movies(callback: CallbackQuery):
    """Janr bo'yicha kinolarni ko'rsatish"""
    try:
        genre = callback.data.split(":")[1]
        movie_db = load_movies()
        
        found = []
        for mid, movie in movie_db["movies"].items():
            if ("parent_id" not in movie or not movie["parent_id"]) and "genres" in movie and genre in movie["genres"]:
                found.append((mid, movie["name"]))
        
        if not found:
            await callback.answer("Bu janrda kino yo'q")
            return
        
        rows = []
        for mid, name in found[:20]:
            rows.append([InlineKeyboardButton(
                text=f"{mid}. {name[:30]}",
                callback_data=f"get_m:{mid}"
            )])
        
        await callback.message.answer(
            f"🎭 <b>{genre}</b> janridagi kinolar:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Janr kinolarida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(F.text == "📅 Yillar")
async def handler_years(message: Message):
    """Yillar bo'yicha"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        movie_db = load_movies()
        years_set = set()
        
        for movie in movie_db["movies"].values():
            if ("parent_id" not in movie or not movie["parent_id"]) and movie.get("year") and movie["year"] != "Noma'lum":
                years_set.add(movie["year"])
        
        if not years_set:
            await message.answer("📂 Yillar ma'lumoti yo'q.")
            return
        
        rows = []
        temp = []
        for y in sorted(years_set, reverse=True):
            temp.append(InlineKeyboardButton(text=y, callback_data=f"list_year:{y}"))
            if len(temp) == 3:
                rows.append(temp)
                temp = []
        if temp:
            rows.append(temp)
        
        await message.answer(
            "📅 <b>Yilni tanlang:</b>",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
    except Exception as e:
        logger.error(f"Yillar ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.callback_query(F.data.startswith("list_year:"))
async def show_year_movies(callback: CallbackQuery):
    """Yil bo'yicha kinolarni ko'rsatish"""
    try:
        year = callback.data.split(":")[1]
        movie_db = load_movies()
        
        found = []
        for mid, movie in movie_db["movies"].items():
            if ("parent_id" not in movie or not movie["parent_id"]) and movie.get("year") == year:
                found.append((mid, movie["name"]))
        
        if not found:
            await callback.answer("Bu yilda kino yo'q")
            return
        
        rows = []
        for mid, name in found[:20]:
            rows.append([InlineKeyboardButton(
                text=f"{mid}. {name[:30]}",
                callback_data=f"get_m:{mid}"
            )])
        
        await callback.message.answer(
            f"📅 <b>{year}</b> yildagi kinolar:",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=rows)
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Yil kinolarida xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(F.text == "🆕 Yangilar")
async def handler_newest(message: Message):
    """Yangi kinolar"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        movie_db = load_movies()
        
        # Faqat asosiy kinolarni olish
        main_movies = []
        for mid, movie in movie_db["movies"].items():
            if "parent_id" not in movie or not movie["parent_id"]:
                main_movies.append((mid, movie))
        
        # Oxirgi qo'shilganlar bo'yicha saralash (ID bo'yicha)
        sorted_movies = sorted(main_movies, key=lambda x: int(x[0]), reverse=True)[:10]
        
        if not sorted_movies:
            await message.answer("📂 Kino bazasi bo'sh.")
            return
        
        text = "🆕 <b>Eng so'nggi 10 ta kino:</b>\n\n"
        rows = []
        
        for mid, movie in sorted_movies:
            parts = get_movie_parts(mid)
            part_count = len(parts)
            text += f"• {mid}. <b>{movie['name']}</b> ({part_count} qism)\n"
            rows.append([InlineKeyboardButton(
                text=f"{mid}. {movie['name'][:25]}",
                callback_data=f"get_m:{mid}"
            )])
        
        await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    except Exception as e:
        logger.error(f"Yangi kinolar ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "🔥 TOP")
async def handler_top(message: Message):
    """TOP kinolar"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        movie_db = load_movies()
        
        items = []
        for mid, movie in movie_db["movies"].items():
            if "parent_id" not in movie or not movie["parent_id"]:
                items.append((mid, movie, movie.get("views", 0)))
        
        items.sort(key=lambda x: x[2], reverse=True)
        top_10 = items[:10]
        
        if not top_10:
            await message.answer("📂 Hozircha statistika yo'q.")
            return
        
        text = "🔥 <b>TOP 10 eng ko'p ko'rilgan kinolar:</b>\n\n"
        rows = []
        
        for idx, (mid, movie, views) in enumerate(top_10, 1):
            parts = get_movie_parts(mid)
            part_count = len(parts)
            text += f"{idx}. <b>{movie['name']}</b> — 👁 {views} ({part_count} qism)\n"
            rows.append([InlineKeyboardButton(
                text=f"{idx}. {movie['name'][:20]}",
                callback_data=f"get_m:{mid}"
            )])
        
        await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    except Exception as e:
        logger.error(f"TOP ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "❤️ Sevimlilar")
async def handler_favorites(message: Message):
    """Sevimlilar"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        users = load_users()
        uid = str(message.from_user.id)
        favs = users.get(uid, {}).get("favorites", [])
        
        if not favs:
            await message.answer("❤️ Sevimlilar ro'yxati bo'sh.")
            return
        
        movie_db = load_movies()
        rows = []
        text = "❤️ <b>Sevimli kinolaringiz:</b>\n\n"
        
        for mid in favs[:20]:
            if mid in movie_db["movies"]:
                movie = movie_db["movies"][mid]
                
                # Qism ekanligini tekshirish
                if "parent_id" in movie and movie["parent_id"]:
                    main_movie = movie_db["movies"].get(movie["parent_id"])
                    if main_movie:
                        part_name = movie.get("part_name", f"{movie.get('part_number', '?')}-qism")
                        display_name = f"{main_movie['name']} - {part_name}"
                    else:
                        display_name = movie["name"]
                else:
                    display_name = movie["name"]
                
                text += f"• <b>{display_name}</b>\n"
                rows.append([InlineKeyboardButton(
                    text=f"▶️ {display_name[:30]}",
                    callback_data=f"get_m:{mid}"
                )])
        
        await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    except Exception as e:
        logger.error(f"Sevimlilar ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "🕘 Tarix")
async def handler_history(message: Message):
    """Tarix"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        users = load_users()
        uid = str(message.from_user.id)
        history = users.get(uid, {}).get("history", [])
        
        if not history:
            await message.answer("🕘 Tarix bo'sh.")
            return
        
        movie_db = load_movies()
        rows = []
        text = "🕘 <b>Oxirgi ko'rgan kinolaringiz:</b>\n\n"
        
        for mid in history[:20]:
            if mid in movie_db["movies"]:
                movie = movie_db["movies"][mid]
                
                # Qism ekanligini tekshirish
                if "parent_id" in movie and movie["parent_id"]:
                    main_movie = movie_db["movies"].get(movie["parent_id"])
                    if main_movie:
                        part_name = movie.get("part_name", f"{movie.get('part_number', '?')}-qism")
                        display_name = f"{main_movie['name']} - {part_name}"
                    else:
                        display_name = movie["name"]
                else:
                    display_name = movie["name"]
                
                text += f"• <b>{display_name}</b>\n"
                rows.append([InlineKeyboardButton(
                    text=f"▶️ {display_name[:30]}",
                    callback_data=f"get_m:{mid}"
                )])
        
        await message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
    except Exception as e:
        logger.error(f"Tarix ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "🎲 Tasodifiy")
async def handler_random(message: Message):
    """Tasodifiy kino"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        movie_db = load_movies()
        
        # Faqat asosiy kinolarni tanlash
        keys = []
        for k, v in movie_db["movies"].items():
            if "parent_id" not in v or not v["parent_id"]:
                keys.append(k)
        
        if not keys:
            await message.answer("📂 Baza bo'sh.")
            return
        
        random_id = random.choice(keys)
        await get_movie_logic(message, random_id)
    except Exception as e:
        logger.error(f"Tasodifiy kino tanlashda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text == "📊 Statistika")
async def handler_user_stats(message: Message):
    """Foydalanuvchi statistikasi"""
    need_request, need_public = await check_user_access(message.from_user.id)
    if need_request or need_public:
        return await prompt_access(message)
    
    try:
        users = load_users()
        uid = str(message.from_user.id)
        user_data = users.get(uid, {})
        
        history_count = len(user_data.get("history", []))
        fav_count = len(user_data.get("favorites", []))
        joined_date = user_data.get("joined_date", "Noma'lum")
        
        if joined_date != "Noma'lum":
            joined_date = datetime.fromisoformat(joined_date).strftime("%d.%m.%Y")
        
        text = (
            f"📊 <b>Sizning statistikangiz:</b>\n\n"
            f"👤 <b>ID:</b> <code>{message.from_user.id}</code>\n"
            f"📅 <b>Qo'shilgan:</b> {joined_date}\n"
            f"🕘 <b>Ko'rgan kinolar:</b> {history_count} ta\n"
            f"❤️ <b>Sevimlilar:</b> {fav_count} ta\n"
        )
        
        await message.answer(text)
    except Exception as e:
        logger.error(f"Foydalanuvchi statistikasida xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

# ================== KINO KO'RISH LOGIC ==================
async def get_movie_logic(message: Message, movie_id: str):
    """Kinoni ko'rsatish"""
    try:
        # A'zolikni tekshirish
        need_request, need_public = await check_user_access(message.from_user.id)
        if need_request or need_public:
            await prompt_access(message)
            return
        
        movie_db = load_movies()
        movie = movie_db["movies"].get(movie_id)
        
        if not movie:
            await message.answer("❌ Bunday kodli kino topilmadi.")
            return
        
        # Ko'rishlar sonini oshirish
        movie["views"] = movie.get("views", 0) + 1
        save_movies(movie_db)
        
        # Tarixga qo'shish
        update_user_history(message.from_user.id, movie_id)
        
        # Sevimlilar ro'yxatini tekshirish
        users = load_users()
        favs = users.get(str(message.from_user.id), {}).get("favorites", [])
        is_fav = movie_id in favs
        fav_text = "💔 O'chirish" if is_fav else "❤️ Saqlash"
        
        # Keyboard yaratish
        keyboard_buttons = []
        
        # Agar asosiy kino bo'lsa, qismlarni ko'rsatish
        if "parent_id" not in movie or not movie["parent_id"]:
            parts_kb = get_parts_keyboard(movie_id)
            if parts_kb:
                keyboard_buttons.extend(parts_kb.inline_keyboard)
        
        # Sevimlilar tugmasi
        keyboard_buttons.append([
            InlineKeyboardButton(text=fav_text, callback_data=f"toggle_fav:{movie_id}")
        ])
        
        # Xabarni o'chirish tugmasi
        keyboard_buttons.append([
            InlineKeyboardButton(text="🗑 Yopish", callback_data="delete_msg")
        ])
        
        kb = InlineKeyboardMarkup(inline_keyboard=keyboard_buttons)
        
        # Captionni tayyorlash
        caption = movie["caption"]
        
        # Qism ekanligini tekshirish va qo'shimcha ma'lumot qo'shish
        if "parent_id" in movie and movie["parent_id"]:
            main_movie = movie_db["movies"].get(movie["parent_id"])
            if main_movie:
                part_name = movie.get("part_name", f"{movie.get('part_number', '?')}-qism")
                caption = f"🎬 <b>{main_movie['name']}</b>\n🎞 <b>{part_name}</b>\n\n" + caption
        
        # Ko'rishlar sonini qo'shish
        if "👁" not in caption:
            caption += f"\n👁 <b>Ko'rishlar:</b> {movie['views']}"
        
        await message.answer_video(
            video=movie["file_id"],
            caption=caption,
            reply_markup=kb
        )
        
    except Exception as e:
        logger.error(f"Kino ko'rsatishda xatolik: {e}")
        await message.answer("❌ Xatolik yuz berdi")

@dp.message(F.text.regexp(r"^\d+$"))
async def handler_code_input(message: Message, state: FSMContext):
    """Kod orqali kino qidirish"""
    await state.clear()
    movie_id = message.text.strip()
    await get_movie_logic(message, movie_id)

@dp.callback_query(F.data.startswith("get_m:"))
async def callback_get_movie(callback: CallbackQuery):
    """Callback orqali kino ko'rsatish"""
    try:
        mid = callback.data.split(":")[1]
        await callback.message.delete()
        await get_movie_logic(callback.message, mid)
    except Exception as e:
        logger.error(f"Callback kino ko'rsatishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data.startswith("toggle_fav:"))
async def toggle_favorite_callback(callback: CallbackQuery):
    """Sevimlilarga qo'shish/o'chirish"""
    try:
        mid = callback.data.split(":")[1]
        is_fav = toggle_user_favorite(callback.from_user.id, mid)
        
        # Tugma matnini yangilash
        new_text = "💔 O'chirish" if is_fav else "❤️ Saqlash"
        
        kb = callback.message.reply_markup
        if kb and kb.inline_keyboard:
            # Sevimlilar tugmasini topish
            for i, row in enumerate(kb.inline_keyboard):
                for j, btn in enumerate(row):
                    if btn.callback_data and btn.callback_data.startswith("toggle_fav:"):
                        kb.inline_keyboard[i][j].text = new_text
                        break
            
            await callback.message.edit_reply_markup(reply_markup=kb)
        
        await callback.answer(
            "❤️ Sevimlilarga qo'shildi" if is_fav else "💔 Sevimlilardan o'chirildi",
            show_alert=False
        )
    except Exception as e:
        logger.error(f"Sevimlilar o'zgartirishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "delete_msg")
async def delete_message_callback(callback: CallbackQuery):
    """Xabarni o'chirish"""
    try:
        await callback.message.delete()
        await callback.answer()
    except Exception as e:
        logger.error(f"Xabar o'chirishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== XABAR YUBORISH ==================
@dp.callback_query(F.data == "broadcast")
async def broadcast_start(callback: CallbackQuery, state: FSMContext):
    """Xabar yuborishni boshlash"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        await state.set_state(AdminState.waiting_broadcast)
        await callback.message.answer(
            "📨 <b>Xabar yuborish</b>\n\n"
            "Yubormoqchi bo'lgan xabaringizni yozing yoki media fayl yuboring:",
            reply_markup=cancel_kb()
        )
        await callback.answer()
    except Exception as e:
        logger.error(f"Xabar yuborishni boshlashda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.message(AdminState.waiting_broadcast)
async def broadcast_receive(message: Message, state: FSMContext):
    """Xabarni qabul qilish"""
    try:
        # Xabar ma'lumotlarini saqlash
        broadcast_data = {
            "type": "text",
            "content": message.text,
            "entities": message.entities
        }
        
        if message.video:
            broadcast_data = {
                "type": "video",
                "file_id": message.video.file_id,
                "caption": message.caption,
                "caption_entities": message.caption_entities
            }
        elif message.photo:
            broadcast_data = {
                "type": "photo",
                "file_id": message.photo[-1].file_id,
                "caption": message.caption,
                "caption_entities": message.caption_entities
            }
        elif message.document:
            broadcast_data = {
                "type": "document",
                "file_id": message.document.file_id,
                "caption": message.caption,
                "caption_entities": message.caption_entities
            }
        
        await state.update_data(broadcast=broadcast_data)
        await state.set_state(AdminState.waiting_broadcast_confirm)
        
        # Tasdiqlash
        users = load_users()
        total_users = len(users)
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Yuborish", callback_data="broadcast_confirm")],
            [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="admin_cancel")]
        ])
        
        await message.answer(
            f"📨 <b>Xabar tayyor!</b>\n"
            f"👥 Qabul qiluvchilar: {total_users} ta foydalanuvchi\n\n"
            f"Yuborishni tasdiqlaysizmi?",
            reply_markup=kb
        )
    except Exception as e:
        logger.error(f"Xabar qabul qilishda xatolik: {e}")
        await message.answer(f"❌ Xatolik: {e}", reply_markup=cancel_kb())

@dp.callback_query(F.data == "broadcast_confirm")
async def broadcast_confirm(callback: CallbackQuery, state: FSMContext):
    """Xabarni yuborish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = await state.get_data()
        broadcast_data = data.get("broadcast")
        
        if not broadcast_data:
            await callback.answer("❌ Xabar topilmadi", show_alert=True)
            await state.clear()
            return
        
        users = load_users()
        total_users = len(users)
        
        await callback.message.edit_text(
            f"📨 <b>Xabar yuborilmoqda...</b>\n"
            f"0/{total_users}",
            reply_markup=None
        )
        
        success = 0
        failed = 0
        
        for uid in users.keys():
            try:
                if broadcast_data["type"] == "text":
                    await bot.send_message(
                        int(uid),
                        broadcast_data["content"],
                        entities=broadcast_data.get("entities")
                    )
                elif broadcast_data["type"] == "video":
                    await bot.send_video(
                        int(uid),
                        broadcast_data["file_id"],
                        caption=broadcast_data.get("caption"),
                        caption_entities=broadcast_data.get("caption_entities")
                    )
                elif broadcast_data["type"] == "photo":
                    await bot.send_photo(
                        int(uid),
                        broadcast_data["file_id"],
                        caption=broadcast_data.get("caption"),
                        caption_entities=broadcast_data.get("caption_entities")
                    )
                elif broadcast_data["type"] == "document":
                    await bot.send_document(
                        int(uid),
                        broadcast_data["file_id"],
                        caption=broadcast_data.get("caption"),
                        caption_entities=broadcast_data.get("caption_entities")
                    )
                
                success += 1
                
                # Har 10 ta xabardan keyin statistikani yangilash
                if (success + failed) % 10 == 0:
                    await callback.message.edit_text(
                        f"📨 <b>Xabar yuborilmoqda...</b>\n"
                        f"✅ {success}/{total_users}\n"
                        f"❌ {failed}",
                        reply_markup=None
                    )
                    
            except Exception as e:
                failed += 1
                logger.error(f"Xabar yuborishda xatolik (UID: {uid}): {e}")
            
            # Rate limiting
            await asyncio.sleep(0.05)
        
        await state.clear()
        
        await callback.message.edit_text(
            f"📨 <b>Xabar yuborish yakunlandi!</b>\n\n"
            f"✅ Muvaffaqiyatli: {success}\n"
            f"❌ Muvaffaqiyatsiz: {failed}\n"
            f"👥 Jami: {total_users}",
            reply_markup=admin_panel_kb()
        )
        
    except Exception as e:
        logger.error(f"Xabar yuborishda xatolik: {e}")
        await callback.message.edit_text(
            f"❌ Xatolik: {e}",
            reply_markup=admin_panel_kb()
        )

# ================== SOZLAMALAR ==================
@dp.callback_query(F.data == "settings")
async def show_settings(callback: CallbackQuery):
    """Sozlamalarni ko'rsatish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = load_data()
        settings = data.get("settings", default_data()["settings"])
        
        maintenance_status = "✅ Yoqilgan" if settings.get("maintenance_mode") else "❌ O'chirilgan"
        max_results = settings.get("max_results", 20)
        comments_status = "✅ Yoqilgan" if settings.get("allow_comments") else "❌ O'chirilgan"
        
        text = (
            f"⚙️ <b>Bot sozlamalari</b>\n\n"
            f"🔧 <b>Texnik ishlar:</b> {maintenance_status}\n"
            f"📊 <b>Maksimal natijalar:</b> {max_results}\n"
            f"💬 <b>Izohlar:</b> {comments_status}\n"
        )
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="🔄 Texnik ishlarni o'zgartirish",
                callback_data="toggle_maintenance"
            )],
            [InlineKeyboardButton(
                text="📊 Natijalar sonini o'zgartirish",
                callback_data="change_max_results"
            )],
            [InlineKeyboardButton(
                text="💬 Izohlarni o'zgartirish",
                callback_data="toggle_comments"
            )],
            [InlineKeyboardButton(text="🔙 Orqaga", callback_data="back")]
        ])
        
        await callback.message.edit_text(text, reply_markup=kb)
    except Exception as e:
        logger.error(f"Sozlamalar ko'rsatishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

@dp.callback_query(F.data == "toggle_maintenance")
async def toggle_maintenance(callback: CallbackQuery):
    """Texnik ish rejimini o'zgartirish"""
    if callback.from_user.id != ADMIN_ID:
        return await callback.answer("🚫", show_alert=True)
    
    try:
        data = load_data()
        if "settings" not in data:
            data["settings"] = default_data()["settings"]
        
        data["settings"]["maintenance_mode"] = not data["settings"].get("maintenance_mode", False)
        
        if not save_data(data):
            await callback.answer("❌ Ma'lumotlarni saqlashda xatolik", show_alert=True)
            return
        
        await callback.answer("✅ O'zgartirildi", show_alert=True)
        await show_settings(callback)
    except Exception as e:
        logger.error(f"Texnik ish rejimini o'zgartirishda xatolik: {e}")
        await callback.answer("❌ Xatolik yuz berdi", show_alert=True)

# ================== CHAT JOIN REQUEST ==================
@dp.chat_join_request()
async def handle_chat_join_request(event: ChatJoinRequest):
    """Kanalga qo'shilish so'rovini boshqarish"""
    try:
        data = load_data()
        cid = str(event.chat.id)
        
        # Yopiq kanallar ro'yxatida borligini tekshirish
        allowed = {str(ch["chat_id"]) for ch in data["request_gates"]}
        
        if cid not in allowed:
            return
        
        users = data["verified_users"].setdefault(cid, [])
        if event.from_user.id not in users:
            users.append(event.from_user.id)
            save_data(data)
            
        # Avtomatik tasdiqlash
        await event.approve()
        logger.info(f"Foydalanuvchi {event.from_user.id} kanalga qo'shildi: {event.chat.id}")
        
    except Exception as e:
        logger.error(f"Chat join requestda xatolik: {e}")

# ================== NOOP HANDLER ==================
@dp.callback_query(F.data == "noop")
async def noop_handler(callback: CallbackQuery):
    """Hech narsa qilmaydigan handler"""
    await callback.answer()

# ================== ERROR HANDLER ==================
@dp.errors()
async def errors_handler(event: types.ErrorEvent):
    """Global xatolik handleri"""
    logger.error(f"Xatolik yuz berdi: {event.exception}", exc_info=True)
    
    try:
        if event.update.message:
            await event.update.message.answer(
                "❌ Texnik xatolik yuz berdi. Administratorga xabar berildi."
            )
    except:
        pass

# ================== MAIN ==================
async def main():
    """Asosiy funksiya"""
    try:
        logger.info("🚀 Bot ishga tushmoqda...")
        
        # Bot ma'lumotlarini tekshirish
        bot_info = await bot.get_me()
        logger.info(f"🤖 Bot: @{bot_info.username} (ID: {bot_info.id})")
        
        # Admin mavjudligini tekshirish
        try:
            admin_info = await bot.get_chat(ADMIN_ID)
            logger.info(f"👑 Admin: {admin_info.first_name} (ID: {ADMIN_ID})")
        except:
            logger.warning("⚠️ Admin ID noto'g'ri yoki bot admin bilan chat boshlamagan")
        
        # Papkalarni tekshirish
        os.makedirs(BACKUP_DIR, exist_ok=True)
        
        # Ma'lumotlarni tekshirish
        load_data()
        load_movies()
        load_users()
        
        logger.info("✅ Bot muvaffaqiyatli ishga tushdi!")
        
        await dp.start_polling(bot)
        
    except Exception as e:
        logger.critical(f"Bot ishga tushishda xatolik: {e}", exc_info=True)
        raise

if __name__ == "__main__":
    asyncio.run(main())
