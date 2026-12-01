# Stock Daily Close

```
GitHub Actions（每個交易日 14:17）            Google 試算表（手機 / 電腦）
watchlist.yml ──► fetch_close.py ──► data/latest.csv ──IMPORTDATA──► 收盤價 分頁
                                     data/history.csv              資產 分頁 ← 自己填股數、成本
```

- **GitHub 端**只負責抓收盤價與漲跌幅，不含任何持股數量或成本。
- **持股與成本**放在你自己的 Google 試算表，自動帶入最新收盤價後算出市值、損益與配置，手機開 Google Sheets App 就能看。

## 一、部署 GitHub 端

1. 在 GitHub 建立新 repo `stock-daily-close`，設為 **Public**（Google 試算表才讀得到 CSV；公開的只有股票代號與股價）。
2. 推上這個資料夾：
   ```bash
   git init -b main && git add . && git commit -m "init"
   git remote add origin git@github.com:<你的帳號>/stock-daily-close.git
   git push -u origin main
   ```
3. 到 **Actions** 頁面點 **Daily Stock Close → Run workflow** 手動跑一次，確認 `data/latest.csv` 有更新。
4. 之後每週一到五台北時間 14:17 自動執行（GitHub 排程可能延遲 5～30 分鐘）。

要追蹤的股票寫在 `watchlist.yml`：上市用 `代號.TW`，上櫃用 `代號.TWO`。

## 二、設定 Google 試算表

1. 打開 [Google 試算表](https://sheets.google.com) → 檔案 → 匯入 → 上傳 `持股試算表範本.xlsx` → 「建立新試算表」。
2. 切到 **收盤價** 分頁，全選刪除，在 A1 輸入：
   ```
   =IMPORTDATA("https://raw.githubusercontent.com/<你的帳號>/stock-daily-close/main/data/latest.csv")
   ```
3. 回到 **資產** 分頁，在黃底欄位填 **股數**（1 張 = 1000 股）與 **平均成本**，市值、今日損益、未實現損益、報酬率、佔比會自動算出來。
4. 若匯入後圓餅圖不見了：選取「名稱」與「市值」兩欄 → 插入 → 圖表 → 圓餅圖。

新增股票時，`watchlist.yml` 和試算表的代號欄都要加。

## Telegram 推播（選用）

每天收盤價推到手機：
1. 找 [@BotFather](https://t.me/BotFather) 建立 bot，取得 token
2. 傳訊息給你的 bot，再開 `https://api.telegram.org/bot<TOKEN>/getUpdates` 找到 `chat.id`
3. repo 的 Settings → Secrets and variables → Actions 新增 `TELEGRAM_BOT_TOKEN`、`TELEGRAM_CHAT_ID`

## 本機執行

```bash
pip install -r requirements.txt
python fetch_close.py                 # 抓收盤價、更新 data/
pip install openpyxl
python make_sheet_template.py data/latest.csv 持股試算表範本.xlsx   # 重新產生試算表範本
```
