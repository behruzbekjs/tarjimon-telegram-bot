import os
import telebot
from telebot import types
from deep_translator import GoogleTranslator
import easyocr
import speech_recognition as sr
from moviepy import VideoFileClip
from pydub import AudioSegment
from pydub.utils import make_chunks
from dotenv import load_dotenv

# .env faylini dasturga yuklash
load_dotenv()

# Bot tokenini olish
API_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
if not API_TOKEN:
    raise ValueError("❌ TELEGRAM_BOT_TOKEN .env faylida topilmadi. Iltimos, tokenni qo'shing.")

bot = telebot.TeleBot(API_TOKEN)

# EasyOCR obyektini yuklash (Faqat 'ru' va 'en' tillari kirill/lotin chalkashligini oldini oladi)
reader = easyocr.Reader(['ru', 'en'])

# Foydalanuvchilar seanslarini saqlash
user_sessions = {}

# 130+ tillar ro'yxati (Asosiylari ko'rsatilgan, xohlagancha kengaytirish mumkin)
LANGUAGES = {
    'auto': '✨ Avtomatik aniqlash (Auto)',
    'uz': '🇺🇿 O\'zbekcha', 'ru': '🇷🇺 Ruscha', 'en': '🇬🇧 Inglizcha', 'tr': '🇹🇷 Turkcha',
    'de': '🇩🇪 Nemischa', 'fr': '🇫🇷 Fransuzcha', 'es': '🇪🇸 Ispancha', 'ar': '🇦🇪 Arabcha',
    'it': '🇮🇹 Italiancha', 'zh-cn': '🇨🇳 Xitoycha', 'ja': '🇯🇵 Yaponcha', 'ko': '🇰🇷 Koreyscha',
    'fa': '🇮🇷 Forscha', 'hi': '🇮🇳 Hindcha', 'pt': '🇵🇹 Portugalcha', 'bg': '🇧🇬 Bolgarcha',
    'el': '🇬🇷 Grekcha', 'pl': '🇵🇱 Polyancha', 'uk': '🇺🇦 Ukraincha', 'az': '🇦🇿 Ozarbayjoncha',
    'kk': '🇰🇿 Qozoqcha', 'ky': '🇰🇬 Qirg\'izcha', 'tg': '🇹🇯 Tojikcha', 'tk': '🇹🇲 Turkmancha'
}

# Sahifalash (Pagination) klaviatura funksiyasi
def get_paginated_keyboard(action_prefix, page=0, is_src=True):
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    lang_list = list(LANGUAGES.items())
    if not is_src:
        lang_list = [item for item in lang_list if item[0] != 'auto']
        
    items_per_page = 10
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    current_items = lang_list[start_idx:end_idx]
    
    for code, name in current_items:
        keyboard.add(types.InlineKeyboardButton(name, callback_data=f"{action_prefix}_{code}"))
        
    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"{action_prefix}_page_{page-1}"))
    if end_idx < len(lang_list):
        nav_buttons.append(types.InlineKeyboardButton("Keyingisi ➡️", callback_data=f"{action_prefix}_page_{page+1}"))
        
    if nav_buttons:
        keyboard.row(*nav_buttons)
    return keyboard

# Media turi paneli
def get_media_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        types.InlineKeyboardButton("📝 Matn yuborish", callback_data="media_text"),
        types.InlineKeyboardButton("🖼️ Rasm yuborish (OCR)", callback_data="media_photo"),
        types.InlineKeyboardButton("🎥 Video yuborish (Ovoz + Subtitr)", callback_data="media_video"),
        types.InlineKeyboardButton("⚙️ Tillarni qayta sozlash", callback_data="reset_langs")
    )
    return keyboard

@bot.message_handler(commands=['start', 'settings'])
def start_command(message):
    chat_id = message.chat.id
    user_sessions[chat_id] = {'src': None, 'dest': None, 'state': None}
    bot.send_message(
        chat_id, 
        "🌐 **Ekspert Tarjimon Botga xush kelibsiz!**\n\n1️⃣-bosqich: **Qaysi tildan** tarjima qilamiz? Tanlang:", 
        reply_markup=get_paginated_keyboard("set_src", page=0, is_src=True)
    )

