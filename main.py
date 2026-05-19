import os
import telebot
from telebot import types
from deep_translator import GoogleTranslator
import easyocr
from dotenv import load_dotenv # 1. SHUNI QO'SHING

# .env faylini dasturga yuklash
load_dotenv() # 2. SHUNI QO'SHING

# Bot tokeningizni kiriting
API_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
bot = telebot.TeleBot(API_TOKEN)
import os
import telebot
from telebot import types
from deep_translator import GoogleTranslator
import easyocr

# Bot tokeningizni kiriting
API_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
bot = telebot.TeleBot(API_TOKEN)

# Rasm ichidagi yozuvlarni o'qish uchun (Lotin va Kirill harflari uchun)
reader = easyocr.Reader(['uz', 'en'])

# Foydalanuvchilarning holatini (State) saqlash uchun lug'at
user_sessions = {}

# 130+ tillar uchun kengaytirilgan lug'at (barcha tillarni shu tarzda davom ettirish mumkin)
LANGUAGES = {
    'auto': '✨ Avtomatik aniqlash (Auto)',
    'uz': '🇺🇿 O\'zbekcha', 'ru': '🇷🇺 Ruscha', 'en': '🇬🇧 Inglizcha', 'tr': '🇹🇷 Turkcha',
    'de': '🇩🇪 Nemischa', 'fr': '🇫🇷 Fransuzcha', 'es': '🇪🇸 Ispancha', 'ar': '🇦🇪 Arabcha',
    'it': '🇮🇹 Italiancha', 'zh-cn': '🇨🇳 Xitoycha', 'ja': '🇯🇵 Yaponcha', 'ko': '🇰🇷 Koreyscha',
    'fa': '🇮🇷 Forscha', 'hi': '🇮🇳 Hindcha', 'pt': '🇵🇹 Portugalcha', 'bg': '🇧🇬 Bolgarcha',
    'el': '🇬🇷 Grekcha', 'pl': '🇵🇱 Polyancha', 'uk': '🇺🇦 Ukraincha', 'az': '🇦🇿 Ozarbayjoncha',
    'kk': '🇰🇿 Qozoqcha', 'ky': '🇰🇬 Qirg\'izcha', 'tg': '🇹🇯 Tojikcha', 'tk': '🇹🇲 Turkmancha',
    'nl': '🇳🇱 Gollandcha', 'sv': '🇸🇪 Shvedcha', 'no': '🇳🇴 Norvegcha', 'da': '🇩🇰 Daniyacha',
    'fi': '🇫🇮 Fincha', 'he': '🇮🇱 Ibroniycha', 'id': '🇮🇩 Indonezcha', 'ms': '🇲🇾 Malayziyacha',
    'th': '🇹🇭 Taycha', 'vi': '🇻🇳 Vyetnamcha', 'cs': '🇨🇿 Chexcha', 'hu': '🇭🇺 Vengercha',
    'ro': '🇷🇴 Rumincha', 'sk': '🇸🇰 Slovakcha', 'sr': '🇷🇸 Serbcha', 'hr': '🇭🇷 Xorvatcha'
}

# Sahifalarga bo'lingan klaviatura yaratish funksiyasi (Professional Pagination)
def get_paginated_keyboard(action_prefix, page=0, is_src=True):
    keyboard = types.InlineKeyboardMarkup(row_width=2)
    
    # Tillarni ro'yxatga olish (Agar maqsadli til bo'lsa, 'auto' ni olib tashlaymiz)
    lang_list = list(LANGUAGES.items())
    if not is_src:
        lang_list = [item for item in lang_list if item[0] != 'auto']
        
    items_per_page = 10
    start_idx = page * items_per_page
    end_idx = start_idx + items_per_page
    
    current_items = lang_list[start_idx:end_idx]
    
    # Tillarni tugma qilib qo'shish
    for code, name in current_items:
        keyboard.add(types.InlineKeyboardButton(name, callback_data=f"{action_prefix}_{code}"))
        
    # Navigatsiya tugmalari (Oldinga / Orqaga)
    nav_buttons = []
    if page > 0:
        nav_buttons.append(types.InlineKeyboardButton("⬅️ Orqaga", callback_data=f"{action_prefix}_page_{page-1}"))
    if end_idx < len(lang_list):
        nav_buttons.append(types.InlineKeyboardButton("Keyingisi ➡️", callback_data=f"{action_prefix}_page_{page+1}"))
        
    if nav_buttons:
        keyboard.row(*nav_buttons)
        
    return keyboard

# Media turini tanlash klaviaturasi
def get_media_keyboard():
    keyboard = types.InlineKeyboardMarkup(row_width=1)
    keyboard.add(
        types.InlineKeyboardButton("📝 Matn tarjima qilish", callback_data="media_text"),
        types.InlineKeyboardButton("🖼️ Rasm tarjima qilish (OCR)", callback_data="media_photo"),
        types.InlineKeyboardButton("🎥 Video tagidagi matnni tarjima qilish", callback_data="media_video"),
        types.InlineKeyboardButton("⚙️ Tillarni qayta sozlash", callback_data="reset_langs")
    )
    return keyboard

# /start buyrug'i
@bot.message_handler(commands=['start', 'settings'])
def start_command(message):
    chat_id = message.chat.id
    user_sessions[chat_id] = {'src': None, 'dest': None, 'state': None}
    
    bot.send_message(
        chat_id, 
        "🌐 **Ekspert Tarjimon Botga xush kelibsiz!**\n\n1️⃣-bosqich: **Qaysi tildan** tarjima qilmoqchisiz? Quyidan tanlang:", 
        reply_markup=get_paginated_keyboard("set_src", page=0, is_src=True)
    )

