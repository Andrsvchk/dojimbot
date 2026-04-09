# ДожимBot

Простой Telegram-бот на aiogram 3 с шаблонами продаж и оплатой через Telegram Stars.

## Что умеет
- Меню с категориями продаж
- Бесплатный и платный доступ
- Оплата через Telegram Stars
- SQLite для хранения пользователей и платежей

## Быстрый запуск
1. Создай бота через @BotFather и получи токен.
2. Установи Python 3.11+.
3. Установи зависимости:
   ```bash
   pip install -r requirements.txt
   ```
4. Экспортируй переменные окружения:
   ```bash
   export BOT_TOKEN='твой_токен'
   export SUPPORT_USERNAME='твой_username_без_@'
   export PRICE_STARS='250'
   ```
5. Запусти бота:
   ```bash
   python bot.py
   ```

## Файлы
- `bot.py` — основной код
- `templates.json` — шаблоны сообщений
- `dozhim.db` — создастся автоматически

## Важно
Для цифровых товаров внутри Telegram используется валюта `XTR` и Telegram Stars.
