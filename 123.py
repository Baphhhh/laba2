import logging
import asyncio
import time
import random
from typing import Dict, List
from collections import defaultdict

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
import requests

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_TOKEN = ""
OPENROUTER_API_KEY = ""
OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"
MODEL = "google/gemini-2.0-flash-exp:free"

bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

CONTEXTS: Dict[int, List[Dict[str, str]]] = {}
MAX_CONTEXT_MESSAGES = 10
USER_LAST_REQUEST: Dict[int, float] = defaultdict(float)
MIN_REQUEST_INTERVAL = 5  # секунд


def split_text(text: str, max_len: int = 4000):
    if not text:
        return [""]
    parts = []
    while len(text) > max_len:
        idx = text.rfind("\n", 0, max_len)
        if idx == -1:
            idx = text.rfind(" ", 0, max_len)
        if idx == -1:
            idx = max_len
        parts.append(text[:idx].strip())
        text = text[idx:].strip()
    if text:
        parts.append(text)
    return parts


def call_llm_sync(messages: List[Dict[str, str]]) -> str:
    try:
        # Задержка для избежания rate limiting
        time.sleep(random.uniform(2, 4))

        headers = {
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://t.me/your_bot",
            "X-Title": "Telegram AI Bot"
        }

        payload = {
            "model": MODEL,
            "messages": messages,
            "max_tokens": 800,
            "temperature": 0.7,
        }

        response = requests.post(OPENROUTER_API_URL, json=payload, headers=headers, timeout=60)

        if response.status_code == 429:
            return "Лее подожди да, я бесплатная модель, сразу ничего не будет."

        response.raise_for_status()

        result = response.json()
        return result["choices"][0]["message"]["content"].strip()

    except requests.exceptions.RequestException as e:
        logger.error(f"API error: {e}")
        return "🔧 Временные проблемы с сервисом. Попробуйте через пару минут."
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return f"❌ Произошла ошибка: {str(e)}"


@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "Привет! Я Будаед\n\n"
        "Отправь мне сообщение — я постараюсь помочь!\n\n"
        "Команды:\n"
        "/start - приветствие\n"
        "/help - помощь\n"
        "/reset - очистить контекст\n\n"
        "Из-за ограничений API, пожалуйста, делай паузу 5+ секунд между запросами."
    )
    await message.answer(text)


@dp.message(Command("help"))
async def cmd_help(message: Message):
    help_text = (
        "Как пользоваться ботом:\n\n"
        "• Просто напишите сообщение - получишь ответ\n"
        "• Используйте /reset чтобы очистить историю диалога\n"
        "• Делай паузу 5+ секунд между запросами\n"
        "• Будаед помнит последние 10 сообщений в контексте"
    )
    await message.answer(help_text)


@dp.message(Command("reset"))
async def cmd_reset(message: Message):
    CONTEXTS.pop(message.chat.id, None)
    await message.answer("✅ Контекст диалога очищен.")


@dp.message(F.text)
async def handle_text(message: Message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    current_time = time.time()

    # Rate limiting
    last_request_time = USER_LAST_REQUEST.get(user_id, 0)
    time_since_last = current_time - last_request_time

    if time_since_last < MIN_REQUEST_INTERVAL:
        wait_time = MIN_REQUEST_INTERVAL - time_since_last
        await message.answer(f"⏳ Пожалуйста, подождите {wait_time:.1f} секунд перед следующим запросом.")
        return

    USER_LAST_REQUEST[user_id] = current_time

    user_text = message.text.strip()

    if chat_id not in CONTEXTS:
        CONTEXTS[chat_id] = []

    CONTEXTS[chat_id].append({"role": "user", "content": user_text})

    if len(CONTEXTS[chat_id]) > MAX_CONTEXT_MESSAGES:
        CONTEXTS[chat_id] = CONTEXTS[chat_id][-MAX_CONTEXT_MESSAGES:]

    try:
        await bot.send_chat_action(chat_id, "typing")
    except Exception:
        pass

    system_prompt = {"role": "system", "content": "Ты — полезный ассистент в Telegram-боте. Отвечай кратко и по делу."}
    messages = [system_prompt] + CONTEXTS[chat_id]

    loop = asyncio.get_running_loop()
    llm_response = await loop.run_in_executor(None, call_llm_sync, messages)

    CONTEXTS[chat_id].append({"role": "assistant", "content": llm_response})

    for chunk in split_text(llm_response, 4000):
        await message.answer(chunk)


async def main():
    logger.info("Starting bot...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Bot stopped")
    finally:
        try:
            asyncio.run(bot.session.close())
        except Exception:
            pass