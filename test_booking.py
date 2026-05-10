"""
自動預約機器人 - 單元測試
執行: python -m pytest test_booking.py -v
"""

import asyncio
import json
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import pytest

# 讓 test 能找到 booking_bot 模組
sys.path.insert(0, str(Path(__file__).parent))
import config
from booking_bot import (
    find_available_slot,
    handle_booking_dialog,
    session_exists,
    wait_until,
    SLOT_SELECTORS,
)


# ─────────────────────────────────────────────
# Fixtures
# ─────────────────────────────────────────────

TZ = ZoneInfo(config.TIMEZONE)


@pytest.fixture
def tmp_session_file(tmp_path):
    """建立暫時的 session 檔案，測試結束後自動清除"""
    session_path = tmp_path / "test_session.json"
    session_path.write_text(json.dumps({
        "cookies": [],
        "origins": []
    }))
    return str(session_path)


# ─────────────────────────────────────────────
# Test: session 管理
# ─────────────────────────────────────────────

class TestSessionManagement:

    def test_session_exists_true(self, tmp_session_file):
        """session 檔案存在時應回傳 True"""
        assert session_exists(tmp_session_file) is True

    def test_session_exists_false(self, tmp_path):
        """session 檔案不存在時應回傳 False"""
        nonexistent = str(tmp_path / "no_such_file.json")
        assert session_exists(nonexistent) is False

    def test_session_file_format(self, tmp_session_file):
        """session 檔案應為有效 JSON"""
        with open(tmp_session_file) as f:
            data = json.load(f)
        assert "cookies" in data
        assert "origins" in data


# ─────────────────────────────────────────────
# Test: 倒數計時邏輯
# ─────────────────────────────────────────────

class TestWaitUntil:

    @pytest.mark.asyncio
    async def test_past_time_returns_immediately(self):
        """目標時間已過時，應立即返回（不等待）"""
        past_time = datetime.now(TZ) - timedelta(seconds=10)
        start = asyncio.get_event_loop().time()
        await wait_until(past_time)
        elapsed = asyncio.get_event_loop().time() - start
        assert elapsed < 2.0, f"應立即返回，但花了 {elapsed:.1f} 秒"

    @pytest.mark.asyncio
    async def test_near_future_waits(self):
        """目標時間在 1 秒後，應等待約 1 秒"""
        future_time = datetime.now(TZ) + timedelta(seconds=1)
        start = asyncio.get_event_loop().time()
        await wait_until(future_time)
        elapsed = asyncio.get_event_loop().time() - start
        assert 0.5 <= elapsed <= 5.0, f"等待時間異常：{elapsed:.1f} 秒"

    @pytest.mark.asyncio
    async def test_naive_datetime_gets_timezone(self):
        """未附時區的 datetime 應自動視為台灣時間並立即返回"""
        past_naive = datetime.now() - timedelta(seconds=10)
        # 不應拋出例外
        await wait_until(past_naive)

    def test_timezone_config(self):
        """確認 config 的時區設定有效"""
        tz = ZoneInfo(config.TIMEZONE)
        now = datetime.now(tz)
        assert now.tzinfo is not None


# ─────────────────────────────────────────────
# Test: 時段偵測邏輯
# ─────────────────────────────────────────────

class TestFindAvailableSlot:

    def _make_page_mock(self, elements_per_selector: dict) -> MagicMock:
        """
        建立 Page mock，根據 selector 回傳指定的元素清單。
        elements_per_selector: {selector: [(visible, enabled, label), ...]}
        """
        page = MagicMock()

        async def mock_query_selector_all(selector):
            items = elements_per_selector.get(selector, [])
            elements = []
            for visible, enabled, label in items:
                el = MagicMock()
                el.is_visible = AsyncMock(return_value=visible)
                el.is_enabled = AsyncMock(return_value=enabled)
                el.get_attribute = AsyncMock(return_value=label)
                el.inner_text = AsyncMock(return_value=label)
                el.click = AsyncMock()
                elements.append(el)
            return elements

        page.query_selector_all = mock_query_selector_all
        return page

    @pytest.mark.asyncio
    async def test_returns_false_when_no_slots(self):
        """頁面上沒有任何時段時，應回傳 False"""
        page = self._make_page_mock({})
        result = await find_available_slot(page)
        assert result is False

    @pytest.mark.asyncio
    async def test_returns_false_when_all_disabled(self):
        """所有時段都 disabled 時，應回傳 False"""
        selector = SLOT_SELECTORS[0]
        page = self._make_page_mock({
            selector: [
                (True, False, "10:00"),   # visible 但 disabled
                (False, True, "11:00"),   # enabled 但不 visible
            ]
        })
        result = await find_available_slot(page)
        assert result is False

    @pytest.mark.asyncio
    async def test_clicks_first_available_slot(self):
        """找到可用時段（日期 + 時段）時，應點擊並回傳 True"""
        from booking_bot import DATE_BTN_SELECTOR, TIME_SLOT_SELECTOR

        date_mock = MagicMock()
        date_mock.is_visible = AsyncMock(return_value=True)
        date_mock.is_enabled = AsyncMock(return_value=True)
        date_mock.get_attribute = AsyncMock(return_value="11，星期一")  # 無「沒有」
        date_mock.click = AsyncMock()

        time_mock = MagicMock()
        time_mock.is_visible = AsyncMock(return_value=True)
        time_mock.is_enabled = AsyncMock(return_value=True)
        time_mock.inner_text = AsyncMock(return_value="上午9:00")
        time_mock.click = AsyncMock()

        page = MagicMock()

        async def mock_qsa(sel):
            if sel == DATE_BTN_SELECTOR:
                return [date_mock]
            if sel == TIME_SLOT_SELECTOR:
                return [time_mock]
            return []

        page.query_selector_all = mock_qsa

        result = await find_available_slot(page)
        assert result is True
        time_mock.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_skips_to_second_selector_when_first_empty(self):
        """第一個 selector 無結果時，應嘗試第二個"""
        second_selector = SLOT_SELECTORS[1]
        el_mock = MagicMock()
        el_mock.is_visible = AsyncMock(return_value=True)
        el_mock.is_enabled = AsyncMock(return_value=True)
        el_mock.get_attribute = AsyncMock(return_value=None)
        el_mock.inner_text = AsyncMock(return_value="11:00")
        el_mock.click = AsyncMock()

        page = MagicMock()

        async def mock_qsa(sel):
            if sel == second_selector:
                return [el_mock]
            return []

        page.query_selector_all = mock_qsa

        result = await find_available_slot(page)
        assert result is True


