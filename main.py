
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
    score = max(0, min(100, int(score)))
    signal = "STRONG BUY" if score >= 80 else "BUY" if score >= 65 else "STRONG SELL" if score <= 20 else "SELL" if score <= 35 else "NEUTRAL / WAIT"
    confidence = "HIGH" if score >= 75 or score <= 25 else "MEDIUM" if score >= 60 or score <= 40 else "LOW"
    if "BUY" in signal:
        entry = price
        sl = price * 0.98
        tp1 = price * 1.02
        tp2 = price * 1.04
    elif "SELL" in signal:
        entry = price
        sl = price * 1.02
        tp1 = price * 0.98
        tp2 = price * 0.96
    else:
        entry = price
        sl = price * 0.98
        tp1 = price * 1.02
        tp2 = price * 1.04
    return price, score, signal, trend, round(rsi, 1), round(vol_ratio, 2), round(funding, 4), oi, smart, confidence, entry, sl, tp1, tp2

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
            score = 50
            if ema_f > ema_s: score += 15
            elif ema_f < ema_s: score -= 15
            if 45 < rsi < 65: score += 10
            elif rsi > 70: score -= 10
            elif rsi < 30: score += 5
            if score >= 65:
                entry = closes[i]
                sl = entry * 0.98
                tp = entry * 1.02
                is_buy = True
            elif score <= 35:
                entry = closes[i]
                sl = entry * 1.02
                tp = entry * 0.98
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
