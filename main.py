import asyncio, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
import os

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ALERT_COINS = ["BTC", "ZEC", "PAXG", "ETH", "SOL"]

def get_klines(symbol, interval):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT&interval={interval}&limit=100"
        r = requests.get(url, timeout=10).json()
        if not isinstance(r, list) or len(r) < 50:
            return None
        closes = [float(x[4]) for x in r]
        highs = [float(x[2]) for x in r]
        lows = [float(x[3]) for x in r]
        volumes = [float(x[5]) for x in r]
        return closes, highs, lows, volumes
    except:
        return None

def get_funding(symbol):
    try:
        url = f"https://fapi.binance.com/fapi/v1/fundingRate?symbol={symbol}USDT&limit=1"
        r = requests.get(url, timeout=10).json()
        if isinstance(r, list) and len(r) > 0:
            return float(r[0]['fundingRate']) * 100
        return 0
    except:
        return 0

def get_oi(symbol):
    try:
        url = f"https://fapi.binance.com/fapi/v1/openInterest?symbol={symbol}USDT"
        r = requests.get(url, timeout=10).json()
        if isinstance(r, dict) and 'openInterest' in r:
            return float(r['openInterest'])
        return 0
    except:
        return 0

def analyse_coin(symbol, interval):
    data = get_klines(symbol, interval)
    if not data:
        return None
    closes, highs, lows, volumes = data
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
    trend = "BULLISH 🟢" if ema_fast > ema_slow else "BEARISH 🔴" if ema_fast < ema_slow else "SIDEWAYS ⚪"
    vol_ratio = volumes[-1] / (sum(volumes[-20:]) / 20 + 0.0001)
    funding = get_funding(symbol)
    oi = get_oi(symbol)
    smart = "WHALE BUYING 🐋" if vol_ratio > 1.5 and ema_fast > ema_slow else "WHALE SELLING 🐋" if vol_ratio > 1.5 and ema_fast < ema_slow else "SMART MONEY ACTIVE 👀" if vol_ratio > 1.2 else "NO SMART MONEY 😴"
    support = min(lows[-50:])
    resistance = max(highs[-50:])
    support_prev = min(lows[-50:-1]) if len(lows) > 50 else support
    resistance_prev = max(highs[-50:-1]) if len(highs) > 50 else resistance
    liquidity = "NONE"
    if lows[-2] < support_prev and closes[-1] > support_prev:
        liquidity = "LIQ GRAB BUY 💧"
    elif highs[-2] > resistance_prev and closes[-1] < resistance_prev:
        liquidity = "LIQ GRAB SELL 💧"
    # Liquidity Prices - Buy side neeche, Sell side upar
    buy_liq_price = min(lows[-20:]) - (price * 0.001)
    sell_liq_price = max(highs[-20:]) + (price * 0.001)
    score = 50
    if ema_fast > ema_slow: score += 15
    elif ema_fast < ema_slow: score -= 15
    if 45 < rsi < 65: score += 10
    elif rsi > 70: score -= 10
    elif rsi < 30: score += 5
    if vol_ratio > 1: score += 10
    elif vol_ratio < 0.5: score -= 10
    if funding < 0: score += 5
    elif funding > 0.05: score -= 5
    if abs(price - support) / price < 0.005 and ema_fast > ema_slow:
        score += 10
    if abs(price - resistance) / price < 0.005 and ema_fast < ema_slow:
        score += 10
    if liquidity == "LIQ GRAB BUY 💧" and ema_fast > ema_slow:
        score += 10
    if liquidity == "LIQ GRAB SELL 💧" and ema_fast < ema_slow:
        score += 10
    score = max(0, min(100, int(score)))
    signal = "STRONG BUY" if score >= 80 else "BUY" if score >= 65 else "STRONG SELL" if score <= 20 else "SELL" if score <= 35 else "NEUTRAL / WAIT"
    confidence = "HIGH" if score >= 75 or score <= 25 else "MEDIUM" if score >= 60 or score <= 40 else "LOW"
    if "BUY" in signal:
        entry = price
        sl = price * 0.995
        tp1 = price * 1.01
        tp2 = price * 1.02
    elif "SELL" in signal:
        entry = price
        sl = price * 1.005
        tp1 = price * 0.99
        tp2 = price * 0.98
    else:
        entry = price
        sl = price * 0.995
        tp1 = price * 1.01
        tp2 = price * 1.02
    return price, score, signal, trend, rsi, vol_ratio, funding, oi, smart, confidence, entry, sl, tp1, tp2, support, resistance, liquidity, buy_liq_price, sell_liq_price

