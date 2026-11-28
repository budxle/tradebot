"""
TradingWorker — Background thread that executes the automated trading loop.

Design principles:
  - Wakes up at the START of each new 15M bar (seconds after :00/:15/:30/:45).
  - Idempotency: each candle is identified by its ISO timestamp (candle_time_15m).
    A signal from an already-processed candle is silently skipped.
  - Cooldown: at least one full 15M bar must pass between consecutive trades
    on the same side, preventing burst entries on volatile breakouts.
  - Atomic lock: a threading.Lock guards the entire evaluate→validate→place
    sequence to prevent race conditions if the worker is ever called concurrently.
  - Simulation guard: orders are blocked when data_source is simulated/stale
    (enforced both here and inside RiskManager.validate_trade).
  - Trailing SL: after entry, every new bar triggers a Chandelier SL update
    for each open position.

Usage (from main.py):
    from backend.app.trading_worker import trading_worker
    trading_worker.start()   # on FastAPI startup
    trading_worker.stop()    # on FastAPI shutdown
"""
import logging
import sqlite3
import threading
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Set

logger = logging.getLogger(__name__)

# ── Lazy imports to avoid circular deps ──────────────────────────────────────
def _get_engines():
    from backend.app.strategy_engine.engine  import strategy_engine
    from backend.app.execution_engine.engine import execution_engine
    return strategy_engine, execution_engine

_DB_PATH = "goldtrader.db"

# Minimum number of 15M bars between consecutive trades (1 = no two trades
# on the same bar; 2 = at least one bar gap after each trade)
COOLDOWN_BARS = 1

# Seconds to sleep after the bar boundary before evaluating
# (gives brokers time to finalise the closed bar)
BAR_SETTLE_SECONDS = 3


