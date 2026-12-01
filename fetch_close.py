"""[GitHub 端] 查詢 watchlist.yml 內股票的收盤價與漲跌幅。

輸出：
- data/latest.csv   最新一個交易日的收盤價（本機分析報表讀這個檔）
- data/history.csv  每日累積紀錄
- GitHub Actions Summary 表格、可選 Telegram 推播
"""

from __future__ import annotations

import csv
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

import requests
import yaml
import yfinance as yf

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
LATEST_CSV = DATA_DIR / "latest.csv"
HISTORY_CSV = DATA_DIR / "history.csv"
TW_TZ = timezone(timedelta(hours=8))

FIELDS = ["date", "symbol", "code", "name", "close", "prev_close", "change", "change_pct"]


def load_watchlist() -> list[dict]:
    data = yaml.safe_load((ROOT / "watchlist.yml").read_text(encoding="utf-8"))
    stocks = (data or {}).get("stocks") or []
    if not stocks:
        sys.exit("watchlist.yml 沒有任何股票")
    return stocks


def load_history_closes() -> dict[str, list[tuple[str, float]]]:
    """history.csv 中每檔股票的 (日期, 收盤價)，依日期排序。"""
    out: dict[str, list[tuple[str, float]]] = {}
    if HISTORY_CSV.exists():
        with HISTORY_CSV.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row.get("close"):
                    out.setdefault(row["symbol"], []).append((row["date"], float(row["close"])))
    for v in out.values():
        v.sort()
    return out


def apply_prev_close(r: dict, history: dict[str, list[tuple[str, float]]]) -> dict:
    """昨收優先用 history.csv 內前一個交易日的收盤價。

    Yahoo Finance 偶爾會漏掉某一天的資料，直接用它的倒數第二筆會拿到更早的價格
    （例：2026-12-01 的 006208 拿到 11/27 的 208.00，而非 11/30 的 217.35）。
    """
    earlier = [c for d, c in history.get(r["symbol"], []) if d < r["date"]]
    prev = earlier[-1] if earlier else r["prev_close"]
    change = r["close"] - prev if prev else None
    r["prev_close"] = None if prev is None else round(prev, 4)
    r["change"] = None if change is None else round(change, 4)
    r["change_pct"] = None if change is None else round(change / prev * 100, 2)
    return r


def fetch_one(s: dict) -> dict | None:
    symbol = str(s["symbol"]).strip()
    hist = yf.Ticker(symbol).history(period="10d", auto_adjust=False).dropna(subset=["Close"])
    if hist.empty:
        print(f"[警告] {symbol} 查無資料", file=sys.stderr)
        return None
    close = float(hist.iloc[-1]["Close"])
    prev = float(hist.iloc[-2]["Close"]) if len(hist) >= 2 else None
    change = close - prev if prev else None
    return {
        "date": hist.index[-1].strftime("%Y-%m-%d"),
        "symbol": symbol,
        "code": symbol.split(".")[0],
        "name": s.get("name", symbol),
        "close": round(close, 4),
        "prev_close": None if prev is None else round(prev, 4),
        "change": None if change is None else round(change, 4),
        "change_pct": None if change is None else round(change / prev * 100, 2),
    }


def fmt(v, digits=2, sign=False) -> str:
    if v is None:
        return "-"
    return f"{v:+,.{digits}f}" if sign else f"{v:,.{digits}f}"


def build_report(rows: list[dict], run_time: datetime) -> str:
    lines = [
        f"# 📈 收盤價 {run_time:%Y-%m-%d}",
        "",
        f"查詢時間：{run_time:%Y-%m-%d %H:%M} (台北)",
        "",
        "| 代號 | 名稱 | 收盤日 | 收盤價 | 漲跌 | 漲跌% |",
        "|---|---|---|---:|---:|---:|",
    ]
    for r in rows:
        lines.append(f"| {r['code']} | {r['name']} | {r['date']} | {fmt(r['close'])} "
                     f"| {fmt(r['change'], sign=True)} | {fmt(r['change_pct'], sign=True)}% |")
    return "\n".join(lines) + "\n"


def build_message(rows: list[dict], run_time: datetime) -> str:
    out = [f"📈 收盤價 {run_time:%Y-%m-%d}"]
    out += [f"{r['name']}({r['code']}) {fmt(r['close'])} ({fmt(r['change_pct'], sign=True)}%)"
            for r in rows]
    return "\n".join(out)


def clean(r: dict) -> dict:
    return {k: ("" if r[k] is None else r[k]) for k in FIELDS}


def write_csvs(rows: list[dict]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with LATEST_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(clean(r) for r in rows)

    existing: dict[tuple, dict] = {}
    if HISTORY_CSV.exists():
        with HISTORY_CSV.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                existing[(row["date"], row["symbol"])] = {k: row.get(k, "") for k in FIELDS}
    for r in rows:  # 同一天重跑時覆蓋，不重複
        existing[(r["date"], r["symbol"])] = clean(r)
    with HISTORY_CSV.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for key in sorted(existing):
            w.writerow(existing[key])


def notify_telegram(text: str) -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not (token and chat_id):
        return
    resp = requests.post(f"https://api.telegram.org/bot{token}/sendMessage",
                         data={"chat_id": chat_id, "text": text}, timeout=20)
    print("已推播到 Telegram" if resp.ok else f"[警告] Telegram 推播失敗：{resp.status_code} {resp.text}")


def main() -> None:
    run_time = datetime.now(TW_TZ)
    history = load_history_closes()
    rows = [apply_prev_close(r, history) for s in load_watchlist() if (r := fetch_one(s))]
    if not rows:
        sys.exit("所有股票都查詢失敗")

    report = build_report(rows, run_time)
    print(report)
    if os.environ.get("SAVE_DATA", "true").lower() == "true":
        write_csvs(rows)

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(report)

    notify_telegram(build_message(rows, run_time))


if __name__ == "__main__":
    main()
