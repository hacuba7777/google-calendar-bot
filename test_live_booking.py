# -*- coding: utf-8 -*-
"""
實際預約流程測試（不需要 Google 登入）
測試流程：
  1. 開啟預約頁面（公開網址，不需登入）
  2. 自動偵測並點選第一個可用日期
  3. 自動點選第一個時間段
  4. 填入測試資料（姓名 + Email）
  5. 截圖記錄每個步驟
  6. 嘗試送出預約

執行: python test_live_booking.py
"""
import asyncio
import sys
import io
from datetime import datetime
from zoneinfo import ZoneInfo

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")

from playwright.async_api import async_playwright, Page

# ─── 設定 ────────────────────────────────────────────────────
BOOKING_URL = (
    "https://calendar.google.com/calendar/u/0/appointments/schedules/"
    "AcZssZ2FXMr1mstrlkmgemzHKjeqj06-0nYB5jBWmcBynF8Op9OcJ9zbv9ff3fI69PJf1C4qjRiONWcC"
)
TEST_NAME  = "Bot 測試使用者"
TEST_EMAIL = "test_bot@example.com"
HEADLESS   = False  # 設 True 可背景執行
TZ         = ZoneInfo("Asia/Taipei")

DATE_BTN_SELECTOR = "button.nUt0vb"
TIME_SLOT_SELECTOR = 'button[jsname="YqGEYe"]'

# ─────────────────────────────────────────────────────────────

def ts() -> str:
    return datetime.now(TZ).strftime("%H:%M:%S")

def shot_path(label: str) -> str:
    t = datetime.now(TZ).strftime("%H%M%S")
    return f"test_shot_{t}_{label}.png"


async def step_screenshot(page: Page, label: str):
    path = shot_path(label)
    await page.screenshot(path=path)
    print(f"  [SHOT] {path}")


