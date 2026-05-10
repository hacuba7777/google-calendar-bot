# -*- coding: utf-8 -*-
"""
一次性執行：開啟瀏覽器讓你登入 Google，儲存 session 供 booking_bot.py 使用。
執行: python create_session.py

程式會開啟瀏覽器，請在瀏覽器中完成 Google 登入。
登入成功並看到 Google Calendar 後，程式自動偵測並儲存 session。
"""
import asyncio
import sys
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

from playwright.async_api import async_playwright
import config

TIMEOUT_MS = 180_000  # 等待最多 3 分鐘讓使用者完成登入


async def main():
    print("[LOGIN] 開啟瀏覽器進行 Google 登入...")
    print("        請在瀏覽器中完成登入，系統將自動偵測並儲存 session。\n")

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()

        await page.goto("https://accounts.google.com/signin")

        print("[WAIT]  等待登入完成（最多 3 分鐘）...")

        # 等待被重導到 Google Calendar 或 Google 首頁，代表登入成功
        await page.wait_for_url(
            lambda url: "myaccount.google.com" in url
                        or "calendar.google.com" in url
                        or (url.startswith("https://www.google.com") and "accounts" not in url),
            timeout=TIMEOUT_MS,
        )

        print("[OK]    偵測到登入成功，正在儲存 session...")
        await context.storage_state(path=config.SESSION_FILE)
        print(f"[SAVED] Session 已儲存至 {config.SESSION_FILE}")

        await browser.close()
        print("[DONE]  可以關閉此視窗，並執行 booking_bot.py 了。")


if __name__ == "__main__":
    asyncio.run(main())
