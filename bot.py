import os
import asyncio
import logging
from threading import Thread
from flask import Flask
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
import yt_dlp
import static_ffmpeg
from shazamio import Shazam

static_ffmpeg.add_paths()
logging.basicConfig(level=logging.INFO)
TOKEN = os.environ.get("BOT_TOKEN")

app = Flask(__name__)

@app.route('/')
def home():
    return "Bot ishlayapti!"

def run_flask():
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 Salom! Menga Instagram, TikTok yoki YouTube video ssilkasini (yoki tayyor video/ovoz) yuboring.\n"
        "Men videoni yuklab, ichidagi to‘liq qo‘shiqni topib beraman! 🎵"
    )

async def process_media(update: Update, context: ContextTypes.DEFAULT_TYPE, video_path: str):
    status_msg = await update.message.reply_text("🔍 Qo‘shiq aniqlanmoqda (Shazam)...")
    shazam = Shazam()
    try:
        out = await shazam.recognize(video_path)
        track = out.get("track")
        if track:
            title = track.get("title", "")
            subtitle = track.get("subtitle", "")
            full_name = f"{subtitle} - {title}"
            await status_msg.edit_text(f"🎵 Topildi: **{full_name}**\n⏳ To‘liq qo‘shiq yuklanmoqda...", parse_mode="Markdown")

            audio_file = f"song_{update.message.message_id}.mp3"
            ydl_opts = {
                'format': 'bestaudio/best',
                'outtmpl': f"song_{update.message.message_id}.%(ext)s",
                'noplaylist': True,
                'quiet': True,
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                ydl.download([f"ytsearch1:{full_name} audio"])

            if os.path.exists(audio_file):
                with open(audio_file, 'rb') as audio:
                    await update.message.reply_audio(audio=audio, title=title, performer=subtitle)
                os.remove(audio_file)
                await status_msg.delete()
            else:
                await status_msg.edit_text(f"🎵 Qo‘shiq nomi: **{full_name}**\n(Lekin YouTube'dan yuklashda xatolik bo‘ldi)", parse_mode="Markdown")
        else:
            await status_msg.edit_text("😔 Kechirasiz, Shazam bu videodagi qo‘shiqni taniy olmadi.")
    except Exception as e:
        logging.error(f"Shazam xatosi: {e}")
        await status_msg.edit_text("⚠️ Qo‘shiqni aniqlashda xatolik yuz berdi.")

async def handle_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if not url.startswith("http"):
        await update.message.reply_text("Iltimos, Instagram yoki TikTok video ssilkasini yuboring.")
        return

    msg = await update.message.reply_text("⏳ Video yuklanmoqda...")
    video_file = f"vid_{update.message.message_id}.mp4"
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'outtmpl': video_file,
        'quiet': True,
        'max_filesize': 45 * 1024 * 1024,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])

        if os.path.exists(video_file):
            with open(video_file, 'rb') as vid:
                await update.message.reply_video(video=vid, caption="✅ Video yuklandi!")
            await msg.delete()
            await process_media(update, context, video_file)
            os.remove(video_file)
        else:
            await msg.edit_text("❌ Videoni yuklab bo‘lmadi (havola yopiq yoki hajmi juda katta).")
    except Exception as e:
        logging.error(f"Yuklash xatosi: {e}")
        await msg.edit_text("❌ Xatolik yuz berdi. Boshqa ssilka yuborib ko‘ring.")
        if os.path.exists(video_file):
            os.remove(video_file)

async def handle_file(update: Update, context: ContextTypes.DEFAULT_TYPE):
    file_obj = update.message.video or update.message.voice or update.message.audio or update.message.video_note
    if not file_obj:
        return
    msg = await update.message.reply_text("⏳ Fayl qabul qilindi...")
    tg_file = await file_obj.get_file()
    file_path = f"media_{update.message.message_id}.mp4"
    await tg_file.download_to_drive(file_path)
    await msg.delete()
    await process_media(update, context, file_path)
    if os.path.exists(file_path):
        os.remove(file_path)

async def start_bot():
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_link))
    application.add_handler(MessageHandler(filters.VIDEO | filters.VOICE | filters.AUDIO | filters.VIDEO_NOTE, handle_file))
    await application.initialize()
    await application.start()
    await application.updater.start_polling(drop_pending_updates=True)
    while True:
        await asyncio.sleep(3600)

def main():
    Thread(target=run_flask, daemon=True).start()
    asyncio.run(start_bot())

if __name__ == "__main__":
    main()
