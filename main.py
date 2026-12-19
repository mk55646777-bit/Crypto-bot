import asyncio, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import os

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ALERT_COINS = ["BTC", "ZEC", "PAXG", "ETH", "SOL"]

def get_price_data(symbol):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT&interval=1h&limit=100"
        r = requests.get(url, timeout=10).json()
        if not isinstance(r, list):
            return None, 0, "ERROR", "-", 0, 0
        closes = [float(x[4]) for x in r]
        volumes = [float(x[5]) for x in r]
        price = closes[-1]
        gains, losses = 0, 0
        for i in range(1, 15):
            d = closes[-i] - closes[-i-1]
            if d > 0: gains += d
            else: losses += -d
        rs = gains / (losses + 0.0001)
        rsi = 100 - (100 / (1 + rs))
        ema_fast = sum(closes[-20:]) / 20
        ema_slow = sum(closes[-50:]) / 50
        trend = "UP" if ema_fast > ema_slow else "DOWN" if ema_fast < ema_slow else "SIDEWAYS"
        vol_ratio = volumes[-1] / (sum(volumes[-20:]) / 20 + 0.0001)
        score = 50
        if trend == "UP": score += 15
        elif trend == "DOWN": score -= 15
        if 45 < rsi < 65: score += 10
        elif rsi > 70: score -= 10
        elif rsi < 30: score += 5
        if vol_ratio > 1: score += 10
        elif vol_ratio < 0.5: score -= 10
        score = max(0, min(100, int(score)))
        signal = "STRONG BUY" if score >= 80 else "BUY" if score >= 65 else "SELL" if score <= 35 else "STRONG SELL" if score <= 20 else "NEUTRAL / WAIT"
        return price, score, signal, trend, round(rsi, 1), round(vol_ratio, 2)
    except:
        return None, 0, "ERROR", "-", 0, 0

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Perfect Bot V5 Live hai ✅\n/analyse BTC - Coin Analyse\n/analyse GOLD - Gold Analyse\n/top - Top Coins Score\nAuto Alert ON hai - Score 80+ ya 20- par khud alert aayega")

async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Coin likho: /analyse BTC")
        return
    coin = context.args[0].upper()
    if coin == "GOLD":
        coin = "PAXG"
    display = "GOLD" if coin == "PAXG" else coin
    price, score, signal, trend, rsi, vol = get_price_data(coin)
    if price is None:
        await update.message.reply_text(f"{display} / Pair nahi mila")
        return
    msg = f"📊 {display}/USDT - 1H\n\n🧠 Intelligence Score: {score}/100 - {signal}\n💰 Price: ${price:,.2f}\n📈 Trend: {trend} | RSI: {rsi}\n📦 Volume: {vol}x Avg\n\nSupport: ${price*0.98:,.2f}\nResistance: ${price*1.02:,.2f}"
    await update.message.reply_text(msg)

async def top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Top coins scan ho rahe hain, 10 sec wait...")
    coins = ["BTC","ZEC","PAXG","ETH","SOL","DOGE","XRP","BNB","LINK","AVAX"]
    results = []
    for c in coins:
        price, score, signal, trend, rsi, vol = get_price_data(c)
        if price:
            name = "GOLD" if c == "PAXG" else c
            results.append((name, score, signal))
    results.sort(key=lambda x: x[1], reverse=True)
    msg = "🏆 TOP COINS - Intelligence Score\n\n"
    for c, s, sig in results:
        msg += f"{c}: {s}/100 - {sig}\n"
    msg += "\nBest wala /analyse karke detail dekh lo"
    await update.message.reply_text(msg)

async def auto_alert(context: ContextTypes.DEFAULT_TYPE):
    for coin in ALERT_COINS:
        price, score, signal, trend, rsi, vol = get_price_data(coin)
        name = "GOLD" if coin == "PAXG" else coin
        if score >= 80:
            await context.bot.send_message(chat_id=context.job.chat_id, text=f"🚨 ALERT: {name} Score {score}/100 - STRONG BUY\nPrice: ${price:,.2f} | RSI: {rsi} | Volume: {vol}x")
        elif score <= 20:
            await context.bot.send_message(chat_id=context.job.chat_id, text=f"🚨 ALERT: {name} Score {score}/100 - STRONG SELL\nPrice: ${price:,.2f} | RSI: {rsi} | Volume: {vol}x")

async def start_alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    context.job_queue.run_repeating(auto_alert, interval=3600, first=10, chat_id=chat_id, name=str(chat_id))
    await update.message.reply_text("✅ Auto Alert ON ho gaya! BTC, ZEC, GOLD, ETH, SOL har 1 ghante me check hoga.")

if __name__ == "__main__":
    print("Perfect Bot V5 starting...")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyse", analyse))
    app.add_handler(CommandHandler("top", top))
    app.add_handler(CommandHandler("alert_on", start_alert))
    app.run_polling()
