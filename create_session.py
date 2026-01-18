from instagrapi import Client
import os

username = input("Enter Instagram username: ")
password = input("Enter Instagram password: ")

cl = Client()

# Make device look real
cl.set_country("IN")
cl.set_locale("en_IN")
cl.set_timezone_offset(19800)

try:
    cl.login(username, password)

    os.makedirs("sessions", exist_ok=True)
    path = f"sessions/{username}.json"
    cl.dump_settings(path)

    print("✅ LOGIN SUCCESS")
    print("💾 Session saved:", path)

except Exception as e:
    print("❌ LOGIN FAILED:", e)
