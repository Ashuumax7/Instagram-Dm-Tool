import time, threading, os
from instagrapi import Client
import config

SENT_FILE = "sent.txt"
REPLIED_FILE = "replied.txt"

for f in [SENT_FILE, REPLIED_FILE]:
    if not os.path.exists(f):
        open(f, "w").close()

def load(path):
    with open(path, "r") as f:
        return set(f.read().splitlines())

def save(path, val):
    with open(path, "a") as f:
        f.write(str(val) + "\n")

def start_account(username, password, target, posts, log_func):
    cl = Client()

    try:
        log_func(f"🔐 Logging in {username}")
        cl.login(username, password)
        log_func(f"✅ Logged in {username}")
    except Exception as e:
        log_func(f"❌ Login failed {username}: {e}")
        return

    # ================= AUTO REPLY THREAD =================
    def auto_reply_loop():
        while True:
            try:
                replied = load(REPLIED_FILE)

                # ---- DM replies ----
                threads = cl.direct_threads(amount=20)
                for t in threads:
                    if str(t.id) in replied:
                        continue

                    msgs = cl.direct_messages(t.id, amount=1)
                    if msgs and msgs[0].user_id != cl.user_id:
                        cl.direct_send(config.AUTO_REPLY_TEXT, thread_ids=[t.id])
                        save(REPLIED_FILE, t.id)
                        log_func(f"💬 Auto replied DM ({username})")

                # ---- Story mentions ----
                try:
                    mentions = cl.story_mentions()
                    for m in mentions:
                        if str(m.id) in replied:
                            continue
                        cl.direct_send(config.STORY_REPLY_TEXT, [m.user.pk])
                        save(REPLIED_FILE, m.id)
                        log_func(f"📸 Story mention replied ({username})")
                except:
                    pass

            except Exception as e:
                log_func(f"⚠️ Auto reply error {username}: {e}")

            time.sleep(config.CHECK_INTERVAL)

    threading.Thread(target=auto_reply_loop, daemon=True).start()

    # ================= AUTO DM COMMENTERS =================
    try:
        sent = load(SENT_FILE)
        uid = cl.user_id_from_username(target)
        medias = cl.user_medias(uid, posts)

        count = 0

        for m in medias:
            comments = cl.media_comments(m.id, amount=50)
            for c in comments:
                u = c.user

                if str(u.pk) in sent:
                    continue

                try:
                    cl.direct_send(config.DM_TEXT, [u.pk])
                    save(SENT_FILE, u.pk)
                    log_func(f"📨 DM sent to {u.username} by {username}")
                    count += 1
                    time.sleep(config.DM_DELAY)

                    if count >= config.DM_PER_ACCOUNT:
                        log_func(f"⛔ DM limit reached for {username}")
                        return
                except Exception as e:
                    log_func(f"⚠️ DM failed to {u.username}: {e}")

    except Exception as e:
        log_func(f"❌ Auto DM error {username}: {e}")
