import requests, json, os, csv
from datetime import datetime

COIN = "BTCINR"
AMOUNT = 1000
STOP_LOSS_PCT = 3
TARGET_PCT = 8
FEE, TDS, SLIP = 0.005, 0.01, 0.002

BASE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(BASE, "state.json")
LOG = os.path.join(BASE, "trades.csv")

def live_price():
    r = requests.get("https://api.coindcx.com/exchange/ticker", timeout=20)
    for t in r.json():
        if t["market"] == COIN:
            return float(t["last_price"])
    raise ValueError("market नहीं मिला")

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
    s = {"cash": AMOUNT, "btc": 0, "entry": 0, "stop": 0,
         "high": 0, "start_cash": AMOUNT}

p = live_price()
now = datetime.utcnow().strftime("%Y-%m-%d %H:%M")

if s["btc"] == 0:
    entry = p * (1 + SLIP)
    s["start_cash"] = s["cash"]
    s["btc"] = s["cash"] * (1 - FEE) / entry
    s["cash"] = 0
    s["entry"], s["high"] = entry, p
    s["stop"] = entry * (1 - STOP_LOSS_PCT / 100)
    log([now, "BUY", round(entry), round(s["btc"], 8),
         round(s["start_cash"], 2), 0])
else:
    if p > s["high"]:
        s["high"] = p
        s["stop"] = max(s["stop"], p * (1 - STOP_LOSS_PCT / 100))
    reason = None
    if p <= s["stop"]:
        reason = "STOP"
    elif p >= s["entry"] * (1 + TARGET_PCT / 100):
        reason = "TARGET"
    if reason:
        fill = p * (1 - SLIP)
        money = s["btc"] * fill * (1 - FEE - TDS)
        pnl = money - s["start_cash"]
        log([now, "SELL-" + reason, round(fill), round(s["btc"], 8),
             round(money, 2), round(pnl, 2)])
        s["cash"], s["btc"] = money, 0

json.dump(s, open(STATE, "w"))
print(now, "price", p, "btc", s["btc"], "stop", round(s["stop"]))
