# v3 perfect bot
import os, requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
BASE = "https://api.binance.com"

def get_json(url):
    try:
        r = requests.get(url, timeout=10)
        return r.json()
    except:
        return None

def get_klines(symbol, interval="15m", limit=100):
    data = get_json(f"{BASE}/api/v3/klines?symbol={symbol}&interval={interval}&limit={limit}")
    if not data: return []
    out=[]
    for k in data:
        out.append({"open":float(k[1]),"high":float(k[2]),"low":float(k[3]),"close":float(k[4]),"vol":float(k[5]),"taker_buy":float(k[9])})
    return out

def ema(prices, period):
    if len(prices)<period: return prices[-1]
    k=2/(period+1); e=prices[0]
    for p in prices[1:]: e=p*k+e*(1-k)
    return e

def rsi(prices, period=14):
    if len(prices)<period+1: return 50
    gains=[]; losses=[]
    for i in range(1,len(prices)):
        d=prices[i]-prices[i-1]
        gains.append(max(d,0)); losses.append(max(-d,0))
    ag=sum(gains[-period:])/period; al=sum(losses[-period:])/period
    if al==0: return 100
    rs=ag/al; return 100-(100/(1+rs))

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("🤖 Perfect Bot Live hai ✅\n\nUse karo:\n/analyse BTC\n/analyse ETH\n/analyse SOL")

async def analyse(update: Update, context: ContextTypes.DEFAULT_TYPE):
    coin = context.args[0].upper() if context.args else "BTC"
    symbol = coin+"USDT"
    klines = get_klines(symbol)
    if not klines:
        await update.message.reply_text("Coin nahi mila, jaise /analyse BTC likho")
        return
    closes=[k["close"] for k in klines]
    price=closes[-1]
    e20=ema(closes,20); e50=ema(closes,50)
    r=rsi(closes)
    # Support / Resistance - last 50 candles high/low
    highs=[k["high"] for k in klines[-50:]]; lows=[k["low"] for k in klines[-50:]]
    res=max(highs); sup=min(lows)
    # Volume analysis
    vols=[k["vol"] for k in klines]
    avg_vol=sum(vols[-20:-1])/19 if len(vols)>20 else 1
    curr_vol=vols[-1]; vol_ratio=curr_vol/avg_vol if avg_vol else 1
    vol_txt="🔥 HIGH - Real Move" if vol_ratio>1.5 else "✅ Normal" if vol_ratio>0.8 else "⚠️ LOW - Fake ho sakta hai"
    # Buyer vs Seller - Taker Buy Volume
    taker=sum(k["taker_buy"] for k in klines[-10:]); total=sum(k["vol"] for k in klines[-10:])
    buy_pct=(taker/total*100) if total else 50
    sell_pct=100-buy_pct
    buyer_txt="🟢 BUYERS Active" if buy_pct>55 else "🔴 SELLERS Active" if buy_pct<45 else "⚖️ Barabar"
    # Order Book
    ob=get_json(f"{BASE}/api/v3/depth?symbol={symbol}&limit=20")
    bid_vol=sum(float(b[1]) for b in ob["bids"]) if ob else 0
    ask_vol=sum(float(a[1]) for a in ob["asks"]) if ob else 0
    ob_buy=(bid_vol/(bid_vol+ask_vol)*100) if (bid_vol+ask_vol) else 50
    # Funding + OI
    prem=get_json(f"{BASE}/fapi/v1/premiumIndex?symbol={symbol}")
    funding=float(prem["lastFundingRate"])*100 if prem and "lastFundingRate" in prem else 0
    oi_data=get_json(f"{BASE}/fapi/v1/openInterest?symbol={symbol}")
    oi=float(oi_data["openInterest"]) if oi_data and "openInterest" in oi_data else 0
    # Score
    score=50
    if price>e20: score+=10
    if price>e50: score+=10
    if buy_pct>55: score+=10
    if vol_ratio>1.2: score+=10
    if ob_buy>55: score+=5
    if funding<0.05: score+=5
    score=min(95,max(10,score))
    verdict="🔥 STRONG BUY" if score>=75 else "🟢 BUY" if score>=60 else "⚠️ WAIT" if score>=45 else "🔴 SELL / AVOID"
    trend="BULLISH 🟢" if price>e20>e50 else "BEARISH 🔴" if price<e20<e50 else "SIDEWAYS ⚖️"
    msg=f"""📊 {symbol} - 15m | Price: {price:,.2f}

🧠 Intelligence Score: {score}/100 - {verdict}
Trend: {trend} | RSI: {r:.1f}

🛡️ Support: {sup:,.2f} ({((price-sup)/price*100):.2f}% neeche)
🚧 Resistance: {res:,.2f} ({((res-price)/price*100):.2f}% upar)

📦 Volume: {vol_ratio:.2f}x Avg - {vol_txt}
👥 Buyer vs Seller (Last 10 candles):
Buyers: {buy_pct:.1f}% | Sellers: {sell_pct:.1f}% - {buyer_txt}

📖 Order Book:
Buy Orders: {ob_buy:.1f}% | Sell Orders: {100-ob_buy:.1f}%
{ "🟢 Buy Wall Strong - Price up ja sakta hai" if ob_buy>55 else "🔴 Sell Wall Strong - Upar jana mushkil" if ob_buy<45 else "⚖️ Order Book Balanced" }

💰 Smart Money:
Funding: {funding:.4f}% | OI: {oi:,.0f}
{ "⚠️ Funding High - Long wale phanse hain" if funding>0.05 else "✅ Funding Normal" }
"""
    await update.message.reply_text(msg)

if __name__=="__main__":
    app=ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("analyse", analyse))
    print("Bot started")
    app.run_polling()
