# 🤖 Google Calendar 自動預約機器人

當 Google Calendar 預約時段在特定時間開放時，這個程式會自動幫你搶到位置。

> 適用於：Google Calendar「預約時段」公開連結（不需要登入 Google）

---

## 📋 功能說明

- ⏰ **自動倒數等待**：設定好開放時間，程式會倒數計時
- 🔄 **自動輪詢重整**：時間到之後自動反覆重整頁面
- 📅 **自動點選日期與時段**：偵測到可預約的時間後自動點選
- 📝 **自動填寫表單**：填入姓名、Email 及其他自訂問題
- 📸 **自動截圖記錄**：每個步驟都會截圖留存

---

## 🖥️ 安裝教學（第一次使用）

### 第一步：安裝 Python

前往 [https://www.python.org/downloads/](https://www.python.org/downloads/) 下載並安裝 Python 3.11 以上版本。

> 安裝時記得勾選 **"Add Python to PATH"**

確認安裝成功：
```bash
python --version
```

---

### 第二步：下載這個專案

點選右上角綠色的 **Code** 按鈕 → **Download ZIP**，解壓縮到任意位置。

或如果你有安裝 Git：
```bash
git clone https://github.com/hacuba7777/google-calendar-bot.git
cd google-calendar-bot
```

---

### 第三步：安裝所需套件

在專案資料夾中開啟終端機（命令提示字元），執行：

```bash
pip install -r requirements.txt
playwright install chromium
```

> `playwright install chromium` 會下載一個自動化用的瀏覽器，約需幾分鐘，請耐心等候。

---

## ⚙️ 使用前設定

用記事本或任何文字編輯器開啟 **`config.py`**，修改以下內容：

```python
# ① 貼上對方提供的 Google Calendar 預約連結
TARGET_URL = "https://calendar.google.com/calendar/u/0/appointments/schedules/..."

# ② 預約開放時間（24 小時制，台灣時間）
TARGET_DATETIME = "2026-05-10 12:00:00"

# ③ 你的姓名與 Email
BOOKER_LAST_NAME  = "王"       # 姓氏
BOOKER_FIRST_NAME = "小明"     # 名字
BOOKER_EMAIL      = "your@email.com"

# ④ 如果表單有額外問題，填在這裡
#    格式：{"問題關鍵字": "你的回答"}
#    不需要的話改成：EXTRA_ANSWERS = {}
EXTRA_ANSWERS = {
    "預約目的": "課程諮詢",
}
```

> **如何找到問題關鍵字？**
> 先手動開啟預約連結，看看表單裡有哪些問題，把問題名稱的關鍵字填進去即可。
> 例如問題是「請問您的預約目的？」，關鍵字就填 `"預約目的"`。

---

## ▶️ 執行程式

設定好 `config.py` 之後，執行：

```bash
python booking_bot.py
```

程式會開啟瀏覽器，你可以看到整個預約過程自動進行。

---

## 📂 檔案說明

| 檔案 | 說明 |
|------|------|
| `config.py` | ⭐ **主要設定檔，使用前必填** |
| `booking_bot.py` | 主程式（不需修改） |
| `requirements.txt` | 所需套件清單 |
| `test_booking.py` | 自動化測試（開發用） |
| `test_live_booking.py` | 實際連線測試（開發用） |
| `create_session.py` | Google 登入工具（私人頁面才需要） |

---

## ❓ 常見問題

**Q：執行後出現亂碼或錯誤字元（Windows）**

在執行前先輸入：
```bash
chcp 65001
python booking_bot.py
```

**Q：程式一直顯示「尚未開放，5 秒後再試」**

正常現象！代表時段還沒開放，程式會持續等待。

**Q：可以讓瀏覽器在背景執行嗎？**

在 `config.py` 中將 `HEADLESS = False` 改為 `HEADLESS = True`。

**Q：時段搶完了但表單沒填完怎麼辦？**

程式會截圖記錄當前狀態，截圖檔名為 `booking_attempt_時間.png`，可以手動完成剩餘步驟。

**Q：可以同時搶多個時段嗎？**

目前版本只會搶第一個可用時段。如果需要搶特定時段，請聯繫開發者。

---

## ⚠️ 注意事項

- 本工具僅供個人合法預約使用，請勿用於大量佔用時段
- `google_session.json` 含有個人登入資訊，**請勿分享或上傳**
- 網站結構如有變動可能需要更新 selector，請回報 Issue

---

## 🛠️ 開發環境

- Python 3.11+
- Playwright (Chromium)
- pytest + pytest-asyncio