def backtest_coin(symbol, interval):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}USDT&interval={interval}&limit=200"
        r = requests.get(url, timeout=15).json()
        if not isinstance(r, list) or len(r) < 80:
            return None
        closes = [float(x[4]) for x in r]
        highs = [float(x[2]) for x in r]
        lows = [float(x[3]) for x in r]
        wins = 0
        losses = 0
        total = 0
        for i in range(50, len(closes)-10):
            ema_f = sum(closes[i-20:i]) / 20
            ema_s = sum(closes[i-50:i]) / 50
            g, l = 0, 0
            for j in range(i-14, i):
                d = closes[j] - closes[j-1]
                if d > 0: g += d
                else: l += -d
            rs = g / (l + 0.0001)
            rsi = 100 - (100 / (1 + rs))
            support = min(lows[i-50:i])
            resistance = max(highs[i-50:i])
            price = closes[i]
            liq_buy = lows[i-1] < min(lows[i-50:i-1]) and price > min(lows[i-50:i-1])
            liq_sell = highs[i-1] > max(highs[i-50:i-1]) and price < max(highs[i-50:i-1])
            score = 50
            if ema_f > ema_s: score += 15
            elif ema_f < ema_s: score -= 15
            if 45 < rsi < 65: score += 10
            elif rsi > 70: score -= 10
            elif rsi < 30: score += 5
            if abs(price - support) / price < 0.005 and ema_f > ema_s: score += 10
            if abs(price - resistance) / price < 0.005 and ema_f < ema_s: score += 10
            if liq_buy and ema_f > ema_s: score += 10
            if liq_sell and ema_f < ema_s: score += 10
            if score >= 65:
                entry = closes[i]
                sl = entry * 0.995
                tp = entry * 1.01
                is_buy = True
            elif score <= 35:
                entry = closes[i]
                sl = entry * 1.005
                tp = entry * 0.99
                is_buy = False
            else:
                continue
            total += 1
            result = "NONE"
            for k in range(i+1, min(i+51, len(closes))):
                if is_buy:
                    if lows[k] <= sl:
                        result = "LOSS"
                        break
                    if highs[k] >= tp:
                        result = "WIN"
                        break
                else:
                    if highs[k] >= sl:
                        result = "LOSS"
                        break
                    if lows[k] <= tp:
                        result = "WIN"
                        break
            if result == "WIN":
                wins += 1
            elif result == "LOSS":
                losses += 1
        decided = wins + losses
        win_rate = (wins / decided * 100) if decided > 0 else 0
        return decided, wins, losses, round(win_rate, 1)
    except:
        return None

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Perfect Bot V4+ Live hai ✅\n\n/analyse BTC - 1H Detail\n/analyse BTC 15m - 15m Detail\n/analyse GOLD 1h - Gold Detail\n/analyse GOLD 4h - Gold 4H\n/backtest GOLD 1h - Backtest Win Rate\n/top - Top Coins\n/alert_on - Auto Alert ON\n\nTimeframe: 15m, 1h, 4h, 1d")

async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Coin likho: /analyse BTC 1h\nExample: /analyse GOLD 4h")
        return
    coin = context.args[0].upper()
    interval = context.args[1].lower() if len(context.args) > 1 else "1h"
    if interval not in ["15m", "1h", "4h", "1d"]:
        interval = "1h"
    if coin == "GOLD":
        coin = "PAXG"
    display = "GOLD" if coin == "PAXG" else coin
    res = analyse_coin(coin, interval)
    if not res:
        await update.message.reply_text(f"{display} / Pair nahi mila")
        return
    price, score, signal, trend, rsi, vol, funding, oi, smart, confidence, entry, sl, tp1, tp2, support, resistance, liquidity, buy_liq, sell_liq = res
    msg = f"📊 {display}USDT - {interval}\n\n🎯 Signal: {signal}\n🧠 Score: {score}/100\n🔥 Confidence: {confidence}\n📈 Trend: {trend}\n💰 Price: ${price:,.2f}\n\n🎯 Entry: ${entry:,.2f}\n🛑 Stop Loss: ${sl:,.2f}\n✅ Take Profit 1: ${tp1:,.2f}\n✅ Take Profit 2: ${tp2:,.2f}\n\n📊 RSI: {rsi:.1f}\n📦 Volume: {vol:.2f}x Avg\n🧠 Smart Money: {smart}\n💸 Funding Rate: {funding}%\n📊 Open Interest: {oi:,.0f}\n\n🧱 Support: ${support:,.2f}\n🧱 Resistance: ${resistance:,.2f}\n💧 Liquidity: {liquidity}\n🔵 Buy Liq Price: ${buy_liq:,.2f} (neeche - Buyer yahan hain)\n🔴 Sell Liq Price: ${sell_liq:,.2f} (upar - Seller yahan hain)"
    await update.message.reply_text(msg)

