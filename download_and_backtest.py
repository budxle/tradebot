"""
Script to download real historical XAU/USD (Gold) data and run comprehensive backtests.
"""
import urllib.request
import json
import csv
import os
import sys
from datetime import datetime

# Set up paths
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from backend.app.backtesting.engine import BacktestEngine
from backend.app.technical_analysis.engine import technical_engine

DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)

CSV_PATH = os.path.join(DATA_DIR, "xauusd_stooq.csv")
YAHOO_HOURLY_PATH = os.path.join(DATA_DIR, "gold_hourly_yahoo.json")

def download_stooq_data():
    """Downloads daily historical data for XAUUSD from Stooq (decades of data)."""
    url = "https://stooq.com/q/d/l/?s=xauusd&i=d"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    print(f"Downloading historical daily data from Stooq: {url} ...")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
            with open(CSV_PATH, "w", encoding="utf-8") as f:
                f.write(content)
        print(f"Saved Stooq data to {CSV_PATH} ({len(content.splitlines())} rows).")
        return True
    except Exception as e:
        print(f"Failed to download from Stooq: {e}")
        return False

def download_yahoo_hourly_data():
    """Downloads 1-hour candles for Gold Futures (GC=F) from Yahoo Finance (up to 730 days)."""
    url = "https://query1.finance.yahoo.com/v8/finance/chart/GC=F?range=730d&interval=1h"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    print(f"Downloading historical 1H data from Yahoo Finance: {url} ...")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            content = resp.read().decode("utf-8")
            with open(YAHOO_HOURLY_PATH, "w", encoding="utf-8") as f:
                f.write(content)
        print(f"Saved Yahoo Finance 1H data to {YAHOO_HOURLY_PATH}.")
        return True
    except Exception as e:
        print(f"Failed to download from Yahoo Finance: {e}")
        return False

def parse_stooq_candles():
    if not os.path.exists(CSV_PATH):
        return []
    candles = []
    with open(CSV_PATH, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                date = row["Date"]
                op = float(row["Open"])
                hi = float(row["High"])
                lo = float(row["Low"])
                cl = float(row["Close"])
                candles.append({
                    "time": date,
                    "open": op,
                    "high": hi,
                    "low": lo,
                    "close": cl,
                    "tick_volume": 1000
                })
            except Exception:
                continue
    # Stooq is usually sorted chronologically; verify and sort if needed
    candles.sort(key=lambda x: x["time"])
    return candles

def parse_yahoo_hourly_candles():
    if not os.path.exists(YAHOO_HOURLY_PATH):
        return []
    try:
        with open(YAHOO_HOURLY_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        result = data["chart"]["result"][0]
        timestamps = result["timestamp"]
        quote = result["indicators"]["quote"][0]
        opens = quote["open"]
        highs = quote["high"]
        lows = quote["low"]
        closes = quote["close"]
        volumes = quote.get("volume", [1000]*len(timestamps))

        candles = []
        for i in range(len(timestamps)):
            if None in (opens[i], highs[i], lows[i], closes[i]):
                continue
            candles.append({
                "time": datetime.fromtimestamp(timestamps[i]).isoformat(),
                "open": round(float(opens[i]), 2),
                "high": round(float(highs[i]), 2),
                "low": round(float(lows[i]), 2),
                "close": round(float(closes[i]), 2),
                "tick_volume": int(volumes[i] or 1000)
            })
        candles.sort(key=lambda x: x["time"])
        return candles
    except Exception as e:
        print(f"Error parsing Yahoo hourly: {e}")
        return []

def main():
    # Attempt downloads
    stooq_ok = download_stooq_data()
    yahoo_ok = download_yahoo_hourly_data()

    engine = BacktestEngine(initial_capital=10000.0, spread_pips=0.30, risk_per_trade_pct=0.5)

    print("\n" + "="*70)
    print(" 📊 RISULTATI DEL BACKTEST SU DATI REALI STORICI XAU/USD (ORO)")
    print("="*70)

    # 1. Backtest su dati orari (1H) Yahoo Finance (GC=F)
    hourly_candles = parse_yahoo_hourly_candles()
    if hourly_candles:
        print(f"\n▶ TEST 1: Candele 1-Ora (1H) Real Market Data (Ultime {len(hourly_candles)} ore / ~2 anni)")
        print(f"  Periodo: da {hourly_candles[0]['time'][:10]} a {hourly_candles[-1]['time'][:10]}")
        print(f"  Prezzo iniziale: ${hourly_candles[0]['close']} → Prezzo finale: ${hourly_candles[-1]['close']}")
        res_1h = engine.run_backtest(hourly_candles)
        print_results(res_1h)
    else:
        print("\n[!] Dati orari Yahoo non disponibili.")

    # 2. Backtest su dati giornalieri (Daily) Stooq
    daily_candles = parse_stooq_candles()
    if daily_candles:
        # Full historical
        print(f"\n▶ TEST 2: Candele Giornaliere (Daily) su Storico Completo ({len(daily_candles)} giorni)")
        print(f"  Periodo: da {daily_candles[0]['time']} a {daily_candles[-1]['time']}")
        print(f"  Prezzo iniziale: ${daily_candles[0]['close']} → Prezzo finale: ${daily_candles[-1]['close']}")
        res_full = engine.run_backtest(daily_candles)
        print_results(res_full)

        # Ultimi 5 anni (2021 - 2026)
        recent_candles = [c for c in daily_candles if c["time"] >= "2021-01-01"]
        if recent_candles:
            print(f"\n▶ TEST 3: Candele Giornaliere (Daily) - Ultimi 5 Anni (Mercato Recente)")
            print(f"  Periodo: da {recent_candles[0]['time']} a {recent_candles[-1]['time']} ({len(recent_candles)} giorni)")
            res_recent = engine.run_backtest(recent_candles)
            print_results(res_recent)

def print_results(res):
    if "error" in res:
        print("  Errore:", res["error"])
        return
    print(f"  Capitale Iniziale : ${res['initial_capital']:,.2f}")
    print(f"  Capitale Finale   : ${res['final_capital']:,.2f}")
    print(f"  Net Profit        : ${res['net_profit']:+,.2f} ({res['return_pct']:+.2f}%)")
    print(f"  Operazioni Totali : {res['total_trades']}")
    print(f"  Operazioni Vinte  : {res['winning_trades']}")
    print(f"  Operazioni Perse  : {res['losing_trades']}")
    print(f"  🎯 WIN RATE        : {res['win_rate']:.2f}%")
    print(f"  Profit Factor     : {res['profit_factor']:.2f}")
    print(f"  Max Drawdown      : {res['max_drawdown_pct']:.2f}%")
    print(f"  Sharpe Ratio      : {res['sharpe_ratio']:.2f}")
    print(f"  Sortino Ratio     : {res['sortino_ratio']:.2f}")
    print(f"  Max Perdite Consec: {res['max_consecutive_losses']}")
    print(f"  Profitto Medio Win: ${res['avg_win']:,.2f}")
    print(f"  Perdita Media Loss: ${res['avg_loss']:,.2f}")
    rr_effettivo = round(res['avg_win'] / res['avg_loss'], 2) if res['avg_loss'] > 0 else 0
    print(f"  Rapporto R:R Reale: 1:{rr_effettivo}")

if __name__ == "__main__":
    main()
