import asyncio
import json
import logging
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Bot, Dispatcher, F
from aiogram.enums import ParseMode
from aiogram.filters import Command
from aiogram.types import (
    LabeledPrice,
    Message,
    PreCheckoutQuery,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
    BotCommand,
)
from aiogram.client.default import DefaultBotProperties

BOT_TOKEN = os.getenv("BOT_TOKEN", "PUT_YOUR_BOT_TOKEN_HERE")
DB_PATH = os.getenv("DB_PATH", "dozhim.db")
TEMPLATES_PATH = os.getenv("TEMPLATES_PATH", "templates_100.json")
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "liverpool4ik")
PRICE_STARS = int(os.getenv("PRICE_STARS", "250"))
PAYLOAD_FULL = "full_access_30d"

logging.basicConfig(level=logging.INFO)

bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()


def load_templates():
    with open(TEMPLATES_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def db():
    return sqlite3.connect(DB_PATH)


def init_db():
    con = db()
    cur = con.cursor()
    cur.execute(
        '''CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER UNIQUE NOT NULL,
            username TEXT,
            is_paid INTEGER DEFAULT 0,
            paid_until TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )'''
    )
    cur.execute(
        '''CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_id INTEGER NOT NULL,
            charge_id TEXT,
            amount INTEGER,
            currency TEXT,
            payload TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )'''
    )
    con.commit()
    con.close()


def ensure_user(telegram_id: int, username: Optional[str]):
    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT OR IGNORE INTO users (telegram_id, username) VALUES (?, ?)",
        (telegram_id, username or "")
    )
    cur.execute(
        "UPDATE users SET username = ? WHERE telegram_id = ?",
        (username or "", telegram_id)
    )
    con.commit()
    con.close()


def is_paid_user(telegram_id: int) -> bool:
    con = db()
    cur = con.cursor()
    cur.execute("SELECT is_paid, paid_until FROM users WHERE telegram_id = ?", (telegram_id,))
    row = cur.fetchone()
    con.close()
    if not row:
        return False
    is_paid, paid_until = row
    if not is_paid or not paid_until:
        return False
    try:
        return datetime.fromisoformat(paid_until) > datetime.utcnow()
    except Exception:
        return False


def activate_subscription(telegram_id: int, days: int = 30):
    paid_until = (datetime.utcnow() + timedelta(days=days)).isoformat()
    con = db()
    cur = con.cursor()
    cur.execute(
        "UPDATE users SET is_paid = 1, paid_until = ? WHERE telegram_id = ?",
        (paid_until, telegram_id)
    )
    con.commit()
    con.close()


def save_payment(telegram_id: int, charge_id: str, amount: int, currency: str, payload: str):
    con = db()
    cur = con.cursor()
    cur.execute(
        "INSERT INTO payments (telegram_id, charge_id, amount, currency, payload) VALUES (?, ?, ?, ?, ?)",
        (telegram_id, charge_id, amount, currency, payload)
    )
    con.commit()
    con.close()


def main_menu():
    data = load_templates()
    rows = []
    emoji_map = {
        "expensive": "💸",
        "ghosted": "👻",
        "payment_reminder": "💳",
        "discount": "🏷",
        "thinking": "🤔"
    }
    for c in data["categories"]:
        emoji = emoji_map.get(c["id"], "📌")
        rows.append([InlineKeyboardButton(text=f"{emoji} {c['title']}", callback_data=f"cat:{c['id']}")])
    rows.append([InlineKeyboardButton(text="⭐ Полный доступ", callback_data="buy:full")])
    rows.append([InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def support_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="menu")]
    ])


