"""
Google Calendar 自動預約機器人
使用方式:
    python booking_bot.py                    # 使用 config.py 設定
    python booking_bot.py --login            # 強制重新登入
    python booking_bot.py --url <URL> --time "2026-05-10 12:00:00"
"""

import asyncio
import argparse
import os
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright, Page, BrowserContext

# 載入設定
sys.path.insert(0, str(Path(__file__).parent))
import config


# ─────────────────────────────────────────────
# Session 管理
# ─────────────────────────────────────────────

def session_exists(path: str = config.SESSION_FILE) -> bool:
    return Path(path).exists()


async def save_session(context: BrowserContext, path: str = config.SESSION_FILE):
    await context.storage_state(path=path)
    print(f"  ✅ Session 已儲存至 {path}")


async def do_login(playwright) -> None:
    """開啟有頭瀏覽器，讓使用者手動登入 Google，完成後自動儲存 session"""
    print("\n🔑 開啟瀏覽器，請在瀏覽器視窗中登入 Google 帳號...")
    print("   登入完成後，請回到這個終端機按下 Enter\n")

    browser = await playwright.chromium.launch(headless=False)
    context = await browser.new_context()
    page = await context.new_page()

    await page.goto("https://accounts.google.com/signin")

    input("   ➡  登入完成後按 Enter 儲存 Session...")
    await save_session(context)
    await browser.close()
    print("✅ 登入流程完成！\n")


# ─────────────────────────────────────────────
# 倒數計時
# ─────────────────────────────────────────────

