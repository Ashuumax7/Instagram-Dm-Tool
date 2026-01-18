from instagrapi import Client
import time
import os
import config

STOP_FLAG = {"stop": False}

def load_sent():
    s = set()
    if os.path.exists("sent.txt"):
        with open("sent.txt", "r") as f:
            for line in f:
                s.add(line.strip())
    return s

def save_sent(u):
    with open("sent.txt", "a") as f:
        f.write(u + "\n")

def load_accounts():
    accs = []
    if not os.path.exists("accounts.txt"):
        return accs
    with open("accounts.txt") as f:
        for line in f:
            if ":" in line:
                u, p = line.strip().split(":", 1)
                accs.append((u, p))
    return accs

def login_all():
    clients = []
    for u, p in load_accounts():
        try:
            cl = Client()
            cl.login(u, p)
            clients.append(cl)
            print("✅ Logged in:", u)
        except Exception as e:
            print("❌ Login failed:", u, e)
    return clients

def start_campaign():
    STOP_FLAG["stop"] = False

    clients = login_all()
    if not clients:
        print("❌ No IG accounts")
        return

    main = clients[0]
    sent = load_sent()

    print("🎯 Target:", config.TARGET_USERNAME)
    target_id = main.user_id_from_username(config.TARGET_USERNAME)

    followers = main.user_followers(target_id)
    print("👥 Followers found:", len(followers))

    idx = 0

    for uid in followers:
        if STOP_FLAG["stop"]:
            print("⏸ Stopped")
            break

        user_id = str(uid)

        if user_id in sent:
            continue

        cl = clients[idx % len(clients)]
        idx += 1

        try:
            cl.direct_send(config.DM_MESSAGE, [uid])
            print("📤 DM sent to", uid)

            save_sent(user_id)
            sent.add(user_id)

            time.sleep(config.DM_DELAY)

        except Exception as e:
            print("❌ DM error:", e)
            time.sleep(20)
