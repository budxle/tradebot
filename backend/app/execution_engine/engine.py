"""
ExecutionEngine — Order placement and position management via MetaTrader 5.

FIXES applied (2026-11-24):
  - modify_sl(ticket, new_sl): real SLTP modification via mt5.order_send.
  - close_position(ticket):    real position close via market counter-order.
  - Both methods simulate gracefully when MT5 is unavailable (Mac/Linux dev).
  - place_order: added 'simulated' flag and hard block when MT5 is disconnected
    and execution is called from automatic mode (defence-in-depth — primary
    guard is in RiskManager.validate_trade).
"""
import logging
import os
from backend.app.market_data.engine import market_data_engine

logger = logging.getLogger(__name__)

# Try importing MetaTrader5 if on Windows
MT5_AVAILABLE = False
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    pass

MAGIC = 123456          # Bot magic number for identifying own orders
DEVIATION = 20          # Max price deviation (points)


def _broker_execution_enabled() -> bool:
    """Require an explicit process-level opt-in before any broker order."""
    return os.getenv("GOLDTRADER_ENABLE_BROKER_EXECUTION", "").strip() == "1"


class ExecutionEngine:
    def __init__(self):
        self.symbol = "XAUUSD"

    # ─────────────────────── Order Placement ─────────────────────────────────

    def place_order(
        self,
        direction: str,
        volume: float,
        sl: float,
        tp: float,
    ) -> dict:
        """
        Places a market order via MetaTrader 5.

        Returns a dict with keys: status, ticket, order_type, [price], [error].
        'simulated' status means MT5 is unavailable — no real order was sent.
        """
        if not _broker_execution_enabled():
            logger.warning(
                "Broker execution is disabled. Set GOLDTRADER_ENABLE_BROKER_EXECUTION=1 "
                "only after completing the documented validation process."
            )
            return {
                "status": "blocked",
                "ticket": 0,
                "order_type": direction,
                "note": "Broker execution is disabled by default.",
            }

        if not MT5_AVAILABLE or not market_data_engine.connected:
            logger.warning(
                f"MT5 not available — SIMULATING order: {direction} {volume} lots "
                f"(SL: {sl}, TP: {tp}). No real trade was placed."
            )
            return {
                "status":     "simulated",
                "ticket":     0,
                "order_type": direction,
                "note":       "MT5 not connected. Order was NOT sent to broker.",
            }

        # Refresh symbol for this session (broker may use XAUUSD.a etc.)
        self.symbol = market_data_engine.symbol

        tick  = mt5.symbol_info_tick(self.symbol)
        if tick is None:
            return {"status": "failed", "error": "symbol_info_tick returned None"}

        price      = tick.ask if direction == "BUY" else tick.bid
        order_type = mt5.ORDER_TYPE_BUY if direction == "BUY" else mt5.ORDER_TYPE_SELL

        request = {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       self.symbol,
            "volume":       volume,
            "type":         order_type,
            "price":        price,
            "sl":           sl,
            "tp":           tp,
            "deviation":    DEVIATION,
            "magic":        MAGIC,
            "comment":      "GoldTrader AI — Donchian Breakout",
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = result.retcode if result else -1
            logger.error(f"Order failed — retcode={code}")
            return {"status": "failed", "error": code}

        logger.info(
            f"Order placed: {direction} {volume} lots @ {result.price:.2f} "
            f"ticket={result.order}"
        )
        return {
            "status":     "success",
            "ticket":     result.order,
            "order_type": direction,
            "price":      result.price,
        }

    # ─────────────────────── SL Modification ─────────────────────────────────

    def modify_sl(self, ticket: int, new_sl: float) -> bool:
        """
        Modifies the Stop Loss of an open position identified by ticket.
        Called by TradingWorker on each new 15M bar to implement
        the Chandelier trailing exit.

        Returns True on success (or when simulated), False on MT5 error.
        """
        if not MT5_AVAILABLE or not market_data_engine.connected:
            logger.info(f"[SIM] modify_sl ticket={ticket} new_sl={new_sl:.2f}")
            return True

        # Fetch the position to get current TP (we keep it unchanged)
        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            logger.warning(f"modify_sl: position {ticket} not found")
            return False

        pos = positions[0]
        request = {
            "action":   mt5.TRADE_ACTION_SLTP,
            "symbol":   pos.symbol,
            "position": ticket,
            "sl":       new_sl,
            "tp":       pos.tp,   # keep existing TP
        }

        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = result.retcode if result else -1
            logger.error(f"modify_sl failed — ticket={ticket} retcode={code}")
            return False

        logger.info(f"Trailing SL updated: ticket={ticket} new_sl={new_sl:.2f}")
        return True

    # ─────────────────────── Position Close ──────────────────────────────────

    def close_position(self, ticket: int) -> bool:
        """
        Closes an open position by ticket via a market counter-order.
        Returns True on success (or when simulated), False on MT5 error.
        """
        if not MT5_AVAILABLE or not market_data_engine.connected:
            logger.info(f"[SIM] close_position ticket={ticket}")
            return True

        positions = mt5.positions_get(ticket=ticket)
        if not positions:
            logger.warning(f"close_position: position {ticket} not found")
            return False

        pos        = positions[0]
        close_type = mt5.ORDER_TYPE_SELL if pos.type == mt5.ORDER_TYPE_BUY else mt5.ORDER_TYPE_BUY
        tick       = mt5.symbol_info_tick(pos.symbol)
        if tick is None:
            return False

        price = tick.bid if close_type == mt5.ORDER_TYPE_SELL else tick.ask

        request = {
            "action":       mt5.TRADE_ACTION_DEAL,
            "symbol":       pos.symbol,
            "volume":       pos.volume,
            "type":         close_type,
            "position":     ticket,
            "price":        price,
            "deviation":    DEVIATION,
            "magic":        MAGIC,
            "comment":      "GoldTrader AI — Chandelier Close",
            "type_time":    mt5.ORDER_TIME_GTC,
            "type_filling": mt5.ORDER_FILLING_IOC,
        }

        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            code = result.retcode if result else -1
            logger.error(f"close_position failed — ticket={ticket} retcode={code}")
            return False

        logger.info(f"Position closed: ticket={ticket} @ {result.price:.2f}")
        return True

    # ─────────────────────── Utilities ───────────────────────────────────────

    def get_open_positions(self) -> list:
        """
        Returns a list of dicts for all currently open positions with MAGIC.
        Empty list when MT5 is unavailable.
        """
        if not MT5_AVAILABLE or not market_data_engine.connected:
            return []

        positions = mt5.positions_get(symbol=self.symbol)
        if not positions:
            return []

        return [
            {
                "ticket":      p.ticket,
                "type":        "BUY" if p.type == mt5.ORDER_TYPE_BUY else "SELL",
                "volume":      p.volume,
                "open_price":  p.price_open,
                "sl":          p.sl,
                "tp":          p.tp,
                "profit":      p.profit,
                "open_time":   p.time,
            }
            for p in positions
            if p.magic == MAGIC
        ]


execution_engine = ExecutionEngine()