# ─────────────────────────────────────────────
# Test: 確認彈窗處理
# ─────────────────────────────────────────────

class TestHandleBookingDialog:

    def _make_page_mock(self, has_confirm_button: bool):
        """
        建立符合新版 handle_booking_dialog 的 Page mock：
        - query_selector_all 用於找輸入欄位
        - get_by_role 用於找確認按鈕
        """
        page = MagicMock()

        # 模擬表單輸入欄位（回傳空清單，不測試填寫邏輯）
        page.query_selector_all = AsyncMock(return_value=[])

        if has_confirm_button:
            btn = MagicMock()
            btn.is_visible = AsyncMock(return_value=True)
            btn.click = AsyncMock()
            page.get_by_role = MagicMock(return_value=btn)
            return page, btn
        else:
            no_btn = MagicMock()
            no_btn.is_visible = AsyncMock(return_value=False)
            page.get_by_role = MagicMock(return_value=no_btn)
            return page, None

    @pytest.mark.asyncio
    async def test_clicks_save_button(self):
        """找到確認按鈕時應點擊並回傳 True"""
        page, btn = self._make_page_mock(has_confirm_button=True)
        result = await handle_booking_dialog(page)
        assert result is True
        btn.click.assert_called_once()

    @pytest.mark.asyncio
    async def test_returns_false_when_no_button(self):
        """找不到確認按鈕時應回傳 False"""
        page, _ = self._make_page_mock(has_confirm_button=False)
        result = await handle_booking_dialog(page)
        assert result is False


# ─────────────────────────────────────────────
# Test: 設定檔完整性
# ─────────────────────────────────────────────

class TestConfig:

    def test_required_fields_exist(self):
        """config.py 必要欄位應存在"""
        assert hasattr(config, "TARGET_URL")
        assert hasattr(config, "TARGET_DATETIME")
        assert hasattr(config, "POLL_INTERVAL_SECONDS")
        assert hasattr(config, "SESSION_FILE")
        assert hasattr(config, "TIMEZONE")
        assert hasattr(config, "HEADLESS")

    def test_poll_interval_positive(self):
        """輪詢間隔必須 > 0"""
        assert config.POLL_INTERVAL_SECONDS > 0

    def test_target_datetime_parseable(self):
        """TARGET_DATETIME 必須能解析為 datetime"""
        dt = datetime.strptime(config.TARGET_DATETIME, "%Y-%m-%d %H:%M:%S")
        assert isinstance(dt, datetime)

    def test_session_file_has_json_extension(self):
        """Session 檔案應為 .json"""
        assert config.SESSION_FILE.endswith(".json")

    def test_selector_list_not_empty(self):
        """SLOT_SELECTORS 應包含至少一個 selector"""
        assert len(SLOT_SELECTORS) >= 1
        for s in SLOT_SELECTORS:
            assert isinstance(s, str) and len(s) > 0


# ─────────────────────────────────────────────
# Test: 整合 - Playwright 頁面載入（headless）
# ─────────────────────────────────────────────

class TestPlaywrightIntegration:
    """
    實際啟動 headless Chromium，確認 Playwright 環境正常。
    不需要登入 Google，只測試瀏覽器本身能正常運作。
    """

    @pytest.mark.asyncio
    async def test_browser_launches(self):
        """Playwright Chromium 應能正常啟動與關閉"""
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            assert browser is not None
            await browser.close()

    @pytest.mark.asyncio
    async def test_page_navigation(self):
        """Playwright 應能開啟頁面並讀取 title"""
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto("https://www.google.com", wait_until="domcontentloaded")
            title = await page.title()
            assert "Google" in title
            await browser.close()

    @pytest.mark.asyncio
    async def test_calendar_page_loads(self):
        """
        前往 Google Calendar 應被重導至登入頁（確認 URL 結構正確）
        不需要真正登入。
        """
        from playwright.async_api import async_playwright
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            page = await browser.new_page()
            await page.goto(
                "https://calendar.google.com/calendar/r",
                wait_until="domcontentloaded"
            )
            # 未登入時應被重導到 accounts.google.com
            assert "google" in page.url.lower()
            await browser.close()
