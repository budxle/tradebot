from backend.app.strategy_engine.engine import strategy_engine
from backend.app.market_data.engine import market_data_engine

# Simulate a price crash below Donchian Low
# 1. Update MarketDataEngine with a fake price to force a SELL
market_data_engine.last_real_price = 3500.0

# 2. Re-evaluate
decision = strategy_engine.evaluate_market()

print("\n--- Strategy Decision Logs (FORCED SELL) ---")
ai_eval = decision.get("ai_evaluation", {})
risk_val = decision.get("risk_validation", {})

print(f"Price: {decision.get('current_price')}")
print(f"Direction: {ai_eval.get('direction')}")
print(f"Reasoning: {ai_eval.get('reason')}")
print(f"Risk Approved: {risk_val.get('approved')}")
print(f"Risk Reason: {risk_val.get('reason')}")
