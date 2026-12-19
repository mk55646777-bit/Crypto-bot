import os, ccxt, pandas as pd, numpy as np
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN")
exchange = ccxt.binance({'enableRateLimit': True})

def get_data(symbol="BTC/USDT", timeframe="1h"):
    ohlcv = exchange.fetch_ohlcv(symbol, timeframe, limit=100)
    df = pd.DataFrame(ohlcv, columns=['time','open','high','low','close','volume'])
    return df

def rsi(df, period=14):
    delta = df['close'].diff()
    gain = delta.where(delta>0,0).rolling(period).mean()
    loss = -delta.where(delta<0,0).rolling(period).mean()
    rs = gain/loss
    return 100 - (100/(1+rs))

def analyse(symbol):
    df = get_data(symbol)
    close = df['close'].iloc[-1]
    r = rsi(df).iloc[-1]
    vol = df['volume'].iloc[-1]
    avg_vol = df['volume'].rolling(20).mean().iloc[-1]
    vol_score = 80 if vol > avg_vol*1.5 else 50 if vol > avg_vol else 30
    trend = 70 if df['close'].iloc[-1] > df['close'].rolling(50).mean().iloc[-1] else 30
    momentum = 70 if r > 50 else 30
    score = int((trend*0.4 + vol_score*0.3 + momentum*0.3))
    signal = "STRONG BUY" if score >= 75 else "BUY" if score >= 60 else "NEUTRAL" if score >= 40 else "SELL"
    return f"BTC/USDT - 1H\nPrice: {close:.2f}\nScore: {score}/100 - {signal}\nRSI: {r:.1f}\nVolume: {'High' if vol>avg_vol else 'Low'}\nSL: {close*0.98:.2f} | TP: {close*1.04:.2f}"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Live hai ✅ /analyse BTC likho")

async def analyse_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    coin = context.args[0].upper() if context.args else "BTC"
    try:
        msg = analyse(f"{coin}/USDT")
        await update.message.reply_text(msg)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("analyse", analyse_cmd))
app.run_polling()