# Callback so'rovlarini qayta ishlash (Tugmalar bosilganda)
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    chat_id = call.message.chat.id
    data = call.data
    
    if chat_id not in user_sessions:
        user_sessions[chat_id] = {'src': None, 'dest': None, 'state': None}

    # 1-til sahifalarini varaqlash
    if data.startswith("set_src_page_"):
        page = int(data.split("_")[3])
        bot.edit_message_reply_markup(chat_id=chat_id, message_id=call.message.message_id, reply_markup=get_paginated_keyboard("set_src", page, is_src=True))
        
    # 1-til tanlanganda
    elif data.startswith("set_src_"):
        src_lang = data.replace("set_src_", "")
        user_sessions[chat_id]['src'] = src_lang
        
        bot.edit_message_text(
            chat_id=chat_id, 
            message_id=call.message.message_id,
            text=f"✅ 1-til tanlandi: {LANGUAGES[src_lang]}\n\n2️⃣-bosqich: **Qaysi tilga** tarjima qilmoqchisiz? Quyidan tanlang:",
            reply_markup=get_paginated_keyboard("set_dest", page=0, is_src=False)
        )
        
    # 2-til sahifalarini varaqlash
    elif data.startswith("set_dest_page_"):
        page = int(data.split("_")[3])
        bot.edit_message_reply_markup(chat_id=chat_id, message_id=call.message.message_id, reply_markup=get_paginated_keyboard("set_dest", page, is_src=False))
        
    # 2-til tanlanganda
    elif data.startswith("set_dest_"):
        dest_lang = data.replace("set_dest_", "")
        user_sessions[chat_id]['dest'] = dest_lang
        
        src_name = LANGUAGES[user_sessions[chat_id]['src']]
        dest_name = LANGUAGES[dest_lang]
        
        bot.edit_message_text(
            chat_id=chat_id, 
            message_id=call.message.message_id,
            text=f"⚙️ **Yo'nalish sozlandi:** {src_name} ➡️ {dest_name}\n\n3️⃣-bosqich: Tarjima qilmoqchi bo'lgan obyekt turini tanlang:",
            reply_markup=get_media_keyboard()
        )
        
    # Obyekt turi tanlanganda
    elif data.startswith("media_"):
        media_type = data.split("_")[1]
        user_sessions[chat_id]['state'] = f"AWAITING_{media_type.upper()}"
        
        if media_type == "text":
            bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text="📝 Iltimos, tarjima qilinadigan **matnni yuboring**:")
        elif media_type == "photo":
            bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text="🖼️ Iltimos, ichida matni bor **rasm yuboring**:")
        elif media_type == "video":
            bot.edit_message_text(chat_id=chat_id, message_id=call.message.message_id, text="🎥 Iltimos, tagida matnli izohi bor **video yuboring**:")

    # Qayta sozlash
    elif data == "reset_langs":
        start_command(call.message)

# Matnlarni tarjima qilish qismi
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_TEXT', content_types=['text'])
def translate_text_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    
    bot.send_chat_action(chat_id, 'typing')
    try:
        translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(message.text)
        bot.reply_to(message, f"<b>Tarjima:</b>\n\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
    except Exception as e:
        bot.reply_to(message, "❌ Tarjimada xatolik yuz berdi.", reply_markup=get_media_keyboard())

# Rasmlarni OCR orqali tarjima qilish qismi
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_PHOTO', content_types=['photo'])
def translate_photo_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    
    msg = bot.reply_to(message, "⏳ Rasm skanerlanmoqda va tarjima qilinmoqda...")
    
    try:
        file_info = bot.get_file(message.photo[-1].file_id)
        downloaded_file = bot.download_file(file_info.file_path)
        file_name = f"ocr_{chat_id}.jpg"
        
        with open(file_name, 'wb') as new_file:
            new_file.write(downloaded_file)
            
        result = reader.readtext(file_name, detail=0)
        os.remove(file_name)
        
        extracted_text = " ".join(result).strip()
        
        if extracted_text:
            translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(extracted_text)
            bot.delete_message(chat_id, msg.message_id)
            bot.reply_to(message, f"<b>O'qilgan matn:</b>\n<i>{extracted_text}</i>\n\n<b>Tarjima:</b>\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
        else:
            bot.delete_message(chat_id, msg.message_id)
            bot.reply_to(message, "❌ Rasmdan hech qanday matn o'qiy olmadim.", reply_markup=get_media_keyboard())
    except Exception as e:
        bot.reply_to(message, "❌ Xatolik yuz berdi.", reply_markup=get_media_keyboard())

# Video izohlarini tarjima qilish qismi
@bot.message_handler(func=lambda msg: user_sessions.get(msg.chat.id, {}).get('state') == 'AWAITING_VIDEO', content_types=['video'])
def translate_video_handler(message):
    chat_id = message.chat.id
    session = user_sessions[chat_id]
    
    if message.caption:
        bot.send_chat_action(chat_id, 'typing')
        try:
            translated = GoogleTranslator(source=session['src'], target=session['dest']).translate(message.caption)
            bot.reply_to(message, f"<b>Video tagidagi matn tarjimasi:</b>\n\n{translated}", parse_mode="HTML", reply_markup=get_media_keyboard())
        except Exception as e:
            bot.reply_to(message, "❌ Tarjimada xatolik yuz berdi.", reply_markup=get_media_keyboard())
    else:
        bot.reply_to(message, "⚠️ Bu videoning tagida hech qanday yozuv yo'q. Iltimos, tagiga matn yozib qayta yuboring.", reply_markup=get_media_keyboard())

print("Ekspert darajasidagi bot ishga tushdi...")
bot.infinity_polling()