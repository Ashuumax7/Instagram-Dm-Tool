import os
import json
import time
import threading
import telebot
from telebot import types
from instagrapi import Client
from instagrapi.exceptions import ChallengeRequired, TwoFactorRequired
import config

# ================== FILES ==================
DATA_FILE = "data.json"
SESSIONS_DIR = "sessions"

os.makedirs(SESSIONS_DIR, exist_ok=True)

# ================== LOAD DATA ==================
if not os.path.exists(DATA_FILE):
    data = {
        "accounts": {},
        "target": "",
        "dm_text": config.DEFAULT_DM_TEXT,
        "auto_reply": config.DEFAULT_AUTO_REPLY,
        "delay": config.DEFAULT_DELAY,
        "post_limit": config.DEFAULT_POST_LIMIT,
        "sent_users": []
    }
    json.dump(data, open(DATA_FILE, "w"), indent=4)
else:
    data = json.load(open(DATA_FILE, "r"))

def save_data():
    json.dump(data, open(DATA_FILE, "w"), indent=4)

# ================== TELEGRAM ==================
bot = telebot.TeleBot(config.TELEGRAM_BOT_TOKEN)

def is_admin(message):
    return message.chat.id == config.ADMIN_TELEGRAM_ID

# ================== GLOBALS ==================
ig_clients = {}
DM_RUNNING = False
AUTO_REPLY_RUNNING = True

# ================== INSTAGRAM LOGIN ==================
def login_account(username, password, code=None):
    cl = Client()
    session_file = f"{SESSIONS_DIR}/{username}.json"

    if os.path.exists(session_file):
        try:
            cl.load_settings(session_file)
            cl.login(username, password)
            ig_clients[username] = cl
            return True, "Logged in via session"
        except:
            pass

    try:
        cl.login(username, password)
        cl.dump_settings(session_file)
        ig_clients[username] = cl
        return True, "Logged in & session saved"

    except TwoFactorRequired:
        return False, "2FA"
    except ChallengeRequired:
        return False, "CHALLENGE"
    except Exception as e:
        return False, str(e)

# ================== AUTO REPLY ==================
replied_threads = set()

def auto_reply_worker():
    while True:
        if not AUTO_REPLY_RUNNING:
            time.sleep(10)
            continue

        for username, cl in list(ig_clients.items()):
            try:
                threads = cl.direct_threads(amount=20)
                for t in threads:
                    if not t.messages:
                        continue

                    last_msg = t.messages[0]

                    if last_msg.user_id == cl.user_id:
                        continue

                    if t.id in replied_threads:
                        continue

                    if t.read_state != 0:
                        continue

                    cl.direct_send(data["auto_reply"], thread_ids=[t.id])
                    replied_threads.add(t.id)
                    print(f"✅ Auto replied from {username}")

            except Exception as e:
                print("Auto reply error:", e)

        time.sleep(20)

# ================== DM SYSTEM ==================
def dm_worker():
    global DM_RUNNING

    sent_users = set(data["sent_users"])

    while DM_RUNNING:
        if not data["target"]:
            time.sleep(10)
            continue

        for username, cl in list(ig_clients.items()):
            try:
                target_id = cl.user_id_from_username(data["target"])
                medias = cl.user_medias(target_id, amount=data["post_limit"])

                targets = set()

                for m in medias:
                    try:
                        likers = cl.media_likers(m.id)
                        commenters = cl.media_comments(m.id)

                        for u in likers:
                            targets.add(u.pk)

                        for c in commenters:
                            targets.add(c.user.pk)

                    except:
                        pass

                for uid in targets:
                    if uid in sent_users:
                        continue

                    cl.direct_send(data["dm_text"], user_ids=[uid])
                    sent_users.add(uid)
                    data["sent_users"] = list(sent_users)
                    save_data()

                    print(f"📤 DM sent from {username}")
                    time.sleep(data["delay"])

            except Exception as e:
                print("DM error:", e)

        time.sleep(60)

# ================== UI ==================
def menu():
    kb = types.ReplyKeyboardMarkup(resize_keyboard=True)
    kb.add("➕ Add IG", "🔑 Login IG", "📋 List IG", "🗑 Remove IG")
    kb.add("🎯 Set Target", "📸 Set Post Count")
    kb.add("💬 Set DM Text", "🤖 Set Auto Reply")
    kb.add("⏱ Set Delay")
    kb.add("🚀 Start", "⏸ Stop", "📊 Status")
    return kb

# ================== HANDLERS ==================
@bot.message_handler(commands=["start"])
def start(message):
    if not is_admin(message):
        return
    bot.send_message(message.chat.id, "🤖 IG Automation System Ready", reply_markup=menu())

# ---- Add IG ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "➕ Add IG")
def add_ig(message):
    msg = bot.send_message(message.chat.id, "Send: username,password")
    bot.register_next_step_handler(msg, save_ig)

