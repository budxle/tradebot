import logging
from typing import Dict, Any
from backend.app.agents.base_agent import BaseAgent
from backend.app.risk_manager.engine import risk_manager
from backend.app.market_data.engine import market_data_engine

logger = logging.getLogger(__name__)

class RiskAgent(BaseAgent):
    def __init__(self, api_key: str = ""):
        super().__init__(api_key, "claude-3-5-sonnet-20241022")

    def run(self, context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validates proposed trade setup using deterministic capital preservation rules.
        """
        tech = context.get("tech", {})
        macro = context.get("macro", {})
        account = market_data_engine.get_account_info()
        equity = account.get("equity", 10000.0)

        setup_dir = tech.get("setup_direction", "NONE")
        entry = tech.get("entry_zone", [3660.0, 3660.0])[0]
        sl = tech.get("technical_sl", entry - 10.0)
        tp1 = tech.get("tp1", entry + 20.0)

        risk_dist = abs(entry - sl) if sl != entry else 5.0
        reward_dist = abs(tp1 - entry)
        rr_ratio = round(reward_dist / risk_dist, 2) if risk_dist > 0 else 0.0

        pseudo_signal = {
            "direction": "BUY" if setup_dir == "LONG" else "SELL" if setup_dir == "SHORT" else "WAIT",
            "risk_reward": rr_ratio,
        }

        approved, reason = risk_manager.validate_trade(
            signal=pseudo_signal,
            account_info=account,
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0
        )

        calculated_lots = 0.0
        if approved:
            calculated_lots = risk_manager.calculate_lot_size(
                account_equity=equity,
                entry_price=entry,
                stop_loss=sl
            )

        return {
            "approved": approved,
            "rejection_reason": None if approved else reason,
            "calculated_lots": calculated_lots,
            "risk_amount_usd": round(equity * (risk_manager.risk_per_trade_pct / 100.0), 2),
            "rr_ratio": rr_ratio,
            "adjusted_sl": sl
        }
