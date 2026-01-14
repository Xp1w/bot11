hereimport telebot, os, json, subprocess, threading, time, requests, logging, hashlib, datetime
from datetime import datetime

# إعداد التسجيل
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

TOKEN = "8344585304:AAGmcidc34UCn7-ePXU-FY5GNoeRol6xpYo" #←ضع توكن هذا#
ADMIN_ID = 6019143546  
#↑↑↑ايديك
bot = telebot.TeleBot(TOKEN, parse_mode="HTML")

# تخزين أكواد الإحالة
referral_codes = {}

if not os.path.exists("data.json"):
    with open("data.json", "w") as f:
        json.dump({"channels": [], "max_files": 3}, f)

with open("data.json") as f:
    data = json.load(f)

# نظام الحفاظ على النشاط المتقدم مع ميزة تخطي الخمول
class KeepAliveSystem:
    def __init__(self):
        self.is_running = True
        self.ping_interval = 60  # ثانية واحدة بين كل ping
        self.last_activity = time.time()
        
    def start_ping_service(self):
        """خدمة الإ ping الدورية للحفاظ على النشاط"""
        def ping_loop():
            while self.is_running:
                try:
                    # محاولة الوصول إلى مواقع مختلفة للحفاظ على النشاط
                    urls_to_ping = [
                        "https://www.google.com",
                        "https://www.cloudflare.com",
                        "https://httpbin.org/get"
                    ]
                    
                    for url in urls_to_ping:
                        try:
                            response = requests.get(url, timeout=10)
                            logger.info(f"Ping to {url} successful: {response.status_code}")
                        except:
                            logger.warning(f"Ping to {url} failed")
                            pass
                    
                    # التحقق من حالة البوت
                    try:
                        bot_info = bot.get_me()
                        logger.info(f"Bot status: {bot_info.first_name} is active")
                    except Exception as e:
                        logger.error(f"Bot check failed: {e}")
                        
                except Exception as e:
                    logger.error(f"Ping service error: {e}")
                
                time.sleep(self.ping_interval)
        
        # بدء خدمة الإ ping في خلفية
        ping_thread = threading.Thread(target=ping_loop, daemon=True)
        ping_thread.start()
        logger.info("Ping service started")
    
    def start_web_server(self):
        """بدء خادم ويب بسيط للحفاظ على النشاط"""
        try:
            from flask import Flask
            app = Flask(__name__)
            
            @app.route('/')
            def home():
                return "Bot is running!"
            
            @app.route('/health')
            def health_check():
                return {"status": "healthy", "timestamp": datetime.now().isoformat()}
            
            @app.route('/status')
            def status():
                return {
                    "status": "active", 
                    "uptime": time.time() - self.last_activity,
                    "timestamp": datetime.now().isoformat()
                }
            
            # تشغيل الخادم في منفذ عشوائي
            port = int(os.environ.get('PORT', 5000))
            flask_thread = threading.Thread(
                target=lambda: app.run(host='0.0.0.0', port=port, debug=False, use_reloader=False),
                daemon=True
            )
            flask_thread.start()
            logger.info(f"Web server started on port {port}")
            
        except Exception as e:
            logger.error(f"Failed to start web server: {e}")
    
    def update_activity(self):
        """تحديث وقت النشاط الأخير"""
        self.last_activity = time.time()
    
    def start(self):
        """بدء جميع خدمات الحفاظ على النشاط"""
        self.start_web_server()
        self.start_ping_service()
        logger.info("Keep-alive system started")

# تهيئة نظام الحفاظ على النشاط
keep_alive_system = KeepAliveSystem()

def save_data():
    with open("data.json", "w") as f:
        json.dump(data, f, indent=2)

def check_subscription(user_id):
    if "channels" not in data:
        data["channels"] = []
        save_data()
    for ch in data["channels"]:
        try:
            res = bot.get_chat_member(ch, user_id)
            if res.status in ["left", "kicked"]:
                return False
        except Exception:
            pass
    return True

def list_user_files(user_id):
    user_dir = f"user_{user_id}"
    if not os.path.exists(user_dir):
        return []
    return os.listdir(user_dir)

# Generate unique referral code
def generate_referral_code(user_id):
    code = hashlib.md5(f"{user_id}{time.time()}".encode()).hexdigest()[:8].upper()
    referral_codes[code] = user_id
    return code

# التحقق من اشتراك المستخدم في القنوات المطلوبة
def check_user_subscription(user_id):
    try:
        for channel in data.get("channels", []):
            chat_member = bot.get_chat_member(channel, user_id)
            if chat_member.status not in ['member', 'administrator', 'creator']:
                return False
        return True
    except Exception as e:
        logger.error(f"Error checking subscription: {e}")
        return False

