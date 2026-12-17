import requests, json, os, csv
from datetime import datetime, timezone

AMOUNT = 1000
STOP_PCT = 10
MA_DAYS = 250
BAND = 0.05
FEE, TDS, SLIP = 0.005, 0.01, 0.002

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "state2.json")
LOG = os.path.join(BASE, "trades2.csv")

def coindcx_price():
    r = requests.get("https://api.coindcx.com/exchange/ticker", timeout=20)
    for t in r.json():
        if t["market"] == "BTCINR":
            return float(t["last_price"])
    raise ValueError("BTCINR not found")

def get_signal():
    try:
        import yfinance as yf
        d = yf.download("BTC-INR", period="5y", interval="1d",
                        progress=False, auto_adjust=True)
        c = d["Close"].squeeze().dropna().astype(float).tolist()
        pos, sigs, mas = 0, [], []
        for i in range(len(c)):
            ma = None
            if i >= MA_DAYS - 1:
                ma = sum(c[i - MA_DAYS + 1:i + 1]) / MA_DAYS
                if c[i] > ma * (1 + BAND):
                    pos = 1
                elif c[i] < ma * (1 - BAND):
                    pos = 0
            sigs.append(pos)
            mas.append(ma)
        k = -2 if len(c) > 1 else -1
        return sigs[k], mas[k]
    except Exception as e:
        print("signal error:", e)
        return None, None

def log(row):
    new = not os.path.exists(LOG)
    with open(LOG, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["time", "action", "price", "btc", "money", "pnl"])
        w.writerow(row)

if os.path.exists(STATE):
    s = json.load(open(STATE))
else:
    s = {"cash": AMOUNT, "btc": 0, "entry": 0, "stop": 0, "high": 0,
         "start_cash": AMOUNT, "blocked": False, "last": {}}

p = coindcx_price()
sig, ma = get_signal()
now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")

if s["btc"] == 0:
    if sig == 0:
        s["blocked"] = False
    if sig == 1 and not s["blocked"]:
        entry = p * (1 + SLIP)
        s["start_cash"] = s["cash"]
        s["btc"] = s["cash"] * (1 - FEE) / entry
        s["cash"] = 0
        s["entry"], s["high"] = entry, p
        s["stop"] = entry * (1 - STOP_PCT / 100)
        log([now, "BUY", round(entry), round(s["btc"], 8),
             round(s["start_cash"], 2), 0])
else:
    if p > s["high"]:
        s["high"] = p
        s["stop"] = max(s["stop"], p * (1 - STOP_PCT / 100))
    reason = None
    if p <= s["stop"]:
        reason = "STOP"
        s["blocked"] = True
    elif sig == 0:
        reason = "SIGNAL"
    if reason:
        fill = p * (1 - SLIP)
        money = s["btc"] * fill * (1 - FEE - TDS)
        pnl = money - s["start_cash"]
        log([now, "SELL-" + reason, round(fill), round(s["btc"], 8),
             round(money, 2), round(pnl, 2)])
        s["cash"], s["btc"] = money, 0

s["last"] = {"time": now, "coindcx_price": round(p), "signal": sig,
             "ma250": round(ma) if ma else None,
             "buy_line": round(ma * (1 + BAND)) if ma else None,
             "sell_line": round(ma * (1 - BAND)) if ma else None}
json.dump(s, open(STATE, "w"))
print(now, "price", p, "signal", sig, "holding", s["btc"] > 0)
