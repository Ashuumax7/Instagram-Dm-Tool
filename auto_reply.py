import time
import config

def auto_reply_loop(clients, stop_flag):
    print("🤖 Auto reply system started")

    while not stop_flag["stop"]:
        for cl in clients:
            try:
                threads = cl.direct_threads(amount=20)
                for t in threads:
                    if t.read_state == 0:
                        cl.direct_send(config.AUTO_REPLY_MESSAGE, thread_ids=[t.id])
                        print("💬 Auto replied")
            except Exception as e:
                print("Auto reply error:", e)

        time.sleep(config.CHECK_INBOX_INTERVAL)