def situations_menu(cat_id: str):
    data = load_templates()
    category = next((c for c in data["categories"] if c["id"] == cat_id), None)
    rows = []
    if category:
        for s in category.get("situations", []):
            rows.append([InlineKeyboardButton(text=s["title"], callback_data=f"sit:{cat_id}:{s['id']}")])
    rows.append([InlineKeyboardButton(text="⬅️ Назад в меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def tone_menu(cat_id: str, situation_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Мягко", callback_data=f"tone:{cat_id}:{situation_id}:soft")],
        [InlineKeyboardButton(text="Уверенно", callback_data=f"tone:{cat_id}:{situation_id}:confident")],
        [InlineKeyboardButton(text="Коротко", callback_data=f"tone:{cat_id}:{situation_id}:short")],
        [InlineKeyboardButton(text="⭐ Открыть полный доступ", callback_data="buy:full")],
        [InlineKeyboardButton(text="⬅️ Назад к нишам", callback_data=f"cat:{cat_id}")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="menu")],
    ])


def result_menu(cat_id: str, situation_id: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Мягко", callback_data=f"tone:{cat_id}:{situation_id}:soft")],
        [InlineKeyboardButton(text="Уверенно", callback_data=f"tone:{cat_id}:{situation_id}:confident")],
        [InlineKeyboardButton(text="Коротко", callback_data=f"tone:{cat_id}:{situation_id}:short")],
        [InlineKeyboardButton(text="⭐ Купить полный доступ", callback_data="buy:full")],
        [InlineKeyboardButton(text="⬅️ Назад к тонам", callback_data=f"sit:{cat_id}:{situation_id}")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="menu")],
    ])


@dp.message(Command("start"))
async def start_handler(message: Message):
    ensure_user(message.from_user.id, message.from_user.username)
    text = (
        "<b>Привет! Я ДожимBot.</b>\n\n"
        "Помогаю быстро отвечать клиентам в продажах: когда говорят «дорого», пропадают, тянут с оплатой или просят скидку.\n\n"
        "Сначала выбери ситуацию, потом нишу, потом стиль ответа — и получишь готовый текст, который можно сразу отправить клиенту."
    )
    await message.answer(text, reply_markup=main_menu())


@dp.message(Command("menu"))
async def menu_handler(message: Message):
    await message.answer("Главное меню:", reply_markup=main_menu())


@dp.message(Command("support"))
async def support_handler(message: Message):
    await message.answer(f"Поддержка: @{SUPPORT_USERNAME}\nОтвечаем по вопросам работы бота, доступа и шаблонов. "
                         f"Обычно отвечаем в течение 24 часов.", reply_markup=support_menu())


@dp.message(Command("paysupport"))
async def paysupport_handler(message: Message):
    await message.answer(f"Поддержка по оплате: @{SUPPORT_USERNAME}\nЕсли у вас вопрос по оплате, напишите дату покупки и кратко опишите проблему. "
                         f"Обычно отвечаем в течение 24 часов.", reply_markup=support_menu())


@dp.message(Command("terms"))
async def terms_handler(message: Message):
    await message.answer(
        "1. Вы получаете цифровой доступ к базе шаблонов внутри Telegram-бота.\n"
        "2. Доступ открывается после успешной оплаты.\n"
        "3. По вопросам оплаты используйте /paysupport.\n"
        "4. Контент предназначен для личного использования.",
        reply_markup=support_menu()
    )


@dp.callback_query(F.data == "menu")
async def callback_menu(callback: CallbackQuery):
    await callback.message.edit_text("Главное меню:", reply_markup=main_menu())
    await callback.answer()


@dp.callback_query(F.data == "support")
async def callback_support(callback: CallbackQuery):
    await callback.message.edit_text(
        f"Поддержка: @{SUPPORT_USERNAME}\nОтвечаем по вопросам работы бота, доступа и шаблонов. Обычно отвечаем в течение 24 часов.",
        reply_markup=support_menu()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("cat:"))
