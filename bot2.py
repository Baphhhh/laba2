#Бот Будаед
import logging
import asyncio
from typing import Dict, List

from aiogram import Bot, Dispatcher, F
from aiogram.types import Message
from aiogram.filters import Command
import openai

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Вставил ключи
TELEGRAM_TOKEN = "SEKRETIK"
OPENAI_API_KEY = "SEKRETIK"
OPENAI_API_BASE = "https://api.openrouter.ai/v1"  # если используете OpenRouter
MODEL = "gpt-4o-mini"


bot = Bot(token=TELEGRAM_TOKEN)
dp = Dispatcher()

CONTEXTS: Dict[int, List[Dict[str, str]]] = {}
MAX_CONTEXT_MESSAGES = 10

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
        openai.api_key = OPENAI_API_KEY
        openai.api_base = OPENAI_API_BASE
        response = openai.chat.completions.create(
            model=MODEL,
            messages=messages,
            max_tokens=800,
            temperature=0.7,
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.exception("Ошибка при вызове Будаеда: %s", e)
        return f"Произошла ошибка при обращении к Будаеда: {e}"

@dp.message(Command("start"))
async def cmd_start(message: Message):
    text = (
        "Привет! Я Будаед .\n"
        "Отправь мне текст — я верну ответ от Будаеда.\n"
        "Команды:\n/start — приветствие\n/help — помощь\n/reset — очистить контекст"
    )
    await message.answer(text)

@dp.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer("Отправь сообщение — получишь ответ от Будаеда. Используй /reset для очистки истории.")

@dp.message(Command("reset"))
async def cmd_reset(message: Message):
    CONTEXTS.pop(message.chat.id, None)
    await message.answer("Контекст диалога очищен.")

@dp.message(F.text)
async def handle_text(message: Message):
    chat_id = message.chat.id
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

    system_prompt = {"role": "system", "content": "Ты — полезный ассистент в Telegram-боте."}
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
    finally:
        try:
            asyncio.run(bot.session.close())
        except Exception:
            pass