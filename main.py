import os, io, re, json, time, random, subprocess, requests, threading
import telebot
from telebot import types
from PIL import Image
import yt_dlp

TOKEN = os.environ["BOT_TOKEN"]
bot = telebot.TeleBot(TOKEN, threaded=True)
ME = bot.get_me().id
DB_FILE = "memory.json"
lock = threading.Lock()

def load_db():
    try: return json.load(open(DB_FILE, encoding="utf-8"))
    except: return {}

def save_db(db):
    with lock: json.dump(db, open(DB_FILE, "w", encoding="utf-8"), ensure_ascii=False)

db = load_db()

def user_data(uid):
    u = db.setdefault(str(uid), {"name": "", "persona": "", "facts": [], "chat": [], "edits": {}, "game": None})
    now = time.time()
    u["chat"] = [c for c in u["chat"] if now - c[0] < 10 * 86400]
    return u

def remember(uid, who, text):
    u = user_data(uid); u["chat"].append([time.time(), who, text[:500]]); save_db(db)

def send(chat_id, text, **kw):
    return bot.send_message(chat_id, text, disable_notification=True, **kw)

MENU = """اختار رقم وابعت الرقم بس، أو ابعت طلبك على طول:
1️⃣ تحويل ملصق لصورة أو فيديو
2️⃣ ألعاب
3️⃣ تحويل صورة لملصق
4️⃣ تحويل فيديو قصير لملصق
5️⃣ بحث عن ملصق
6️⃣ هات 4 صور
7️⃣ اعمل صورة
8️⃣ تعديل صورة (4 محاولات في اليوم)
9️⃣ تنزيل رابط تيك توك / يوتيوب / فيسبوك
🔟 دردشة وذاكرة
اكتب: اسمي ... / انت صاحبي واسمك ... / افتكر ان ... / امسح ذاكرتي"""

def keyboard():
    m = types.ReplyKeyboardMarkup(resize_keyboard=True)
    m.add("1️⃣ ملصق لصورة", "2️⃣ ألعاب", "3️⃣ صورة لملصق")
    m.add("5️⃣ بحث ملصق", "6️⃣ هات 4 صور", "7️⃣ اعمل صورة")
    m.add("9️⃣ تنزيل رابط", "🔟 دردشة", "القائمة")
    return m

def is_bot_msg(msg):
    return msg.from_user is None or msg.from_user.is_bot or msg.from_user.id == ME

def download_file(file_id):
    info = bot.get_file(file_id)
    return requests.get(f"https://api.telegram.org/file/bot{TOKEN}/{info.file_path}", timeout=60).content

def to_sticker(data):
    img = Image.open(io.BytesIO(data)).convert("RGBA"); img.thumbnail((512, 512))
    out = io.BytesIO(); img.save(out, "WEBP"); out.seek(0); return out

