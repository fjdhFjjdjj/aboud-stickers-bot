import os, io, re, threading, subprocess, requests
from flask import Flask
import telebot
from telebot import types
from PIL import Image
from ddgs import DDGS
import yt_dlp

TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(TOKEN)
app = Flask(__name__)

@app.route("/")
def home(): return "Aboud Stickers is running"

def menu():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True)
    m.add("🔍 ابحث عن ملصق", "🖼️ هات 4 صور")
    m.add("🎨 اعمل صورة", "🔗 نزّل رابط")
    m.add("ℹ️ ازاي أستخدمك؟")
    return m

@bot.message_handler(commands=["start"])
def start(msg):
    bot.send_message(msg.chat.id,
        "أهلاً بيك في Aboud Stickers 👋\n\n"
        "ابعتلي أي حاجة على طول:\n"
        "🏷️ ملصق = هرجعهولك صورة أو فيديو\n"
        "📸 صورة = هعملها ملصق\n"
        "🎬 فيديو قصير = هحاول أعمله ملصق متحرك\n"
        "🎤 فويس: قول (ملصق ضحك) أو (صورة رونالدو)\n"
        "🔗 رابط تيك توك / يوتيوب / فيسبوك = هنزلهولك\n"
        "✍️ اكتب: صورة رونالدو / ملصق صباح الخير / اعمل صورة حصان على البحر",
        reply_markup=menu())

@bot.message_handler(func=lambda m: m.text == "ℹ️ ازاي أستخدمك؟")
def help_msg(msg): start(msg)

def download_file(file_id):
    info = bot.get_file(file_id)
    return requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{info.file_path}").content, info.file_path

def photo_to_sticker(data):
    img = Image.open(io.BytesIO(data)).convert("RGBA")
    img.thumbnail((512, 512))
    out = io.BytesIO(); img.save(out, "WEBP"); out.seek(0)
    return out

def search_images(query, n=4):
    with DDGS() as d:
        return [r["image"] for r in d.images(query, max_results=n)]

def send_4_images(chat_id, query):
    bot.send_message(chat_id, f"بدور على: {query} 🔍")
    urls = search_images(query, 4)
    if not urls: return bot.send_message(chat_id, "ملقيتش صور، جرب كلمة تانية")
    media = [types.InputMediaPhoto(u) for u in urls]
    bot.send_media_group(chat_id, media)

def send_stickers(chat_id, query):
    bot.send_message(chat_id, f"بدور على ملصق: {query} 🏷️")
    for url in