def save_ig(message):
    try:
        u, p = message.text.split(",", 1)
        data["accounts"][u.strip()] = {"password": p.strip()}
        save_data()
        bot.send_message(message.chat.id, "✅ Account added")
    except:
        bot.send_message(message.chat.id, "❌ Format error")

# ---- Login IG ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "🔑 Login IG")
def login_ig(message):
    msg = bot.send_message(message.chat.id, "Send username to login:")
    bot.register_next_step_handler(msg, do_login)

def do_login(message):
    u = message.text.strip()
    if u not in data["accounts"]:
        bot.send_message(message.chat.id, "❌ Not found in account list")
        return

    p = data["accounts"][u]["password"]
    ok, res = login_account(u, p)

    if ok:
        bot.send_message(message.chat.id, f"✅ {u}: {res}")
    else:
        bot.send_message(message.chat.id, f"❌ {u}: {res}\nLogin from mobile once, then try again.")

# ---- List IG ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "📋 List IG")
def list_ig(message):
    if not data["accounts"]:
        bot.send_message(message.chat.id, "No accounts")
        return
    txt = "📋 Accounts:\n\n"
    for u in data["accounts"]:
        txt += f"• {u}\n"
    bot.send_message(message.chat.id, txt)

# ---- Remove IG ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "🗑 Remove IG")
def rem_ig(message):
    msg = bot.send_message(message.chat.id, "Send username to remove:")
    bot.register_next_step_handler(msg, do_rem)

def do_rem(message):
    u = message.text.strip()
    data["accounts"].pop(u, None)
    save_data()
    bot.send_message(message.chat.id, "✅ Removed (if existed)")

# ---- Set Target ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "🎯 Set Target")
def set_target(message):
    msg = bot.send_message(message.chat.id, "Send target username:")
    bot.register_next_step_handler(msg, save_target)

def save_target(message):
    data["target"] = message.text.strip()
    save_data()
    bot.send_message(message.chat.id, "✅ Target set")

# ---- Set Post Count ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "📸 Set Post Count")
def set_postc(message):
    msg = bot.send_message(message.chat.id, "Send number of posts to scan:")
    bot.register_next_step_handler(msg, save_postc)

def save_postc(message):
    try:
        data["post_limit"] = int(message.text)
        save_data()
        bot.send_message(message.chat.id, "✅ Updated")
    except:
        bot.send_message(message.chat.id, "❌ Must be number")

# ---- Set DM Text ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "💬 Set DM Text")
def set_dm(message):
    msg = bot.send_message(message.chat.id, "Send new DM text:")
    bot.register_next_step_handler(msg, save_dm)

def save_dm(message):
    data["dm_text"] = message.text
    save_data()
    bot.send_message(message.chat.id, "✅ DM text updated")

# ---- Set Auto Reply ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "🤖 Set Auto Reply")
def set_ar(message):
    msg = bot.send_message(message.chat.id, "Send new auto reply:")
    bot.register_next_step_handler(msg, save_ar)

def save_ar(message):
    data["auto_reply"] = message.text
    save_data()
    bot.send_message(message.chat.id, "✅ Auto reply updated")

# ---- Set Delay ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "⏱ Set Delay")
def set_delay(message):
    msg = bot.send_message(message.chat.id, "Send delay in seconds:")
    bot.register_next_step_handler(msg, save_delay)

def save_delay(message):
    try:
        data["delay"] = int(message.text)
        save_data()
        bot.send_message(message.chat.id, "✅ Delay updated")
    except:
        bot.send_message(message.chat.id, "❌ Must be number")

# ---- Start ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "🚀 Start")
def start_dm(message):
    global DM_RUNNING

    if not ig_clients:
        bot.send_message(message.chat.id, "❌ No accounts logged in")
        return

    DM_RUNNING = True
    bot.send_message(message.chat.id, "🚀 Campaign started")

    threading.Thread(target=dm_worker, daemon=True).start()

# ---- Stop ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "⏸ Stop")
def stop_dm(message):
    global DM_RUNNING
    DM_RUNNING = False
    bot.send_message(message.chat.id, "⏸ Stopped")

# ---- Status ----
@bot.message_handler(func=lambda m: is_admin(m) and m.text == "📊 Status")
def status(message):
    bot.send_message(message.chat.id, f"""
📊 STATUS

Target: {data["target"]}
Post scan: {data["post_limit"]}
Delay: {data["delay"]}

Accounts: {len(data["accounts"])}
Logged in: {len(ig_clients)}
DM Running: {DM_RUNNING}
""")

# ================== START ==================
if __name__ == "__main__":
    print("🤖 System starting...")

    threading.Thread(target=auto_reply_worker, daemon=True).start()

    bot.infinity_polling(timeout=60, long_polling_timeout=60)