async def category_handler(callback: CallbackQuery):
    cat_id = callback.data.split(":", 1)[1]
    data = load_templates()
    category = next((c for c in data["categories"] if c["id"] == cat_id), None)
    if not category:
        await callback.answer("Категория не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        f"<b>{category['title']}</b>\nВыбери нишу:",
        reply_markup=situations_menu(cat_id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("sit:"))
async def situation_handler(callback: CallbackQuery):
    _, cat_id, situation_id = callback.data.split(":")
    data = load_templates()
    category = next((c for c in data["categories"] if c["id"] == cat_id), None)
    if not category:
        await callback.answer("Категория не найдена", show_alert=True)
        return
    situation = next((s for s in category.get("situations", []) if s["id"] == situation_id), None)
    if not situation:
        await callback.answer("Ниша не найдена", show_alert=True)
        return
    await callback.message.edit_text(
        f"<b>{category['title']} → {situation['title']}</b>\nВыбери стиль ответа:",
        reply_markup=tone_menu(cat_id, situation_id)
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("tone:"))
async def tone_handler(callback: CallbackQuery):
    _, cat_id, situation_id, tone = callback.data.split(":")
    data = load_templates()
    category = next((c for c in data["categories"] if c["id"] == cat_id), None)
    if not category:
        await callback.answer("Категория не найдена", show_alert=True)
        return
    situation = next((s for s in category.get("situations", []) if s["id"] == situation_id), None)
    if not situation:
        await callback.answer("Ниша не найдена", show_alert=True)
        return
    items = [i for i in situation["items"] if i["tone"] == tone]
    if not items:
        await callback.answer("Шаблоны не найдены", show_alert=True)
        return

    paid = is_paid_user(callback.from_user.id)
    shown_items = items if paid else items[:1]
    tone_map = {"soft": "Мягко", "confident": "Уверенно", "short": "Коротко"}
    text = f"<b>{category['title']} → {situation['title']} → {tone_map.get(tone, tone)}</b>\n\n"
    text += "\n\n".join([f"{idx+1}. {item['text']}" for idx, item in enumerate(shown_items)])
    if not paid:
        text += "\n\n🔒 Полный доступ открывает все шаблоны по этой нише и всем категориям."

    await callback.message.edit_text(text, reply_markup=result_menu(cat_id, situation_id))
    await callback.answer()


@dp.callback_query(F.data == "buy:full")
async def buy_full_handler(callback: CallbackQuery):
    prices = [LabeledPrice(label="Полный доступ на 30 дней", amount=PRICE_STARS)]
    await bot.send_invoice(
        chat_id=callback.from_user.id,
        title="ДожимBot — полный доступ",
        description="Все категории, все ниши, все шаблоны, доступ на 30 дней.",
        payload=PAYLOAD_FULL,
        currency="XTR",
        prices=prices,
        provider_token="",
    )
    await callback.answer()


@dp.pre_checkout_query()
async def pre_checkout_handler(pre_checkout_query: PreCheckoutQuery):
    await bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)


@dp.message(F.successful_payment)
async def successful_payment_handler(message: Message):
    payment = message.successful_payment
    if payment.invoice_payload == PAYLOAD_FULL:
        activate_subscription(message.from_user.id, days=30)
        save_payment(
            telegram_id=message.from_user.id,
            charge_id=payment.telegram_payment_charge_id,
            amount=payment.total_amount,
            currency=payment.currency,
            payload=payment.invoice_payload,
        )
        await message.answer(
            "✅ Оплата прошла успешно!\n\n"
            "Полный доступ открыт на 30 дней. Теперь вам доступны все шаблоны по всем нишам.",
            reply_markup=main_menu()
        )


async def set_commands():
    await bot.set_my_commands([
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="menu", description="Открыть меню"),
        BotCommand(command="terms", description="Условия использования"),
        BotCommand(command="support", description="Поддержка"),
        BotCommand(command="paysupport", description="Поддержка по оплате"),
    ])


async def main():
    if BOT_TOKEN == "PUT_YOUR_BOT_TOKEN_HERE":
        raise RuntimeError("Укажи BOT_TOKEN через переменную окружения")
    init_db()
    await set_commands()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