class TradingWorker:
    """
    Background thread that drives the automated trading loop.
    One instance is created at module level and started/stopped by main.py.
    """

    def __init__(self):
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Idempotency: set of candle_time_15m strings already processed
        self._processed_candles: Set[str] = set()

        # Cooldown: timestamp of last trade placed
        self._last_trade_ts: Optional[datetime] = None

        # Thread lock for the critical section
        self._order_lock = threading.Lock()

    # ─────────────────── Lifecycle ────────────────────────────────────────────

    def start(self):
        """Start the background trading loop thread."""
        if self._thread and self._thread.is_alive():
            logger.warning("TradingWorker already running.")
            return
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._loop,
            name="TradingWorker",
            daemon=True,
        )
        self._thread.start()
        logger.info("TradingWorker started.")

    def stop(self):
        """Signal the worker to stop and wait for it to exit."""
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=35)
        logger.info("TradingWorker stopped.")

    @property
    def is_running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    # ─────────────────── Main Loop ────────────────────────────────────────────

    def _loop(self):
        """
        Main loop:
          1. Sleep until the next 15M bar boundary.
          2. Read bot state from DB.
          3. If automatic/semi-automatic and running: execute one cycle.
          4. Manage trailing SL for open positions.
          5. Repeat.
        """
        logger.info("TradingWorker loop started.")
        while not self._stop_event.is_set():
            try:
                self._sleep_until_next_bar()
                if self._stop_event.is_set():
                    break

                bot_mode, bot_running = self._read_bot_state()
                logger.debug(f"TradingWorker tick — mode={bot_mode} running={bot_running}")

                if bot_running and bot_mode in ("automatic", "semi_automatic"):
                    self._execute_cycle(bot_mode)

                # Always update trailing SL for open positions, independent of mode
                self._update_trailing_stops()

            except Exception as e:
                logger.error(f"TradingWorker unhandled error: {e}", exc_info=True)
                # Brief pause before retrying to avoid tight error loops
                self._stop_event.wait(timeout=30)

        logger.info("TradingWorker loop exited.")

    # ─────────────────── Trading Cycle ───────────────────────────────────────

    def _execute_cycle(self, bot_mode: str):
        """
        Single trading cycle:
          1. Evaluate market.
          2. Idempotency check.
          3. Cooldown check.
          4. Risk validation (inside strategy_engine).
          5. Place order (atomic lock).
        """
        strategy_engine, execution_engine = _get_engines()

        evaluation = strategy_engine.evaluate_market()
        ai_eval    = evaluation.get("ai_evaluation", {})
        risk_val   = evaluation.get("risk_validation", {})
        candle_key = evaluation.get("candle_time_1h") or evaluation.get("candle_time_15m", "")
        data_source = evaluation.get("data_source", "unknown")
        direction  = ai_eval.get("direction")

        # ── Signal must be directional ────────────────────────────────────────
        if direction not in ("BUY", "SELL"):
            logger.debug(f"TradingWorker: WAIT — {ai_eval.get('reason', '')[:80]}")
            return

        # ── Idempotency guard ─────────────────────────────────────────────────
        if candle_key and candle_key in self._processed_candles:
            logger.info(f"TradingWorker: Skipping duplicate candle {candle_key}")
            return

        # ── Risk validation ───────────────────────────────────────────────────
        if not risk_val.get("approved"):
            logger.info(
                f"TradingWorker: Signal rejected by RiskManager — "
                f"{risk_val.get('reason', 'unknown reason')}"
            )
            if candle_key:
                self._processed_candles.add(candle_key)
            return

        # ── Cooldown guard ────────────────────────────────────────────────────
        if self._in_cooldown():
            logger.info("TradingWorker: In cooldown period — skipping signal.")
            if candle_key:
                self._processed_candles.add(candle_key)
            return

        # ── Semi-automatic: log and return (no order) ─────────────────────────
        if bot_mode == "semi_automatic":
            logger.info(
                f"SEMI-AUTO signal ready: {direction} "
                f"entry={ai_eval.get('entry_price')} "
                f"sl={ai_eval.get('stop_loss')} "
                f"tp={ai_eval.get('take_profit')} "
                f"rr={ai_eval.get('risk_reward')}"
            )
            if candle_key:
                self._processed_candles.add(candle_key)
            return

        # ── Atomic order placement ────────────────────────────────────────────
        with self._order_lock:
            # Double-check idempotency inside the lock
            if candle_key and candle_key in self._processed_candles:
                logger.info(f"TradingWorker: (lock) Duplicate candle {candle_key} — skip")
                return

            # Double-check simulation guard inside the lock
            from backend.app.risk_manager.engine import _is_live_source
            if not _is_live_source(data_source):
                logger.warning(
                    f"TradingWorker: Blocking order — simulated feed '{data_source}'. "
                    "Connect to MT5 or a live data provider."
                )
                if candle_key:
                    self._processed_candles.add(candle_key)
                return

            result = execution_engine.place_order(
                direction=direction,
                volume=risk_val.get("calculated_lot_size", 0.01),
                sl=ai_eval["stop_loss"],
                tp=ai_eval["take_profit"],
            )
            logger.info(f"AUTO ORDER result: {result}")

            # Mark candle as processed regardless of order outcome
            if candle_key:
                self._processed_candles.add(candle_key)

            # Update cooldown timestamp
            self._last_trade_ts = datetime.now(timezone.utc)

            # Prune old processed candle keys (keep last 200)
            if len(self._processed_candles) > 200:
                old = sorted(self._processed_candles)[:-100]
                for k in old:
                    self._processed_candles.discard(k)

    # ─────────────────── Trailing SL Management ──────────────────────────────

    def _update_trailing_stops(self):
        """
        For each open position held by this bot, recalculate the Chandelier
        trailing SL and update it via ExecutionEngine.modify_sl() if it
        would move in the trade's favour.
        """
        _, execution_engine = _get_engines()
        positions = execution_engine.get_open_positions()
        if not positions:
            return

        from backend.app.market_data.engine        import market_data_engine
        from backend.app.technical_analysis.engine import technical_engine

        candles_1h = market_data_engine.get_historical_candles(
            "1H", count=50, closed_only=True
        )
        if len(candles_1h) < 20:
            return

        highs  = [c["high"]  for c in candles_1h]
        lows   = [c["low"]   for c in candles_1h]
        atr_s  = technical_engine.calculate_atr(
            highs, lows, [c["close"] for c in candles_1h], 14
        )
        atr = atr_s[-1] if atr_s else 8.0

        recent_highest = max(highs[-20:])
        recent_lowest  = min(lows[-20:])
        chandelier_long  = round(recent_highest - atr * 3.0, 2)
        chandelier_short = round(recent_lowest  + atr * 3.0, 2)

        for pos in positions:
            ticket    = pos["ticket"]
            direction = pos["type"]
            current_sl = pos["sl"]

            if direction == "BUY":
                new_sl = chandelier_long
                # Only trail upward (never move SL against the trade)
                if new_sl > current_sl:
                    logger.info(
                        f"Trailing SL BUY ticket={ticket}: "
                        f"{current_sl:.2f} → {new_sl:.2f}"
                    )
                    execution_engine.modify_sl(ticket, new_sl)
            else:  # SELL
                new_sl = chandelier_short
                # Only trail downward
                if new_sl < current_sl:
                    logger.info(
                        f"Trailing SL SELL ticket={ticket}: "
                        f"{current_sl:.2f} → {new_sl:.2f}"
                    )
                    execution_engine.modify_sl(ticket, new_sl)

    # ─────────────────── Helpers ──────────────────────────────────────────────

    def _sleep_until_next_bar(self):
        """
        Sleeps until BAR_SETTLE_SECONDS after the next 1H boundary
        (:00 of each hour) in UTC.
        """
        now = datetime.now(timezone.utc)
        next_bar = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        target   = next_bar + timedelta(seconds=BAR_SETTLE_SECONDS)

        sleep_secs = (target - datetime.now(timezone.utc)).total_seconds()
        if sleep_secs < 0:
            sleep_secs = 0

        logger.debug(f"TradingWorker sleeping {sleep_secs:.1f}s until {target.isoformat()}")
        self._stop_event.wait(timeout=sleep_secs)

    def _read_bot_state(self):
        """
        Reads bot mode and running status from the SQLite database.
        Returns ('analysis', False) on any error.
        """
        try:
            with sqlite3.connect(_DB_PATH) as conn:
                cur = conn.cursor()
                cur.execute(
                    "SELECT mode, is_running, emergency_stop FROM bot_state WHERE id=1"
                )
                row = cur.fetchone()
            if row:
                mode, running, emergency = row
                if emergency:
                    return "analysis", False
                return mode, bool(running)
        except Exception as e:
            logger.error(f"TradingWorker: DB read error: {e}")
        return "analysis", False

    def _in_cooldown(self) -> bool:
        """
        Returns True if the last trade was placed within COOLDOWN_BARS × 1 hour.
        """
        if self._last_trade_ts is None:
            return False
        cooldown_secs = COOLDOWN_BARS * 60 * 60
        elapsed = (datetime.now(timezone.utc) - self._last_trade_ts).total_seconds()
        return elapsed < cooldown_secs


# Singleton — imported and started from main.py
trading_worker = TradingWorker()
