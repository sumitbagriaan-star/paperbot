import json, os, csv, requests
from datetime import datetime, timezone, timedelta

FEE, TDS, SLIP = 0.005, 0.01, 0.002
BASE = os.path.dirname(os.path.abspath(__file__))

def load(name, default=None):
    p = os.path.join(BASE, name)
    if os.path.exists(p):
        return json.load(open(p))
    return default

def trade_stats(name):
    p = os.path.join(BASE, name)
    rows = []
    if os.path.exists(p):
        with open(p, newline="") as f:
            rows = list(csv.DictReader(f))
    sells = [r for r in rows if r["action"].startswith("SELL")]
    pnl = [float(r["pnl"]) for r in sells]
    wins = sum(1 for x in pnl if x > 0)
    return len(sells), wins, len(sells) - wins, sum(pnl)

def get_price():
    try:
        r = requests.get("https://api.coindcx.com/exchange/ticker", timeout=20)
        for t in r.json():
            if t["market"] == "BTCINR":
                return float(t["last_price"])
    except Exception:
        pass
    s2 = load("state2.json", {}) or {}
    return (s2.get("last") or {}).get("coindcx_price")

def value(s, p):
    if not s:
        return None
    if s.get("btc", 0) > 0:
        if not p:
            return None
        return s["btc"] * p * (1 - SLIP) * (1 - FEE - TDS)
    return s.get("cash", 0)

def money(x):
    return "-" if x is None else "Rs " + format(x, ",.0f")

def pct(v):
    return "-" if v is None else format((v - 1000) / 10, "+.1f") + "%"

def status(s):
    if not s:
        return "-"
    return "BTC me (trade khula)" if s.get("btc", 0) > 0 else "Nakad me"

p = get_price()
a, b = load("state.json"), load("state2.json")
va, vb = value(a, p), value(b, p)
na, wa, la, pa = trade_stats("trades.csv")
nb, wb, lb, pb = trade_stats("trades2.csv")
ist = (datetime.now(timezone.utc) + timedelta(hours=5, minutes=30)).strftime("%d %b %H:%M")
last = (b or {}).get("last") or {}
sig = last.get("signal")
sig_txt = {0: "NAKAD me raho", 1: "BITCOIN me raho"}.get(sig, "pata nahi")

lines = [
    "# paperbot (nakli trading, asli paisa nahi)",
    "",
    "Update: " + ist + " IST | CoinDCX BTC bhav: " + money(p),
    "",
    "| | Bot A (3% stop) | Bot B (MA250 signal) |",
    "|---|---|---|",
    "| Shuruaat | Rs 1,000 | Rs 1,000 |",
    "| Abhi ka mulya (bechne par) | " + money(va) + " | " + money(vb) + " |",
    "| Fayda/Nuksan | " + pct(va) + " | " + pct(vb) + " |",
    "| Band trade | " + str(na) + " | " + str(nb) + " |",
    "| Jeete / Hare | " + str(wa) + " / " + str(la) + " | " + str(wb) + " / " + str(lb) + " |",
    "| Band trade ka total pnl | " + format(pa, "+,.0f") + " | " + format(pb, "+,.0f") + " |",
    "| Sthiti | " + status(a) + " | " + status(b) + " |",
    "",
    "Bot B ka signal: **" + sig_txt + "** | MA250: " + money(last.get("ma250"))
    + " | Kharid-rekha: " + money(last.get("buy_line")),
    "",
    "Mulya = abhi bechne par fees, TDS aur slippage kaatkar. 30% income tax shamil nahi.",
]
open(os.path.join(BASE, "README.md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
print("summary updated")
