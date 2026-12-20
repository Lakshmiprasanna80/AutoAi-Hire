"""One-time Telegram login helper for AutoHire AI.

Run this FIRST, alone (in a terminal where you can type):
    python telegram_login.py

Steps it will ask you in the terminal only (never paste codes in chat):
  1. Phone number -> type your number, e.g. +917893625697
  2. OTP code     -> Telegram sends it inside your Telegram app, type it in terminal

After success it creates autohire_session.session so later discovery runs need no login.
"""
import asyncio
import sys

sys.path.insert(0, ".")

from app.services.telegram_client import TelegramJobCollector


async def main():
    collector = TelegramJobCollector()
    if not collector.is_configured():
        print("TELEGRAM_API_ID / TELEGRAM_API_HASH missing in .env")
        print("Get them from https://my.telegram.org/apps")
        return

    from telethon import TelegramClient

    client = TelegramClient(collector.session_name, collector.api_id, collector.api_hash)
    print("Telegram login: follow the prompts in this terminal.")
    print("  1) Enter your phone number")
    print("  2) Enter the OTP code Telegram shows inside your Telegram app")
    print("Never share that OTP in chat.")
    await client.start()
    me = await client.get_me()
    print(f"\nLogged in successfully as: {me.first_name} (@{me.username})")
    print("Session saved. Now run: python run_telegram_discovery.py")
    from telethon.sessions import StringSession

    session_string = StringSession.save(client.session)
    print("\nFor the cloud server, set this as the TELEGRAM_SESSION_STRING variable in Railway.")
    print("Treat it like a password: anyone with it can use your Telegram account.\n")
    print(session_string)
    await client.disconnect()


if __name__ == "__main__":
    asyncio.run(main())
