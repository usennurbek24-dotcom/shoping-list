from flask import Flask, render_template, request, redirect, session
import sqlite3
import hashlib
import random
import string
import threading
import telebot

app = Flask(__name__)
app.secret_key = "secret123"

# 🤖 ТЕЛЕГРАМ БОТ ТОКЕНІ
TOKEN = "8339649046:AAHFd-BYV6lGl07xMSYOMK19nZvc6RnLxKo"
bot = telebot.TeleBot(TOKEN)


#  КРИТЕРИЙ: ДЕРЕКТЕР БАЗАСЫМЕН ЖҰМЫС ІСТЕЙТІН КЛАСС (ООП БАҒЫТЫ)

class DatabaseManager:
    def __init__(self, db_name="database.db"):
        self.db_name = db_name
        self.init_db()

    def init_db(self):
        """Базаны және кестелерді іске қосу әдісі"""
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute('''CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE, password TEXT, group_code TEXT, telegram_id TEXT
            )''')
            cur.execute('''CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, category TEXT, done INTEGER DEFAULT 0, group_code TEXT
            )''')
            cur.execute('''CREATE TABLE IF NOT EXISTS bot_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT, telegram_id TEXT, user_message TEXT, bot_reply TEXT
            )''')
            conn.commit()

    def get_user_group(self, telegram_id):
        """Пайдаланушының Telegram ID-і бойынша топ кодын анықтау"""
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute("SELECT group_code FROM users WHERE telegram_id=?", (str(telegram_id),))
            user = cur.fetchone()
            return user[0] if user else None

    def get_group_items(self, group_code):
        """Топқа қатысты барлық тауарларды базадан алу"""
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute("SELECT name, category, done FROM items WHERE group_code=?", (group_code,))
            return cur.fetchall()

    def save_bot_history(self, telegram_id, message, reply):
        """Боттың сұрақ-жауап тарихын сақтау"""
        with sqlite3.connect(self.db_name) as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO bot_history (telegram_id, user_message, bot_reply) VALUES (?, ?, ?)", 
                        (str(telegram_id), message, reply))
            conn.commit()

# Класстан объект құрамыз (База менеджері)
db_manager = DatabaseManager()


#  ТЕЛЕГРАМ БОТТЫҢ СҰРАҚ-ЖАУАП ЛОГИКАСЫ

BOT_RESPONSES = {
    "/start": "👋 Сәлеметсіз бе! Сатып алу тізімі ботына қош келдіңіз.\nКөмек алу үшін /help командасын жазыңыз.",
    "/help": "📋 *Қолжетімді бот пәрмендері:*\n/list - Топтың тауарлар тізімін көру\n/categories - Тауар санаттары\n/inventor - Жоба авторы\n/info - Жоба жайлы ақпарат\n/status - Жүйенің тех күйі\n/contact - Қолдау көрсету орталығы\n/guide - Синхрондау нұсқаулығы\n/clear - Тізімді қалай тазалайды\n/about - Жоба туралы мәлімет\n/id - Өз Telegram ID-іңізді білу",
    "/categories": "🗂 *Тауар санаттары:*\n1. Азық-түлік 🍎\n2. Тұрмыстық техника 🔌\n3. Киім-кешек 👕\n4. Басқалар 📦",
    "/info": "ℹ️ *Жоба:* Shopping List & Chatbot Pro\n*Пән:* Python бағдарламалау.",
    "/status": "🟢 *Жүйе күйі:* Тұрақты. Деректер базасы белсенді жұмыс істеп тұр.",
    "/inventor": "🤴🏽 Үсен Нұрбек - МУИТ университетінің 1-ші курс студенті. IT саласында сайт ойлап табушы. Болашақ GOOGLE компаниясының IT бөлімінің басшысы.", 
    "/contact": "👨‍💻 Техникалық қолдау: @admin_shopping_support",
    "/guide": "🔗 *Нұсқаулық:* Сайтқа кіріп, профильдегі Telegram ID өрісіне өз Chat ID-іңізді жазып сақтаңыз.",
    "/clear": "🗑 Тізімді өшіру веб-интерфейс (Сайт) арқылы жүзеге асырылады.",
    "/about": "🎓 Бұл — Python пәні бойынша қорытынды финалдық жоба. 2026 жыл.",
    "сәлем": "Сәлеметсіз бе! Көмек қажет болса, /help пәрменін теріңіз. 😊",
    "рахмет": "Оқасы жоқ! Ісіңіз оң болсын! 👍",
    "сау бол": "Сау болыңыз! Күніңіз сәтті өтсін! ✨"
}