async def wait_until(target: datetime, tz_name: str = config.TIMEZONE) -> None:
    """等到目標時間（台灣時間）"""
    tz = ZoneInfo(tz_name)
    if target.tzinfo is None:
        target = target.replace(tzinfo=tz)

    printed_minutes = set()

    while True:
        now = datetime.now(tz)
        diff = (target - now).total_seconds()

        if diff <= 0:
            print(f"\n⏰ [{now.strftime('%H:%M:%S')}] 到達目標時間，開始監控！")
            return

        minutes_left = int(diff // 60)

        if diff > config.ALERT_BEFORE_SECONDS:
            if minutes_left not in printed_minutes:
                printed_minutes.add(minutes_left)
                print(f"  ⏳ 距離開放還有 {minutes_left} 分 {int(diff % 60)} 秒 "
                      f"（目標: {target.strftime('%H:%M:%S')}）")
            await asyncio.sleep(10)
        else:
            # 最後 30 秒，每秒更新
            print(f"  🔴 倒數 {diff:.1f} 秒...", end="\r", flush=True)
            await asyncio.sleep(0.5)


# ─────────────────────────────────────────────
# 預約時段偵測
# ─────────────────────────────────────────────

# ── Google Calendar Appointment Scheduling 專用 selector ────────────
# 依實際 DOM 結構（2025+）

# 1. 日曆日期按鈕：class="nUt0vb sOjuj"，aria-label 不含「沒有」
DATE_BTN_SELECTOR = "button.nUt0vb"

# 2. 時間段按鈕：jsname="YqGEYe"（上午9:00 / 下午2:30 等）
TIME_SLOT_SELECTOR = 'button[jsname="YqGEYe"]'

# 備用：通用時段偵測（含非 Google Calendar 頁面）
FALLBACK_SLOT_SELECTORS = [
    "[data-eventchip]:not([aria-disabled='true'])",
    "li[data-start-time]",
    "button[jsname][aria-label*='可用']",
    "button[jsname][aria-label*='available']",
]

# 向下相容別名（供測試模組引用）
SLOT_SELECTORS = [DATE_BTN_SELECTOR, TIME_SLOT_SELECTOR] + FALLBACK_SLOT_SELECTORS


async def find_available_slot(page: Page) -> bool:
    """
    Google Calendar Appointment Scheduling 預約流程：
      步驟 1：點選左側日曆中第一個「有時段」的日期
      步驟 2：點選右側出現的第一個時間按鈕
    找不到任何可用時段時回傳 False。
    """
    # ── 步驟 1：找可點選的日期 ──
    try:
        date_buttons = await page.query_selector_all(DATE_BTN_SELECTOR)
        clicked_date = False
        for btn in date_buttons:
            label = await btn.get_attribute("aria-label") or ""
            visible = await btn.is_visible()
            enabled = await btn.is_enabled()
            # 過濾掉「沒有可預約時段」的日期
            if visible and enabled and "沒有" not in label and "no available" not in label.lower():
                print(f"  📅 選擇日期：{label.strip()[:40]}")
                await btn.click()
                await asyncio.sleep(1.5)  # 等待右側時段載入
                clicked_date = True
                break
    except Exception as e:
        print(f"  ⚠️  日期選取發生錯誤：{e}")

    # ── 步驟 2：找時間按鈕 ──
    try:
        time_buttons = await page.query_selector_all(TIME_SLOT_SELECTOR)
        for btn in time_buttons:
            visible = await btn.is_visible()
            enabled = await btn.is_enabled()
            if visible and enabled:
                text = (await btn.inner_text()).strip()
                print(f"  🕐 選擇時段：{text}")
                await btn.click()
                return True
    except Exception as e:
        print(f"  ⚠️  時段選取發生錯誤：{e}")

    # ── 備用：其他頁面結構 ──
    for selector in FALLBACK_SLOT_SELECTORS:
        try:
            elements = await page.query_selector_all(selector)
            for el in elements:
                if await el.is_visible() and await el.is_enabled():
                    label = await el.get_attribute("aria-label") or await el.inner_text()
                    print(f"  🎯 [備用] 找到時段：{label.strip()[:60]}")
                    await el.click()
                    return True
        except Exception:
            continue

    return False


async def handle_booking_dialog(page: Page) -> bool:
    """
    點選時段後，處理 Google Calendar 預約表單：
      - 填入姓名、Email（若欄位為空）
      - 點擊「預約」送出
    回傳 True 表示預約成功。
    """
    await asyncio.sleep(1.5)

    # ── 填入預約人資訊（姓氏 / 名字 / Email） ──
    # Google Calendar 表單依序：姓氏(text[0]) → 名字(text[1]) → email
    all_text_inputs = await page.query_selector_all("input[type='text'], input:not([type])")
    visible_inputs = [f for f in all_text_inputs
                      if await f.is_visible()]  # type: ignore[misc]

    # 重新用 async filter
    vis = []
    for f in all_text_inputs:
        try:
            if await f.is_visible():
                vis.append(f)
        except Exception:
            pass

    if len(vis) >= 1 and not await vis[0].input_value():
        await vis[0].fill(config.BOOKER_LAST_NAME)
        print(f"  [FORM] 填入姓氏：{config.BOOKER_LAST_NAME}")
    if len(vis) >= 2 and not await vis[1].input_value():
        await vis[1].fill(config.BOOKER_FIRST_NAME)
        print(f"  [FORM] 填入名字：{config.BOOKER_FIRST_NAME}")

    email_fields = await page.query_selector_all("input[type='email']")
    for f in email_fields:
        try:
            if await f.is_visible() and not await f.input_value():
                await f.fill(config.BOOKER_EMAIL)
                print(f"  [FORM] 填入 Email：{config.BOOKER_EMAIL}")
                break
        except Exception:
            continue

    await asyncio.sleep(0.5)

    # ── 填入額外自訂問題 ──
    # Google Calendar 自訂問題為純文字輸入框，以 aria-label 比對問題標題
    if hasattr(config, "EXTRA_ANSWERS") and config.EXTRA_ANSWERS:
        try:
            extra_inputs = await page.query_selector_all(
                "input[type='text'], input:not([type]), textarea"
            )
            for field in extra_inputs:
                try:
                    if not await field.is_visible():
                        continue
                    label = (await field.get_attribute("aria-label") or
                             await field.get_attribute("placeholder") or "")
                    for keyword, answer in config.EXTRA_ANSWERS.items():
                        if keyword.lower() in label.lower():
                            current_val = await field.input_value()
                            if not current_val:
                                await field.fill(answer)
                                print(f"  [FORM] 填入額外欄位 [{label}]: {answer}")
                            break
                except Exception:
                    continue
        except Exception as e:
            print(f"  ⚠️  額外問題填寫發生錯誤：{e}")

    await asyncio.sleep(0.3)

    # ── 點擊確認 / 送出按鈕 ──
    confirm_texts = ["預約", "Book", "確認", "Confirm", "儲存", "Save", "下一步", "Next"]
    for text in confirm_texts:
        try:
            btn = page.get_by_role("button", name=text, exact=False)
            if await btn.is_visible():
                print(f"  📋 點擊確認按鈕：{text}")
                await btn.click()
                await asyncio.sleep(2)
                return True
        except Exception:
            continue

    print("  ⚠️  未找到確認按鈕，請手動完成預約（瀏覽器視窗已停在當前頁面）")
    return False


def is_public_appointment_url(url: str) -> bool:
    """判斷是否為 Google Calendar 公開預約頁（不需登入）"""
    return "appointments/schedules" in url


# ─────────────────────────────────────────────
# 主要監控迴圈
# ─────────────────────────────────────────────

async def monitor_and_book(
    url: str,
    target_time: datetime,
    poll_interval: int = config.POLL_INTERVAL_SECONDS,
    headless: bool = config.HEADLESS,
) -> None:
    async with async_playwright() as playwright:

        is_public = is_public_appointment_url(url)

        print(f"\n[START] 啟動監控")
        print(f"   網址    : {url}")
        print(f"   目標時間: {target_time.strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"   輪詢間隔: {poll_interval} 秒")
        print(f"   URL 類型: {'公開預約頁（不需登入）' if is_public else '需要 Google 登入'}\n")

        browser = await playwright.chromium.launch(headless=headless)

        if is_public:
            # ── 公開預約頁：直接開啟，不需 session ──
            context = await browser.new_context()
        else:
            # ── 需要登入的頁面：載入 session ──
            if not session_exists():
                await do_login(playwright)
            context = await browser.new_context(storage_state=config.SESSION_FILE)

        page = await context.new_page()

        # ── 前往目標頁面 ──
        print(f"[LOAD] 前往目標頁面...")
        await page.goto(url, wait_until="domcontentloaded")
        await asyncio.sleep(2)

        # 若非公開頁且被重導到登入頁，重新取得 session
        if not is_public and "accounts.google.com" in page.url:
            print("[WARN] Session 已過期，重新登入中...")
            await browser.close()
            Path(config.SESSION_FILE).unlink(missing_ok=True)
            await do_login(playwright)
            browser = await playwright.chromium.launch(headless=headless)
            context = await browser.new_context(storage_state=config.SESSION_FILE)
            page = await context.new_page()
            await page.goto(url, wait_until="domcontentloaded")
            await asyncio.sleep(2)

        print(f"[OK] 頁面載入成功：{page.url[:80]}")

        # ── 等待開放時間 ──
        await wait_until(target_time)

        # ── 開始輪詢 ──
        attempt = 0
        tz = ZoneInfo(config.TIMEZONE)

        while True:
            attempt += 1
            now_str = datetime.now(tz).strftime("%H:%M:%S")
            print(f"\n🔄 [{now_str}] 第 {attempt} 次重整頁面...")

            try:
                await page.reload(wait_until="domcontentloaded")
                await asyncio.sleep(1.5)

                found = await find_available_slot(page)

                if found:
                    success = await handle_booking_dialog(page)
                    ts = datetime.now(tz).strftime("%Y%m%d_%H%M%S")
                    screenshot_path = f"booking_{'success' if success else 'attempt'}_{ts}.png"
                    await page.screenshot(path=screenshot_path, full_page=False)
                    print(f"  📸 截圖已儲存：{screenshot_path}")

                    if success:
                        print("\n🎉 預約完成！")
                    else:
                        print("\n⚠️  已點選時段，請在瀏覽器中確認預約詳情")
                    break

                else:
                    print(f"  😴 尚未開放，{poll_interval} 秒後再試...")
                    await asyncio.sleep(poll_interval)

            except Exception as e:
                print(f"  ❌ 發生錯誤：{e}，{poll_interval} 秒後重試...")
                await asyncio.sleep(poll_interval)

        input("\n按 Enter 關閉瀏覽器...")
        await browser.close()


# ─────────────────────────────────────────────
# CLI 入口
# ─────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(
        description="Google Calendar 自動預約機器人",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
範例:
  python booking_bot.py
  python booking_bot.py --login
  python booking_bot.py --url "https://calendar.google.com/..." --time "2026-05-10 12:00:00"
  python booking_bot.py --interval 3 --headless
        """
    )
    parser.add_argument("--url", default=config.TARGET_URL,
                        help="Google Calendar 預約網址")
    parser.add_argument("--time", default=config.TARGET_DATETIME,
                        help='目標開放時間，格式: "YYYY-MM-DD HH:MM:SS"')
    parser.add_argument("--interval", type=int, default=config.POLL_INTERVAL_SECONDS,
                        help="輪詢間隔（秒）")
    parser.add_argument("--login", action="store_true",
                        help="強制重新登入（清除舊 session）")
    parser.add_argument("--headless", action="store_true",
                        help="無頭模式（背景執行，不顯示瀏覽器）")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()

    if args.login and Path(config.SESSION_FILE).exists():
        Path(config.SESSION_FILE).unlink()
        print("🗑️  已清除舊 Session，將重新登入")

    target_time = datetime.strptime(args.time, "%Y-%m-%d %H:%M:%S")

    asyncio.run(monitor_and_book(
        url=args.url,
        target_time=target_time,
        poll_interval=args.interval,
        headless=args.headless,
    ))
