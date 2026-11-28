import logging
from backend.app.market_data.engine import market_data_engine
from backend.app.strategy_engine.engine import strategy_engine
import json

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("StrategyTester")

def run_realistic_test():
    print("--- Starting Realistic Strategy Test ---")

    # 1. Fetch historical candles (simulated/cached data)
    candles = market_data_engine.get_historical_candles("1H", count=50)
    print(f"Fetched {len(candles)} historical candles for analysis.")

    # 2. Evaluate market using updated StrategyEngine
    # We use the current strategy evaluation logic
    decision = strategy_engine.evaluate_market()

    # 3. Print detailed results (Simulating what the bot would "say")
    print("\n--- Strategy Decision Logs ---")
    ai_eval = decision.get("ai_evaluation", {})
    risk_val = decision.get("risk_validation", {})

    print(f"Source: {decision.get('data_source')}")
    print(f"Price: {decision.get('current_price')}")
    print(f"Donchian Range: {decision.get('donchian_low')} - {decision.get('donchian_high')}")
    print(f"Direction: {ai_eval.get('direction')}")
    print(f"Reasoning: {ai_eval.get('reason')}")
    print(f"Risk Approved: {risk_val.get('approved')}")
    print(f"Risk Reason: {risk_val.get('reason')}")

    if risk_val.get('approved'):
        print(f"Order: {ai_eval.get('direction')} {risk_val.get('calculated_lot_size')} lots")
    else:
        print("Order: NONE (Rejected or WAIT)")

if __name__ == "__main__":
    run_realistic_test()
