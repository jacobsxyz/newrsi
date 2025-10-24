from binance.client import Client
import pandas as pd
import numpy as np
import time
from datetime import datetime
import requests

# === CONFIGURATION ===
API_KEY = ""  # Optional (public data only)
API_SECRET = ""
RSI_PERIOD = 6
RSI_THRESHOLDS = [85]
TIMEFRAMES = {
    "1h": Client.KLINE_INTERVAL_1HOUR,
    "15m": Client.KLINE_INTERVAL_15MINUTE
}
SCAN_INTERVAL = 300  # seconds (5 minutes)

# === TELEGRAM CONFIG ===
BOT_TOKEN = "8399877633:AAGoH2d5Qz3pJaAKEWB4rHeysfFvLVV5NgI"
CHAT_ID = "6725732331"
def send_telegram_message(message):
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    data = {"chat_id": CHAT_ID, "text": message}
    try:
        requests.post(url, data=data)
        print("📩 Telegram alert sent!")
    except Exception as e:
        print("⚠️ Telegram send error:", e)

# === CONNECT TO BINANCE ===
client = Client(API_KEY, API_SECRET)

# === RSI FUNCTION ===
def calculate_rsi(data, period=6):
    delta = data["close"].diff()
    gain = delta.where(delta > 0, 0)
    loss = -delta.where(delta < 0, 0)

    avg_gain = gain.ewm(alpha=1/period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/period, adjust=False).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50)

# === FETCH FUTURES SYMBOLS (USDT-M PERPETUAL ONLY) ===
print("Fetching Binance USDT-M Futures symbols...")
futures_info = client.futures_exchange_info()
futures_symbols = {
    s["symbol"] for s in futures_info["symbols"]
    if s["contractType"] == "PERPETUAL" and s["quoteAsset"] == "USDT"
}
print(f"✅ Found {len(futures_symbols)} USDT-M futures symbols.\n")

# === MAIN LOOP ===
while True:
    print(f"\n=== Scan started at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ===")

    try:
        tickers = client.futures_ticker()
        price_changes = {
            t["symbol"]: float(t["priceChangePercent"])
            for t in tickers if t["symbol"] in futures_symbols
        }

        top_gainers = sorted(price_changes, key=price_changes.get, reverse=True)[:30]
        print(f"Scanning top 30 futures gainers: {', '.join(top_gainers)}")

        results = []

        for symbol in top_gainers:
            for tf_name, tf_interval in TIMEFRAMES.items():
                try:
                    klines = client.futures_klines(symbol=symbol, interval=tf_interval, limit=100)
                    df = pd.DataFrame(klines, columns=[
                        "timestamp", "open", "high", "low", "close", "volume",
                        "_1", "_2", "_3", "_4", "_5", "_6"
                    ])
                    df["close"] = df["close"].astype(float)
                    df["RSI_6"] = calculate_rsi(df)
                    last_rsi = df["RSI_6"].iloc[-1]

                    for threshold in RSI_THRESHOLDS:
                        if last_rsi > threshold:
                            alert = f"🔥 {symbol} | {tf_name} | RSI = {last_rsi:.2f} (>{threshold})"
                            results.append(alert)
                            print(alert)
                            send_telegram_message(alert)

                except Exception as e:
                    print(f"Error fetching {symbol} ({tf_name}): {e}")
                    continue

            time.sleep(0.25)

        if not results:
            print("\n✅ No RSI alerts this scan.")

    except Exception as e:
        print(f"\n⚠️ Error during scan: {e}")

    print(f"\n⏳ Sleeping for {SCAN_INTERVAL/60:.0f} minutes...\n")
    time.sleep(SCAN_INTERVAL)