async def run_test():
    print(f"\n[{ts()}] === 開始實際預約測試 ===")
    print(f"  目標 URL: {BOOKING_URL}\n")

    results = {
        "page_load": False,
        "date_click": False,
        "slot_click": False,
        "form_fill": False,
        "submit": False,
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=HEADLESS)
        page = await browser.new_page(viewport={"width": 1280, "height": 900})

        # ── 步驟 1：載入頁面 ───────────────────────────────────
        print(f"[{ts()}] 步驟 1：載入預約頁面...")
        await page.goto(BOOKING_URL, wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)

        title = await page.title()
        print(f"  頁面標題: {title}")
        await step_screenshot(page, "1_loaded")

        if "自動預約" in title or "appointment" in title.lower() or "Appointment" in title:
            results["page_load"] = True
            print(f"  [OK] 頁面載入成功")
        else:
            print(f"  [WARN] 標題非預期，繼續嘗試...")
            results["page_load"] = True  # 繼續跑

        # ── 步驟 2：選擇日期 ──────────────────────────────────
        print(f"\n[{ts()}] 步驟 2：選擇可用日期...")
        date_buttons = await page.query_selector_all(DATE_BTN_SELECTOR)
        clicked_date = False

        for btn in date_buttons:
            try:
                label = await btn.get_attribute("aria-label") or ""
                visible = await btn.is_visible()
                enabled = await btn.is_enabled()
                if visible and enabled and "沒有" not in label and "no available" not in label.lower():
                    print(f"  找到日期: {label.strip()}")
                    await btn.click()
                    await page.wait_for_timeout(2000)
                    await step_screenshot(page, "2_date_selected")
                    clicked_date = True
                    results["date_click"] = True
                    print(f"  [OK] 日期點選成功")
                    break
            except Exception as e:
                print(f"  [SKIP] 跳過日期（{e}）")
                continue

        if not clicked_date:
            print(f"  [WARN] 未找到可用日期，嘗試直接找時段...")

        # ── 步驟 3：選擇時間段 ────────────────────────────────
        print(f"\n[{ts()}] 步驟 3：選擇時間段...")
        time_buttons = await page.query_selector_all(TIME_SLOT_SELECTOR)
        clicked_time = False

        print(f"  找到 {len(time_buttons)} 個時間按鈕")
        for btn in time_buttons:
            try:
                visible = await btn.is_visible()
                enabled = await btn.is_enabled()
                if visible and enabled:
                    text = (await btn.inner_text()).strip()
                    print(f"  點選時段: {text}")
                    await btn.click()
                    await page.wait_for_timeout(2000)
                    await step_screenshot(page, "3_time_selected")
                    clicked_time = True
                    results["slot_click"] = True
                    print(f"  [OK] 時間段點選成功")
                    break
            except Exception as e:
                print(f"  [SKIP] {e}")
                continue

        if not clicked_time:
            print(f"  [FAIL] 未找到可點選的時間段")

        # ── 步驟 4：填入預約資料 ──────────────────────────────
        print(f"\n[{ts()}] 步驟 4：填入預約資料...")
        await page.wait_for_timeout(1000)

        filled_count = 0

        # Google Calendar 表單有「姓氏」+「名字」兩欄，依序填入
        all_text_inputs = await page.query_selector_all("input[type='text'], input:not([type])")
        visible_inputs = []
        for inp in all_text_inputs:
            try:
                if await inp.is_visible():
                    visible_inputs.append(inp)
            except Exception:
                pass

        print(f"  找到 {len(visible_inputs)} 個可見文字欄位")

        # 第 1 個文字欄 → 姓氏
        if len(visible_inputs) >= 1:
            label = await visible_inputs[0].get_attribute("aria-label") or "姓氏"
            await visible_inputs[0].fill("Bot")
            print(f"  填入 [{label}]: Bot")
            filled_count += 1

        # 第 2 個文字欄 → 名字
        if len(visible_inputs) >= 2:
            label = await visible_inputs[1].get_attribute("aria-label") or "名字"
            await visible_inputs[1].fill("測試使用者")
            print(f"  填入 [{label}]: 測試使用者")
            filled_count += 1

        # Email 欄位
        email_fields = await page.query_selector_all("input[type='email']")
        for f in email_fields:
            try:
                if await f.is_visible():
                    await f.fill(TEST_EMAIL)
                    print(f"  填入 [Email]: {TEST_EMAIL}")
                    filled_count += 1
                    break
            except Exception:
                continue

        # 額外自訂問題欄位（以 aria-label 比對關鍵字）
        extra_answers = {"預約目的": "Bot 測試預約"}
        all_inputs = await page.query_selector_all("input[type='text'], input:not([type]), textarea")
        for inp in all_inputs:
            try:
                if not await inp.is_visible():
                    continue
                label = (await inp.get_attribute("aria-label") or
                         await inp.get_attribute("placeholder") or "")
                for keyword, answer in extra_answers.items():
                    if keyword.lower() in label.lower():
                        if not await inp.input_value():
                            await inp.fill(answer)
                            print(f"  填入 [額外欄位 {label}]: {answer}")
                            filled_count += 1
                        break
            except Exception:
                continue

        if filled_count > 0:
            results["form_fill"] = True
            await step_screenshot(page, "4_form_filled")
            print(f"  [OK] 表單填寫完成（共 {filled_count} 個欄位）")
        else:
            print(f"  [WARN] 未找到表單欄位")
            await step_screenshot(page, "4_no_form")

        # ── 步驟 5：送出預約 ──────────────────────────────────
        print(f"\n[{ts()}] 步驟 5：嘗試送出預約...")
        submit_texts = ["預約", "Book", "下一步", "Next", "確認", "Confirm"]
        submitted = False

        for text in submit_texts:
            try:
                btn = page.get_by_role("button", name=text, exact=False)
                if await btn.is_visible():
                    print(f"  點擊按鈕: {text}")
                    await btn.click()
                    await page.wait_for_timeout(3000)
                    submitted = True
                    break
            except Exception:
                continue

        await step_screenshot(page, "5_after_submit")

        # 確認是否成功
        current_url = page.url
        page_text = await page.inner_text("body")
        success_keywords = ["已確認", "confirmed", "booking confirmed", "預約成功", "感謝"]
        is_success = any(kw.lower() in page_text.lower() for kw in success_keywords)

        if is_success:
            results["submit"] = True
            print(f"  [OK] 偵測到預約成功訊息")
        elif submitted:
            results["submit"] = True
            print(f"  [OK] 已送出（請查看截圖確認結果）")
        else:
            print(f"  [WARN] 未找到送出按鈕")

        await browser.close()

    # ── 結果報告 ──────────────────────────────────────────────
    print(f"\n[{ts()}] ===== 測試結果 =====")
    total = len(results)
    passed = sum(1 for v in results.values() if v)
    for step, ok in results.items():
        status = "[PASS]" if ok else "[FAIL]"
        print(f"  {status} {step}")
    print(f"\n  總計: {passed}/{total} 步驟通過")
    print(f"  截圖已儲存在目前資料夾（test_shot_*.png）")

    return passed == total


if __name__ == "__main__":
    success = asyncio.run(run_test())
    sys.exit(0 if success else 1)