@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    chat_id = call.message.chat.id
    data = call.data
    
    if chat_id not in user_sessions:
        user_sessions[chat_id] = {'src': None, 'dest': None, 'state': None}

    if data.startswith("set_src_page_"):
        page = int(data.split("_")[3])
        bot.edit_message_reply_markup(chat_id=chat_id, message_id=call.message.message_id, reply_markup=get_paginated_keyboard("set_src", page, is_src=True))
        
    elif data.startswith("set_src_"):
        src_lang = data.replace("set_src_", "")
        user_sessions[chat_id]['src'] = src_lang
        bot.edit_message_text(
            chat_id=chat_id, message_id=call.message.message_id,
            text=f"✅ 1-til: {LANGUAGES[src_lang]}\n\n2️⃣-bosqich: **Qaysi tilga** tarjima qilamiz?",
            reply_markup=get_paginated_keyboard("set_dest", page=0, is_src=False)
        )
        
    elif data.startswith("set_dest_page_"):
        page = int(data.split("_")[3])
        bot.edit_message_reply_markup(chat_id=chat_id, message_id=call.message.message_id, reply_markup=get_paginated_keyboard("set_dest", page, is_src=False))
        
    elif data.startswith("set_dest_"):
        dest_lang = data.replace("set_dest_", "")
        user_sessions[chat_id]['dest'] = dest_lang
        src_name = LANGUAGES[user_sessions[chat_id]['src']]
        dest_name = LANGUAGES[dest_lang]
        bot.edit_message_text(
            chat_id=chat_id, message_id=call.message.message_id,
            text=f"⚙️ **Yo\'nalish:** {src_name} ➡️ {dest_name}\n\n3️⃣-bosqich: Obyekt turini tanlang:",
            reply_markup=get_media_keyboard()
        )
        
    elif data.startswith("media_"):
        media_type = data.split("_")[1]
        user_sessions[chat_id]['state'] = f"AWAITING_{media_type.upper()}"
        bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text=f"📥 Iltimos, tarjima qilinadigan **{media_type}ni yuboring**:")

    elif data == "reset_langs":
        start_command(call.message)