async def backtest(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("Coin likho: /backtest GOLD 1h")
        return
    coin = context.args[0].upper()
    interval = context.args[1].lower() if len(context.args) > 1 else "1h"
    if interval not in ["15m", "1h", "4h", "1d"]:
        interval = "1h"
    if coin == "GOLD":
        coin = "PAXG"
    display = "GOLD" if coin == "PAXG" else coin
    await update.message.reply_text(f"🔍 {display} {interval} ka backtest ho raha hai, 10 sec wait...")
    res = backtest_coin(coin, interval)
    if not res:
        await update.message.reply_text("Backtest data nahi mila")
        return
    total, wins, losses, win_rate = res
    verdict = "✅ Strategy ACHI hai, use kar sakte ho" if win_rate >= 60 else "⚠️ Strategy MEDIUM hai, chota risk lo" if win_rate >= 45 else "❌ Strategy WEAK hai, is coin/timeframe par mat lo"
    msg = f"📊 BACKTEST - {display} {interval}\n\nTotal Signals: {total}\n✅ TP Hit (Win): {wins}\n❌ SL Hit (Loss): {losses}\n🏆 Win Rate: {win_rate}%\n\n{verdict}"
    await update.message.reply_text(msg)

async def top(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🔍 Top coins scan ho rahe hain, 10 sec wait...")
    coins = ["BTC","ZEC","PAXG","ETH","SOL","DOGE","XRP","BNB","LINK","AVAX"]
    results = []
    for c in coins:
        res = analyse_coin(c, "1h")
        if res:
            name = "GOLD" if c == "PAXG" else c
            results.append((name, res[1], res[2]))
    results.sort(key=lambda x: x[1], reverse=True)
    msg = "🏆 TOP COINS - Intelligence Score\n\n"
    for c, s, sig in results:
        msg += f"{c}: {s}/100 - {sig}\n"
    await update.message.reply_text(msg)

async def auto_alert(context: ContextTypes.DEFAULT_TYPE):
    for coin in ALERT_COINS:
        res = analyse_coin(coin, "1h")
        if not res:
            continue
        price, score, signal, trend, rsi, vol, funding, oi, smart, confidence, entry, sl, tp1, tp2, support, resistance, liquidity, buy_liq, sell_liq = res
        name = "GOLD" if coin == "PAXG" else coin
        if score >= 80:
            await context.bot.send_message(chat_id=context.job.chat_id, text=f"🚨 ALERT: {name} Score {score}/100 - STRONG BUY\nPrice: ${price:,.2f} | Entry: ${entry:,.2f} | SL: ${sl:,.2f} | TP1: ${tp1:,.2f}\nSupport: ${support:,.2f} | Buy Liq: ${buy_liq:,.2f} | Liq: {liquidity}\n{smart} | Funding: {funding}%")
        elif score <= 20:
            await context.bot.send_message(chat_id=context.job.chat_id, text=f"🚨 ALERT: {name} Score {score}/100 - STRONG SELL\nPrice: ${price:,.2f} | Entry: ${entry:,.2f} | SL: ${sl:,.2f} | TP1: ${tp1:,.2f}\nResistance: ${resistance:,.2f} | Sell Liq: ${sell_liq:,.2f} | Liq: {liquidity}\n{smart} | Funding: {funding}%")

async def start_alert(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    context.job_queue.run_repeating(auto_alert, interval=3600, first=10, chat_id=chat_id, name=str(chat_id))
    await update.message.reply_text("✅ Auto Alert ON ho gaya! BTC, ZEC, GOLD, ETH, SOL har 1 ghante me check hoga.")

if __name__ == "__main__":
    print("Perfect Bot V4+ starting...")
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyse", analyse))
    app.add_handler(CommandHandler("backtest", backtest))
    app.add_handler(CommandHandler("top", top))
    app.add_handler(CommandHandler("alert_on", start_alert))
    app.run_polling()
