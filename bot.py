import os
import uuid
import logging
from pathlib import Path
from tempfile import gettempdir
from dotenv import load_dotenv
import edge_tts

from telegram import Update, InlineKeyboardMarkup, InlineKeyboardButton
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
DEFAULT_VOICE = os.getenv("DEFAULT_VOICE", "en-US-AriaNeural")
DEFAULT_RATE = os.getenv("DEFAULT_RATE", "+0%")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

VOICE_PRESETS = {
    "en_female": ("English Female", "en-US-AriaNeural"),
    "en_male": ("English Male", "en-US-GuyNeural"),
    "km_female": ("Khmer Female", "km-KH-SreymomNeural"),
    "km_male": ("Khmer Male", "km-KH-PisethNeural"),
}

RATE_PRESETS = {
    "slow": "-20%",
    "normal": "+0%",
    "fast": "+20%",
}


def get_settings(context):
    if "tts" not in context.user_data:
        context.user_data["tts"] = {
            "voice": DEFAULT_VOICE,
            "rate": DEFAULT_RATE
        }
    return context.user_data["tts"]


def split_text(text, max_len=3000):
    text = text.strip()
    if not text:
        return []

    if len(text) <= max_len:
        return [text]

    parts = []
    while len(text) > max_len:
        parts.append(text[:max_len])
        text = text[max_len:]

    if text:
        parts.append(text)

    return parts


def keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("🇺🇸 Female", callback_data="voice:en_female"),
            InlineKeyboardButton("🇺🇸 Male", callback_data="voice:en_male")
        ],
        [
            InlineKeyboardButton("🇰🇭 Female", callback_data="voice:km_female"),
            InlineKeyboardButton("🇰🇭 Male", callback_data="voice:km_male")
        ],
        [
            InlineKeyboardButton("Slow", callback_data="rate:slow"),
            InlineKeyboardButton("Normal", callback_data="rate:normal"),
            InlineKeyboardButton("Fast", callback_data="rate:fast")
        ]
    ])


async def generate(text, voice, rate):
    name = f"tts_{uuid.uuid4().hex}.mp3"
    path = str(Path(gettempdir()) / name)
    tts = edge_tts.Communicate(text=text, voice=voice, rate=rate)
    await tts.save(path)
    return path


async def send_voice(update, context, text):
    settings = get_settings(context)
    voice = settings["voice"]
    rate = settings["rate"]

    parts = split_text(text)
    if not parts:
        await update.message.reply_text("Please send some text.")
        return

    for i, part in enumerate(parts, start=1):
        file_path = await generate(part, voice, rate)

        try:
            with open(file_path, "rb") as f:
                await update.message.reply_audio(
                    audio=f,
                    filename=f"voice_part_{i}.mp3" if len(parts) > 1 else "voice.mp3",
                    title="TextToVoiceBOT by Chong.",
                    # caption="🎵 TextToVoice by Chong."
                )
        finally:
            if os.path.exists(file_path):
                os.remove(file_path)


async def start(update, context):
    await update.message.reply_text(
        "Send text and I convert it to MP3",
        reply_markup=keyboard()
    )


async def settings(update, context):
    s = get_settings(context)
    await update.message.reply_text(
        f"Voice settings\n\nVoice: {s['voice']}\nSpeed: {s['rate']}",
        reply_markup=keyboard()
    )


async def voice_cmd(update, context):
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Usage: /voice hello world")
        return

    await send_voice(update, context, text)


async def text_handler(update, context):
    text = (update.message.text or "").strip()
    await send_voice(update, context, text)


async def button(update, context):
    q = update.callback_query
    await q.answer()
    s = get_settings(context)

    if q.data.startswith("voice:"):
        k = q.data.split(":")[1]
        s["voice"] = VOICE_PRESETS[k][1]

    if q.data.startswith("rate:"):
        k = q.data.split(":")[1]
        s["rate"] = RATE_PRESETS[k]

    await q.edit_message_text(
        f"Updated settings\n\nVoice: {s['voice']}\nSpeed: {s['rate']}",
        reply_markup=keyboard()
    )


def main():
    if not BOT_TOKEN:
        raise ValueError("BOT_TOKEN not found in .env")

    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("settings", settings))
    app.add_handler(CommandHandler("voice", voice_cmd))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("Bot running...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()