@bot.message_handler(commands=["start"])
def start(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    user_id = msg.from_user.id
    if not check_subscription(user_id):
        keyboard = telebot.types.InlineKeyboardMarkup()
        for ch in data["channels"]:
            keyboard.add(telebot.types.InlineKeyboardButton(text=f"📢 اشترك في {ch}", url=f"https://t.me/{ch.replace('@','')}"))
        keyboard.add(telebot.types.InlineKeyboardButton("✅ تم الاشتراك", callback_data="check_sub"))
        bot.send_message(user_id, "🔒 يجب الاشتراك في القنوات أولاً:", reply_markup=keyboard)
        return

    keyboard = telebot.types.InlineKeyboardMarkup()
    keyboard.add(
        telebot.types.InlineKeyboardButton("📂 رفع ملف", callback_data="upload"),
        telebot.types.InlineKeyboardButton("📁 ملفاتي", callback_data="my_files")
    )
    keyboard.add(telebot.types.InlineKeyboardButton("🏢 تنزيل مكتبات", callback_data="install_libs"))
    if user_id == ADMIN_ID:
        keyboard.add(
            telebot.types.InlineKeyboardButton("⚙️ إعدادات الاشتراك", callback_data="manage_subs"),
            telebot.types.InlineKeyboardButton("📊 تغيير عدد الملفات", callback_data="change_limit")
        )
    bot.send_message(user_id, "👋 مرحباً بك في بوت استضافة الملفات 💫", reply_markup=keyboard)

@bot.callback_query_handler(func=lambda c: c.data == "check_sub")
def recheck_sub(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    if check_subscription(call.from_user.id):
        bot.answer_callback_query(call.id, "✅ تم التحقق، يمكنك الآن استخدام البوت")
        start(call.message)
    else:
        bot.answer_callback_query(call.id, "❌ لم يتم الاشتراك بعد")

@bot.callback_query_handler(func=lambda c: c.data == "upload")
def upload_file(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    bot.send_message(call.message.chat.id, "📄 أرسل الآن ملف بايثون لتشغيله (.py)")
    bot.register_next_step_handler(call.message, receive_file)

def receive_file(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    if not msg.document or not msg.document.file_name.endswith(".py"):
        bot.reply_to(msg, "❌ الرجاء إرسال ملف Python فقط.")
        return

    user_dir = f"user_{msg.from_user.id}"
    os.makedirs(user_dir, exist_ok=True)
    files = os.listdir(user_dir)
    if len(files) >= data["max_files"]:
        bot.reply_to(msg, "⚠️ وصلت للحد الأقصى من الملفات المسموح بها.")
        return

    file_info = bot.get_file(msg.document.file_id)
    file_path = f"{user_dir}/{msg.document.file_name}"
    downloaded = bot.download_file(file_info.file_path)
    with open(file_path, "wb") as f:
        f.write(downloaded)

    bot.reply_to(msg, f"✅ تم رفع الملف: <b>{msg.document.file_name}</b>\n▶️ يتم تشغيله الآن...")
    try:
        output = subprocess.check_output(["python3", file_path], stderr=subprocess.STDOUT, timeout=15).decode("utf-8")
        bot.send_message(msg.chat.id, f"🧩 الناتج:\n<code>{output}</code>")
    except subprocess.CalledProcessError as e:
        bot.send_message(msg.chat.id, f"⚠️ خطأ أثناء التشغيل:\n<code>{e.output.decode('utf-8')}</code>")
    except Exception as e:
        bot.send_message(msg.chat.id, f"❌ فشل التشغيل: {e}")

@bot.callback_query_handler(func=lambda c: c.data == "my_files")
def show_my_files(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    user_id = call.from_user.id
    files = list_user_files(user_id)
    if not files:
        bot.send_message(user_id, "📁 لا توجد ملفات مرفوعة بعد.")
        return
    markup = telebot.types.InlineKeyboardMarkup()
    for f in files:
        markup.add(
            telebot.types.InlineKeyboardButton(f"📜 {f}", callback_data=f"viewfile:{f}"),
            telebot.types.InlineKeyboardButton("🗑️ حذف", callback_data=f"deletefile:{f}")
        )
    bot.send_message(user_id, "📂 ملفاتك:", reply_markup=markup)

@bot.callback_query_handler(func=lambda c: c.data.startswith("deletefile:"))
def delete_file(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    user_id = call.from_user.id
    filename = call.data.split(":", 1)[1]
    path = f"user_{user_id}/{filename}"
    if os.path.exists(path):
        os.remove(path)
        bot.answer_callback_query(call.id, "🗑️ تم حذف الملف")
        show_my_files(call)
    else:
        bot.answer_callback_query(call.id, "⚠️ الملف غير موجود")

@bot.callback_query_handler(func=lambda c: c.data.startswith("viewfile:"))
def view_file(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    user_id = call.from_user.id
    filename = call.data.split(":", 1)[1]
    path = f"user_{user_id}/{filename}"
    if not os.path.exists(path):
        bot.answer_callback_query(call.id, "⚠️ الملف غير موجود")
        return
    with open(path, "r") as f:
        content = f.read()
    if len(content) > 3500:
        content = content[:3500] + "\n\n... (تم تقليص المحتوى)"
    bot.send_message(user_id, f"<b>📜 محتوى الملف {filename}:</b>\n<code>{content}</code>")

@bot.callback_query_handler(func=lambda c: c.data == "install_libs")
def install_libs(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    bot.send_message(call.message.chat.id, "🏢 أرسل اسم المكتبة التي تريد تثبيتها:")
    bot.register_next_step_handler(call.message, install_lib_step)

def install_lib_step(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    lib_name = msg.text.strip()
    bot.reply_to(msg, f"⏳ يتم تثبيت المكتبة <b>{lib_name}</b>...")
    try:
        subprocess.run(["pip", "install", lib_name], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=40)
        bot.send_message(msg.chat.id, f"✅ تم تثبيت المكتبة: <b>{lib_name}</b>")
    except Exception as e:
        bot.send_message(msg.chat.id, f"❌ خطأ أثناء التثبيت: {e}")

@bot.callback_query_handler(func=lambda c: c.data == "manage_subs")
def manage_subs(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    if call.from_user.id != ADMIN_ID:
        return
    keyboard = telebot.types.InlineKeyboardMarkup()
    keyboard.add(
        telebot.types.InlineKeyboardButton("➕ إضافة قناة", callback_data="add_channel"),
        telebot.types.InlineKeyboardButton("➖ حذف قناة", callback_data="remove_channel")
    )
    bot.send_message(call.message.chat.id, f"📢 القنوات الحالية: {', '.join(data['channels']) or 'لا يوجد'}", reply_markup=keyboard)

@bot.callback_query_handler(func=lambda c: c.data == "add_channel")
def add_channel(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    bot.send_message(call.message.chat.id, "📥 أرسل المعرف الكامل للقناة (مثل @mychannel):")
    bot.register_next_step_handler(call.message, add_channel_step)

def add_channel_step(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    ch = msg.text.strip()
    if not ch.startswith("@"):
        bot.reply_to(msg, "❌ يجب أن يبدأ المعرف بـ @")
        return
    data["channels"].append(ch)
    save_data()
    bot.reply_to(msg, f"✅ تمت إضافة القناة {ch}")

@bot.callback_query_handler(func=lambda c: c.data == "remove_channel")
def remove_channel(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    bot.send_message(call.message.chat.id, "📤 أرسل المعرف الكامل للقناة المراد حذفها:")
    bot.register_next_step_handler(call.message, remove_channel_step)

def remove_channel_step(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    ch = msg.text.strip()
    if ch in data["channels"]:
        data["channels"].remove(ch)
        save_data()
        bot.reply_to(msg, f"✅ تم حذف القناة {ch}")
    else:
        bot.reply_to(msg, "⚠️ القناة غير موجودة في القائمة")

@bot.callback_query_handler(func=lambda c: c.data == "change_limit")
def change_limit(call):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    if call.from_user.id != ADMIN_ID:
        return
    bot.send_message(call.message.chat.id, f"📊 العدد الحالي للملفات: {data['max_files']}\nأرسل العدد الجديد:")
    bot.register_next_step_handler(call.message, change_limit_step)

def change_limit_step(msg):
    keep_alive_system.update_activity()  # تحديث النشاط
    
    try:
        num = int(msg.text)
        data["max_files"] = num
        save_data()
        bot.reply_to(msg, f"✅ تم تعديل الحد إلى {num}")
    except:
        bot.reply_to(msg, "❌ أدخل رقم صحيح فقط")

def auto_restart_system():
    """نظام إعادة التشغيل التلقائي مع تخطي الخمول"""
    max_retries = 5
    retry_delay = 10  # ثواني
    
    for attempt in range(max_retries):
        try:
            logger.info(f"Starting bot attempt {attempt + 1}/{max_retries}")
            bot.infinity_polling(timeout=60, long_polling_timeout=60)
        except Exception as e:
            logger.error(f"Bot crashed with error: {e}")
            logger.info(f"Restarting in {retry_delay} seconds...")
            time.sleep(retry_delay)
            
            # زيادة وقت الانتظار مع كل محاولة فاشلة
            retry_delay = min(retry_delay * 1.5, 300)  # لا تزيد عن 5 دقائق
        else:
            break
    else:
        logger.error("Bot failed to start after multiple attempts")

# بدء نظام الحفاظ على النشاط
keep_alive_system.start()

# بدء البوت مع نظام إعادة التشغيل التلقائي
if __name__ == '__main__':
    logger.info("Starting bot with keep-alive system...")
    auto_restart_system()
