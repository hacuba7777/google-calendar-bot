"""
Google Calendar 自動預約機器人 - 設定檔
★ 使用前請修改以下設定 ★
"""

# ── 目標 Google Calendar 網址 ────────────────────────────────
# 填入對方提供的 Google Calendar 預約網址
# 格式：https://calendar.google.com/calendar/u/0/appointments/schedules/...
TARGET_URL = "https://calendar.google.com/calendar/u/0/appointments/schedules/AcZssZ2FXMr1mstrlkmgemzHKjeqj06-0nYB5jBWmcBynF8Op9OcJ9zbv9ff3fI69PJf1C4qjRiONWcC"

# ── 開放時間設定 ─────────────────────────────────────────────
# 格式: "YYYY-MM-DD HH:MM:SS"（24 小時制，台灣時間）
TARGET_DATETIME = "2026-05-10 15:38:46"

# ── 預約人資訊 ───────────────────────────────────────────────
# 填入你自己的姓名與 Email（會自動填入預約表單）
BOOKER_LAST_NAME  = "王"          # 姓氏
BOOKER_FIRST_NAME = "小明"        # 名字
BOOKER_EMAIL      = "your@email.com"   # ← 改成你的 Email

# ── 額外問題的回答 ──────────────────────────────────────────
# 若預約表單有自訂問題（例如「請問預約目的？」），在此填入回答。
# Key = 問題標題的關鍵字（部分符合即可），Value = 回答內容
# 例如: {"預約目的": "課程諮詢", "備註": "無"}
EXTRA_ANSWERS: dict = {
    "預約目的": "課程諮詢",
}

# ── 輪詢設定 ─────────────────────────────────────────────────
# 到達開放時間後，每隔幾秒重新整理一次頁面（秒）
POLL_INTERVAL_SECONDS = 5

# 在開放時間前幾秒開始進入警戒模式（停止長睡眠，開始倒數）
ALERT_BEFORE_SECONDS = 30

# ── Session 儲存路徑（僅需要登入時使用）────────────────────
SESSION_FILE = "google_session.json"

# ── 時區 ─────────────────────────────────────────────────────
TIMEZONE = "Asia/Taipei"

# ── 瀏覽器設定 ───────────────────────────────────────────────
# 設為 True 讓瀏覽器在背景執行（不顯示視窗）
HEADLESS = False