def search_images(query, n=4):
    try:
        r = requests.get("https://www.bing.com/images/search", params={"q": query},
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        urls = re.findall(r'murl&quot;:&quot;(.*?)&quot;', r.text)
        return [u for u in dict.fromkeys(urls) if u.startswith("http")][:n]
    except: return []

def send_4(chat_id, q):
    send(chat_id, f"بدور على: {q} 🔍")
    urls = search_images(q, 4)
    if not urls: return send(chat_id, "ملقيتش صور، جرب كلمة تانية")
    try: bot.send_media_group(chat_id, [types.InputMediaPhoto(u) for u in urls], disable_notification=True)
    except:
        for u in urls:
            try: bot.send_photo(chat_id, u, disable_notification=True)
            except: pass

def send_stickers(chat_id, q):
    send(chat_id, f"بدور على ملصق: {q} 🏷️")
    ok = 0
    for u in search_images(q + " sticker png", 6):
        if ok >= 4: break
        try:
            data = requests.get(u, timeout=15).content
            bot.send_sticker(chat_id, to_sticker(data), disable_notification=True); ok += 1
        except: pass
    if not ok: send(chat_id, "ملقيتش ملصقات، جرب كلمة تانية")

def ai_reply(uid, text):
    u = user_data(uid)
    history = "\n".join(f"{w}: {t}" for _, w, t in u["chat"][-12:])
    prompt = (f"رد بالعربي المصري ببساطة وود. اسم المستخدم: {u['name'] or 'مش معروف'}. "
              f"شخصيتك اللي طلبها: {u['persona'] or 'مساعد ودود'}. حقائق مهمة: {'; '.join(u['facts'])}. "
              f"آخر كلام:\n{history}\nالمستخدم: {text}\nردك:")
    try:
        r = requests.get("https://text.pollinations.ai/" + requests.utils.quote(prompt), timeout=60)
        if r.ok and r.text.strip(): return r.text.strip()[:3500]
    except: pass
    return "أنا سامعك، بس خدمة الدردشة المجانية مشغولة دلوقتي، جرب تاني بعد شوية أو ابعت طلب من القائمة."

def download_link(chat_id, url):
    send(chat_id, "بنزلهولك دلوقتي 🔗")
    path = None
    try:
        opts = {"outtmpl": "tmp_video.%(ext)s", "format": "best[height<=720]/best", "noplaylist": True, "quiet": True}
        with yt_dlp.YoutubeDL(opts) as y:
            info = y.extract_info(url, download=True); path = y.prepare_filename(info)
        with open(path, "rb") as f:
            bot.send_video(chat_id, f, caption="اتفضل 🎬", disable_notification=True)
    except:
        send(chat_id, "الرابط ده معرفتش أنزله، ممكن يكون خاص أو محتاج تسجيل دخول")
    finally:
        if path and os.path.exists(path): os.remove(path)

@bot.message_handler(commands=["start", "menu"])
def start(msg):
    if is_bot_msg(msg): return
    u = user_data(msg.from_user.id)
    name = u["name"] or msg.from_user.first_name or ""
    send(msg.chat.id, f"أهلاً {name} 👋 أنا Aboud Stickers\n\n{MENU}", reply_markup=keyboard())

@bot.message_handler(content_types=["sticker"])
def sticker_h(msg):
    if is_bot_msg(msg): return
    s = msg.sticker; data = download_file(s.file_id)
    if s.is_video:
        f = io.BytesIO(data); f.name = "sticker.webm"
        bot.send_video(msg.chat.id, f, caption="ده الملصق فيديو 🎬", disable_notification=True)
    elif s.is_animated:
        send(msg.chat.id, "ده ملصق متحرك TGS، تحويله لسه هيتضاف")
    else:
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        out = io.BytesIO(); img.save(out, "PNG"); out.seek(0)
        bot.send_photo(msg.chat.id, out, caption="ده الملصق صورة 🖼️", disable_notification=True)

@bot.message_handler(content_types=["photo"])
def photo_h(msg):
    if is_bot_msg(msg): return
    caption = (msg.caption or "").strip()
    data = download_file(msg.photo[-1].file_id)
    if caption:
        u = user_data(msg.from_user.id); day = time.strftime("%Y-%m-%d")
        used = u["edits"].get(day, 0)
        if used >= 4: return send(msg.chat.id, "خلصت الـ 4 محاولات بتوع النهاردة، جرب بكرة")
        u["edits"][day] = used + 1; save_db(db)
        send(msg.chat.id, f"بعمل التعديل، دي محاولة {used+1} من 4 🎨")
        url = "https://image.pollinations.ai/prompt/" + requests.utils.quote(caption)
        bot.send_photo(msg.chat.id, url, caption=caption, disable_notification=True)
    else:
        bot.send_sticker(msg.chat.id, to_sticker(data), disable_notification=True)
        send(msg.chat.id, "عملتهالك ملصق 🏷️ لو عايز تعديل، ابعت الصورة واكتب التعديل تحتها")

@bot.message_handler(content_types=["video"])
def video_h(msg):
    if is_bot_msg(msg): return
    if msg.video.duration > 10: return send(msg.chat.id, "ابعت فيديو قصير 3 ثواني عشان ينفع ملصق")
    open("in.mp4", "wb").write(download_file(msg.video.file_id))
    r = subprocess.run(["ffmpeg", "-y", "-i", "in.mp4", "-t", "3", "-vf",
                        "scale=512:512:force_original_aspect_ratio=decrease",
                        "-c:v", "libvpx-vp9", "-b:v", "256k", "-an", "out.webm"], capture_output=True)
    if r.returncode == 0:
        with open("out.webm", "rb") as f: bot.send_sticker(msg.chat.id, f, disable_notification=True)
    else: send(msg.chat.id, "معرفتش أحول الفيديو، جرب فيديو أقصر")
    for f in ["in.mp4", "out.webm"]:
        if os.path.exists(f): os.remove(f)

@bot.message_handler(content_types=["voice"])
def voice_h(msg):
    if is_bot_msg(msg): return
    send(msg.chat.id, "بسمعك 🎤")
    open("v.ogg", "wb").write(download_file(msg.voice.file_id))
    subprocess.run(["ffmpeg", "-y", "-i", "v.ogg", "v.wav"], capture_output=True)
    try:
        import speech_recognition as sr
        rec = sr.Recognizer()
        with sr.AudioFile("v.wav") as src:
            text = rec.recognize_google(rec.record(src), language="ar-EG")
        send(msg.chat.id, f"سمعتك بتقول: {text}")
        handle_text(msg, text)
    except: send(msg.chat.id, "مسمعتش كويس، قرب من الموبايل وقول تاني")
    for f in ["v.ogg", "v.wav"]:
        if os.path.exists(f): os.remove(f)

def game(msg, text):
    u = user_data(msg.from_user.id); t = text.strip()
    if t in ["2", "2️⃣ ألعاب", "العاب", "ألعاب", "لعب"]:
        u["game"] = {"type": "guess", "n": random.randint(1, 20)}; save_db(db)
        return send(msg.chat.id, "🎮 لعبة تخمين: أنا اخترت رقم من 1 لـ 20، خمنه. أو اكتب: حجر / ورقة / مقص")
    if t in ["حجر", "ورقة", "مقص"]:
        mine = random.choice(["حجر", "ورقة", "مقص"])
        win = {"حجر": "مقص", "ورقة": "حجر", "مقص": "ورقة"}
        res = "تعادل 🤝" if mine == t else ("كسبت 🎉" if win[t] == mine else "أنا كسبت 😄")
        return send(msg.chat.id, f"أنا اخترت {mine}، {res}")
    if u.get("game") and t.isdigit():
        n = u["game"]["n"]; g = int(t)
        if g == n: u["game"] = None; save_db(db); return send(msg.chat.id, "صح 🎉 كسبت! اكتب 2 عشان نلعب تاني")
        return send(msg.chat.id, "أكبر شوية ⬆️" if g < n else "أصغر شوية ⬇️")
    return None

def handle_text(msg, text):
    uid, chat_id, t = msg.from_user.id, msg.chat.id, text.strip()
    u = user_data(uid)
    if t.startswith("اسمي "):
        u["name"] = t[5:].strip(); save_db(db); return send(chat_id, f"تمام يا {u['name']}، حفظت اسمك على طول ✅")
    if "انت صاحبي" in t or "إنت صاحبي" in t or t.startswith("اسمك "):
        u["persona"] = t; save_db(db); return send(chat_id, "تمام، حفظت شخصيتي وهكلمك كده على طول ✅")
    if t.startswith("افتكر ان") or t.startswith("افتكر إن"):
        fact = re.sub(r"^افتكر (ان|إن)\s*", "", t); u["facts"].append(fact); save_db(db)
        return send(chat_id, "حفظتها في الحاجات المهمة ✅")
    if t == "امسح ذاكرتي":
        db.pop(str(uid), None); save_db(db); return send(chat_id, "مسحت ذاكرتك كلها ✅")
    if t in ["القائمة", "قائمة", "menu"] or t.startswith("1") and "ملصق لصورة" in t:
        return send(chat_id, MENU, reply_markup=keyboard())
    if game(msg, t) is not None: return
    if t.startswith("http"): return download_link(chat_id, t)
    if "ملصق" in t and any(w in t for w in ["ابحث", "هات", "عايز", "بحث"]):
        q = re.sub(r"ابحث|هات|عايز|عن|ملصق|بحث|لي", "", t).strip() or "ضحك"
        return send_stickers(chat_id, q)
    if t.startswith("اعمل صورة") or t.startswith("ارسم"):
        q = t.replace("اع
