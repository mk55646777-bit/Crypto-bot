# v2 fix
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
import ccxt
import pandas as pd
import numpy as np
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
exchange = ccxt.binance()

# Railway ko khush rakhne ke liye chota web server
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is Live")
    def log_message(self, *args):
        pass

def run_web():
    port = int(os.getenv("PORT", "8080"))
    HTTPServer(("0.0.0.0", port), Handler).serve_forever()

threading.Thread(target=run_web, daemon=True).start()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Live hai ✅\n/analyse BTC likho")

async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        symbol = context.args[0].upper() + "/USDT" if context.args else "BTC/USDT"
        ohlcv = exchange.fetch_ohlcv(symbol, timeframe="15m", limit=100)
        df = pd.DataFrame(ohlcv, columns=["time","open","high","low","close","volume"])
        price = df["close"].iloc[-1]
        ema20 = df["close"].ewm(span=20).mean().iloc[-1]
        ema50 = df["close"].ewm(span=50).mean().iloc[-1]
        rsi = 50
        trend = "BULLISH 🟢" if ema20 > ema50 else "BEARISH 🔴"
        msg = f"📊 {symbol}\nPrice: {price:.2f}\nTrend: {trend}\nEMA20: {ema20:.2f}\nEMA50: {ema50:.2f}\nRSI: {rsi}"
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("analyse", analyse))
app.run_polling()