# === MATN TARJIMASI ===
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_TEXT', content_types=['text'])
def translate_text_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    bot.send_chat_action(chat_id, 'typing')
    try:
        translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(message.text)
        bot.reply_to(message, f"<b>Tarjima:</b>\n\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
    except Exception:
        bot.reply_to(message, "❌ Tarjimada xatolik yuz berdi.", reply_markup=get_media_keyboard())

# === RASM TARJIMASI ===
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_PHOTO', content_types=['photo'])
def translate_photo_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    status_msg = bot.reply_to(message, "⏳ Rasm skanerlanmoqda...")
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        file_name = f"ocr_{chat_id}.jpg"
        with open(file_name, 'wb') as f:
            f.write(downloaded_file)
            
        result = reader.readtext(file_name, detail=0)
        os.remove(file_name)
        extracted_text = " ".join(result).strip()
        
        if extracted_text:
            translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(extracted_text)
            bot.delete_message(chat_id, status_msg.message_id)
            bot.reply_to(message, f"<b>O'qilgan matn:</b>\n<i>{extracted_text}</i>\n\n<b>Tarjima:</b>\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
        else:
            bot.delete_message(chat_id, status_msg.message_id)
            bot.reply_to(message, "❌ Rasmdan matn topilmadi.", reply_markup=get_media_keyboard())
    except Exception:
        bot.reply_to(message, "❌ Xatolik yuz berdi.", reply_markup=get_media_keyboard())

# === MUKAMMAL VIDEO VA OVOZ TARJIMASI ===
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_VIDEO', content_types=['video'])
def translate_video_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    
    # 1. Agar tayyor izoh bo'lsa, o'shani tarjima qiladi
    if message.caption:
        bot.send_chat_action(chat_id, 'typing')
        try:
            translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(message.caption)
            bot.reply_to(message, f"<b>Video tagidagi matn tarjimasi:</b>\n\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
            return
        except Exception:
            bot.reply_to(message, "❌ Xatolik yuz berdi.", reply_markup=get_media_keyboard())
            return

    # 2. Agar izoh bo'lmasa, ovozni matnga o'gira boshlaydi
    if message.video.file_size > 25 * 1024 * 1024: # Telegram limiti
        bot.reply_to(message, "⚠️ Video hajmi juda katta (Maksimal 25 MB). Iltimos, kichikroq video yuklang.", reply_markup=get_media_keyboard())
        return

    status_msg = bot.reply_to(message, "📥 1/4 Videoni yuklab olish jarayoni...")
    
    video_path = f"video_{chat_id}.mp4"
    audio_path = f"audio_{chat_id}.wav"
    
    try:
        # Videoni yuklab olish
        file_info = bot.get_file(message.video.file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        with open(video_path, 'wb') as f:
            f.write(downloaded_file)
            
        bot.edit_message_text("🎵 2/4 Videodan ovoz ajratib olinmoqda...", chat_id, status_msg.message_id)
        
        # Ovozni ajratish
        video = VideoFileClip(video_path)
        video.audio.write_audiofile(audio_path, codec='pcm_s16le', logger=None)
        video.close()
        
        bot.edit_message_text("🧠 3/4 Ovoz nutqqa aylantirilmoqda (AI Chunking)...", chat_id, status_msg.message_id)
        
        # Audioni 30 soniyalik bo'laklarga bo'lish (Uzun videolar xato bermasligi uchun)
        sound = AudioSegment.from_wav(audio_path)
        chunks = make_chunks(sound, 30000) # 30 soniya = 30000 ms
        
        recognizer = sr.Recognizer()
        full_extracted_text = ""
        lang_code = session['src'] if session['src'] != 'auto' else 'en'
        
        for i, chunk in enumerate(chunks):
            chunk_name = f"chunk_{chat_id}_{i}.wav"
            chunk.export(chunk_name, format="wav")
            
            with sr.AudioFile(chunk_name) as source:
                audio_data = recognizer.record(source)
                try:
                    text = recognizer.recognize_google(audio_data, language=lang_code)
                    full_extracted_text += text + " "
                except sr.UnknownValueError:
                    pass # Ovoz eshitilmagan bo'laklarni o'tkazib yuboradi
                finally:
                    if os.path.exists(chunk_name): os.remove(chunk_name)

        full_extracted_text = full_extracted_text.strip()
        
        if not full_extracted_text:
            bot.delete_message(chat_id, status_msg.message_id)
            bot.reply_to(message, "❌ Videodan hech qanday inson ovozi yoki tushunarli nutq aniqlanmadi.", reply_markup=get_media_keyboard())
        else:
            bot.edit_message_text("🔄 4/4 Matn maqsadli tilga tarjima qilinmoqda...", chat_id, status_msg.message_id)
            translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(full_extracted_text)
            
            bot.delete_message(chat_id, status_msg.message_id)
            bot.reply_to(
                message, 
                f"🎙️ <b>Videodan aniqlangan nutq:</b>\n<i>{full_extracted_text}</i>\n\n🇺🇿 <b>Tarjima:</b>\n{translated}", 
                parse_mode="HTML", 
                reply_markup=get_media_keyboard()
            )
            
    except Exception as e:
        bot.delete_message(chat_id, status_msg.message_id)
        bot.reply_to(message, f"❌ Texnik xatolik yuz berdi.", reply_markup=get_media_keyboard())
    finally:
        # Vaqtinchalik kesh fayllarni tozalash (Server to'lib ketmasligi uchun)
        if os.path.exists(video_path): os.remove(video_path)
        if os.path.exists(audio_path): os.remove(audio_path)

print("Ekspert Audio/Video Bot muvaffaqiyatli ishlamoqda...")
bot.infinity_polling()