@bot.message_handler(func=lambda m: True)
def handle_bot_messages(message):
    msg_text = message.text.lower().strip()
    
    if msg_text in BOT_RESPONSES:
        reply = BOT_RESPONSES[msg_text]
    elif msg_text == "/id":
        reply = f"🆔 Сіздің Chat ID: `{message.chat.id}`\nОны сайтқа қойыңыз."
    elif msg_text == "/list":
        # КЛАССТЫ ҚОЛДАНУ: Объект әдісі арқылы топ кодын аламыз
        group_code = db_manager.get_user_group(message.chat.id)
        if group_code:
            # КЛАССТЫ ҚОЛДАНУ: Топтың тауарларын базадан тартамыз
            items = db_manager.get_group_items(group_code)
            if items:
                reply = f"🛒 *Топ тізімі ({group_code}):*\n" + "\n".join([f"• {i[0]} ({i[1]}) - {'✅ Алдым' if i[2] else '⏳ Күтілуде'}" for i in items])
            else: reply = "📦 Сатып алу тізімі қазіргі уақытта бос."
        else: 
            reply = "⚠️ Алдымен сайтқа кіріп, осы Chat ID-ді профиліңізге байлаңыз!"
    else:
        reply = "🤷‍♂️ Мен бұл команданы түсінбедім. Қолжетімді пәрмендер үшін /help жазыңыз."

    try:
        bot.send_message(message.chat.id, reply, parse_mode="Markdown")
        # КЛАССТЫ ҚОЛДАНУ: Тарихты класс арқылы базаға сақтаймыз
        db_manager.save_bot_history(message.chat.id, message.text, reply)
    except Exception as e:
        print(e)


#  ВЕБ-САЙТ (FLASK) ЛОГИКАСЫ

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

def generate_code():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        u = request.form.get("username", "").strip()
        p = request.form.get("password", "").strip()
        if not u or not p: return render_template("login.html", error="⚠️ Толтырыңыз!")
        hashed = hash_password(p)
        with sqlite3.connect("database.db") as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM users WHERE username=? AND password=?", (u, hashed))
            user = cur.fetchone()
        if user:
            session["user_id"] = user[0]
            session["group_code"] = user[3]
            return redirect("/")
        return render_template("login.html", error="❌ Қате!")
    return render_template("login.html")

@app.route("/register", methods=["POST"])
def register():
    u = request.form.get("username", "").strip()
    p = request.form.get("password", "").strip()
    code = generate_code()
    if not u or not p: return redirect("/login")
    try:
        with sqlite3.connect("database.db") as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO users (username, password, group_code) VALUES (?,?,?)", (u, hash_password(p), code))
            conn.commit()
    except: return render_template("login.html", error="⚠️ Бос емес!")
    return redirect("/login")

@app.route("/join", methods=["POST"])
def join():
    if "user_id" not in session: return redirect("/login")
    code = request.form.get("code", "").strip().upper()
    tg_id = request.form.get("telegram_id", "").strip()
    with sqlite3.connect("database.db") as conn:
        cur = conn.cursor()
        if code:
            cur.execute("UPDATE users SET group_code=? WHERE id=?", (code, session["user_id"]))
            session["group_code"] = code
        if tg_id:
            cur.execute("UPDATE users SET telegram_id=? WHERE id=?", (tg_id, session["user_id"]))
        conn.commit()
    return redirect("/")

@app.route("/")
def index():
    if "user_id" not in session: return redirect("/login")
    with sqlite3.connect("database.db") as conn:
        cur = conn.cursor()
        cur.execute("SELECT id, name, category, done FROM items WHERE group_code=?", (session["group_code"],))
        raw_items = cur.fetchall()
    items = [{"id": r[0], "name": r[1], "category": r[2], "done": r[3]} for r in raw_items]
    return render_template("index.html", items=items, code=session["group_code"])

@app.route("/add", methods=["POST"])
def add():
    name = request.form.get("name", "").strip()
    category = request.form.get("category", "")
    if name:
        with sqlite3.connect("database.db") as conn:
            cur = conn.cursor()
            cur.execute("INSERT INTO items (name, category, group_code) VALUES (?,?,?)", (name, category, session["group_code"]))
            conn.commit()
            cur.execute("SELECT telegram_id FROM users WHERE group_code=?", (session["group_code"],))
            users = cur.fetchall()
        for u in users:
            if u[0]:
                try: bot.send_message(u[0], f"🛒 *Жаңа тауар қосылды:* {name} ({category})", parse_mode="Markdown")
                except: pass
    return redirect("/")

@app.route("/<action>/<int:id>")
def item_action(action, id):
    with sqlite3.connect("database.db") as conn:
        cur = conn.cursor()
        cur.execute("SELECT name, group_code FROM items WHERE id=?", (id,))
        item = cur.fetchone()
        if item:
            if action == "done":
                cur.execute("UPDATE items SET done=1 WHERE id=?", (id,))
                msg = f"✅ *Сатып алынды:* {item[0]}"
            elif action == "delete":
                cur.execute("DELETE FROM items WHERE id=?", (id,))
                msg = f"❌ *Тізімнен өшірілді:* {item[0]}"
            conn.commit()
            cur.execute("SELECT telegram_id FROM users WHERE group_code=?", (item[1],))
            users = cur.fetchall()
            for u in users:
                if u[0]:
                    try: bot.send_message(u[0], msg, parse_mode="Markdown")
                    except: pass
    return redirect("/")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

if __name__ == "__main__":
    threading.Thread(target=lambda: bot.infinity_polling(none_stop=True), daemon=True).start()
    app.run(debug=True, port=5000)