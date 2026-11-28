"""
RiskManager — Validates trade signals against strict risk management rules.

FIXES applied (2026-11-24):
  - Added data_source guard: rejects live orders on simulated/stale feed.
  - Added drawdown check: rejects if current drawdown exceeds max_drawdown_pct.
  - open_trades_count / daily_trades_count / daily_pnl_pct now expected as REAL values
    (StrategyEngine._get_live_risk_params supplies them from MT5 or local DB).
"""
import logging

logger = logging.getLogger(__name__)

# An order sent to MT5 must be based on the executable broker quote. Yahoo,
# futures and PAXG are useful for research, but can be delayed or represent a
# different instrument; accepting them here risks executing a stale signal.
_EXECUTABLE_SOURCE = "mt5"


def _is_live_source(source: str) -> bool:
    """True only for a quote read from the connected execution terminal."""
    return source.strip().lower() == _EXECUTABLE_SOURCE


class RiskManager:
    def __init__(self):
        self.risk_per_trade_pct = 0.25   # 0.25% of equity per trade
        self.max_daily_loss_pct = 1.0    # 1.0% max daily loss
        self.max_drawdown_pct   = 5.0    # 5.0% max account drawdown
        self.max_open_trades    = 2
        self.max_daily_trades   = 3
        self.min_risk_reward    = 2.0    # Minimum 1:2 RR (requires TP ≥ 4 ATR with SL = 2 ATR)

    def validate_trade(
        self,
        signal: dict,
        account_info: dict,
        open_trades_count: int,
        daily_trades_count: int,
        daily_pnl_pct: float,
        data_source: str = "unknown",
    ) -> tuple[bool, str]:
        """
        Validates whether a trade signal meets all strict risk management rules.

        Parameters
        ----------
        signal            : evaluation dict from StrategyEngine.evaluate_market()
        account_info      : dict with 'balance', 'equity', 'connected'
        open_trades_count : live count of currently open positions (from MT5 or DB)
        daily_trades_count: count of deals executed today
        daily_pnl_pct     : today's P&L as percentage of balance (negative = loss)
        data_source       : tick source identifier (guards against simulation)
        """
        direction = signal.get("direction")

        if direction == "WAIT":
            return False, "Signal direction is WAIT."

        # ── Guard: reject non-executable market data ─────────────────────────
        if not _is_live_source(data_source):
            return False, (
                f"Refusing order: data source '{data_source}' is not the connected "
                "MT5 execution quote. Research feeds may produce candidates, but "
                "cannot authorize a broker order."
            )

        # ── Guard: MT5 disconnected ───────────────────────────────────────────
        if not account_info.get("connected", False):
            return False, (
                "Refusing order: MT5 not connected. "
                "Account info is simulated — cannot verify real equity or margin."
            )

        # ── Risk/Reward Ratio ─────────────────────────────────────────────────
        rr = signal.get("risk_reward", 0.0)
        if rr < self.min_risk_reward:
            return False, (
                f"Risk-Reward ratio {rr:.2f} is below minimum requirement of "
                f"{self.min_risk_reward}."
            )

        # ── Open Trades Limit ─────────────────────────────────────────────────
        if open_trades_count >= self.max_open_trades:
            return False, (
                f"Max open trades limit ({self.max_open_trades}) reached "
                f"({open_trades_count} currently open)."
            )

        # ── Daily Trades Limit ────────────────────────────────────────────────
        if daily_trades_count >= self.max_daily_trades:
            return False, (
                f"Max daily trades limit ({self.max_daily_trades}) reached "
                f"({daily_trades_count} today)."
            )

        # ── Daily Loss Limit ──────────────────────────────────────────────────
        if daily_pnl_pct <= -self.max_daily_loss_pct:
            return False, (
                f"Max daily loss limit ({self.max_daily_loss_pct}%) breached "
                f"(current daily P&L: {daily_pnl_pct:.2f}%)."
            )

        # ── Drawdown Check ────────────────────────────────────────────────────
        balance = account_info.get("balance", 0.0)
        equity  = account_info.get("equity",  0.0)
        if balance > 0:
            current_drawdown_pct = (balance - equity) / balance * 100.0
            if current_drawdown_pct >= self.max_drawdown_pct:
                return False, (
                    f"Max drawdown limit ({self.max_drawdown_pct}%) breached "
                    f"(current drawdown: {current_drawdown_pct:.2f}%)."
                )

        return True, "Trade approved by Risk Manager."

    def calculate_lot_size(
        self,
        account_equity: float,
        entry_price: float,
        stop_loss: float,
        contract_size: float = 100.0,
    ) -> float:
        """
        Calculates exact position size (lots) based on risk percentage,
        equity, and SL distance.

        For XAU/USD: 1 standard lot = 100 oz.
        Risk Amount ($) = Equity * (risk_per_trade_pct / 100)
        Risk per unit ($) = abs(entry_price - stop_loss)
        Lot Size = Risk Amount / (Risk per unit * contract_size)
        """
        if entry_price == stop_loss:
            return 0.01

        risk_amount_usd    = account_equity * (self.risk_per_trade_pct / 100.0)
        risk_per_unit      = abs(entry_price - stop_loss)
        dollar_risk_per_lot = risk_per_unit * contract_size

        if dollar_risk_per_lot <= 0:
            return 0.01

        lot_size = risk_amount_usd / dollar_risk_per_lot

        # Clamp between standard retail broker limits (0.01 to 10.0 lots)
        return max(0.01, min(round(lot_size, 2), 10.0))


risk_manager = RiskManager()
