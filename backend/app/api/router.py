"""
GoldTrader AI — FastAPI API router.

All endpoints now share a single strategy evaluation path (strategy_engine.evaluate_market()),
identical to the logic used by server.py.  The old multi-agent orchestrator path in
/market/analysis has been replaced to eliminate the dual-backend divergence.

FIXES applied (2026-11-24):
  - /market/analysis now calls strategy_engine.evaluate_market() (unified path).
  - /market/indicators endpoint added (was missing from FastAPI backend).
  - /market/analysis response format aligned with server.py output (frontend compatible).
  - Signal persistence: saved only for truly directional, risk-approved signals.
"""
import logging
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.database import get_db, engine, Base
from backend.app.models.trading import SignalModel, BotStateModel, TradeModel
from backend.app.schemas.trading import (
    SignalResponse,
    TradeResponse,
    BotStateUpdate,
    BotStateResponse,
)
from backend.app.market_data.engine import market_data_engine
from backend.app.macro_engine.engine import macro_engine
from backend.app.news_engine.engine import news_engine
from backend.app.backtesting.engine import backtest_engine
from backend.app.strategy_engine.engine import strategy_engine

logger = logging.getLogger(__name__)

# Ensure ORM tables exist
Base.metadata.create_all(bind=engine)

router = APIRouter()

SIGNAL_VALIDITY_WINDOW = timedelta(minutes=75)
RESEARCH_STATUS = "NO_GO"
RESEARCH_REASON = (
    "The current XAU/USD hypothesis has not passed data-quality, cost-stress, "
    "bootstrap, and walk-forward validation."
)


def _expire_stale_signals(db: Session) -> None:
    """Archive expired analysis candidates so they cannot look tradable later."""
    cutoff = datetime.utcnow() - SIGNAL_VALIDITY_WINDOW
    changed = (
        db.query(SignalModel)
        .filter(SignalModel.status == "active", SignalModel.timestamp < cutoff)
        .update({SignalModel.status: "expired"}, synchronize_session=False)
    )
    if changed:
        db.commit()


def _bot_status_payload(state: BotStateModel) -> dict:
    return {
        "mode": state.mode,
        "is_running": state.is_running,
        "emergency_stop": state.emergency_stop,
        "mt5_connected": market_data_engine.connected,
        "updated_at": state.updated_at,
        # Fail closed: a broker connection is not research approval.
        "automation_ready": False,
        "automation_reason": RESEARCH_REASON,
        "last_error": getattr(state, "last_error", None),
    }


def _signal_payload(signal: SignalModel) -> dict:
    return {
        "id": signal.id,
        "timestamp": signal.timestamp.isoformat() if signal.timestamp else None,
        "symbol": signal.symbol,
        "direction": signal.direction,
        "trend_1h": signal.trend_1h,
        "trend_15m": signal.trend_15m,
        "entry_price": signal.entry_price,
        "stop_loss": signal.stop_loss,
        "take_profit": signal.take_profit,
        "risk_reward": signal.risk_reward,
        "setup_quality": signal.setup_quality,
        "reason": signal.reason,
        "status": signal.status,
        "signal_key": signal.signal_key,
    }


# ── Status / Bot Control ──────────────────────────────────────────────────────

@router.get("/status", response_model=BotStateResponse)
def get_bot_status(db: Session = Depends(get_db)):
    state = db.query(BotStateModel).first()
    if not state:
        state = BotStateModel(
            mode="analysis",
            is_running=False,
            emergency_stop=False,
            mt5_connected=market_data_engine.connected,
        )
        db.add(state)
        db.commit()
        db.refresh(state)
    state.mt5_connected = market_data_engine.connected
    db.commit()
    db.refresh(state)
    return _bot_status_payload(state)


@router.post("/bot/control", response_model=BotStateResponse)
def update_bot_status(update: BotStateUpdate, db: Session = Depends(get_db)):
    state = db.query(BotStateModel).first()
    if not state:
        state = BotStateModel(mode="analysis", is_running=False, emergency_stop=False)
        db.add(state)

    if update.emergency_stop is not None:
        state.emergency_stop = update.emergency_stop
        if update.emergency_stop:
            state.mode       = "analysis"
            state.is_running = False

    if update.mode is not None:
        if update.mode == "automatic" and state.emergency_stop:
            raise HTTPException(
                status_code=400,
                detail="Cannot enable automatic mode while Emergency Stop is active.",
            )
        if update.mode == "automatic":
            raise HTTPException(
                status_code=409,
                detail="Automatic mode is locked while the research gate is NO_GO.",
            )
        state.mode = update.mode

    if update.is_running is not None:
        state.is_running = update.is_running

    state.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(state)
    return _bot_status_payload(state)


# ── Market Data ───────────────────────────────────────────────────────────────

@router.get("/market/live")
def get_market_live():
    tick    = market_data_engine.get_current_tick()
    account = market_data_engine.get_account_info()
    return {
        "tick":          tick,
        "account":       account,
        "mt5_connected": market_data_engine.connected,
    }


@router.get("/market/analysis")
def get_market_analysis(persist_signal: bool = False, db: Session = Depends(get_db)):
    """
    Full strategy evaluation — unified path.
    Returns the same response structure as server.py so the frontend
    works regardless of which entry point was used to start the backend.
    """
    evaluation = strategy_engine.evaluate_market()
    ai_eval    = evaluation.get("ai_evaluation", {})
    risk_val   = evaluation.get("risk_validation", {})
    tech_1h    = evaluation.get("technical_1h", {})
    tech_15m   = evaluation.get("technical_15m", {})

    # A refresh is not a new trade idea. Persist only on an explicit user save
    # and key the candidate to its closed decision candle to prevent duplicates.
    _expire_stale_signals(db)
    if persist_signal and ai_eval.get("direction") in ("BUY", "SELL") and risk_val.get("approved"):
        try:
            signal_key = f"{evaluation.get('candle_time_1h')}:{ai_eval.get('direction')}"
            existing = db.query(SignalModel).filter(SignalModel.signal_key == signal_key).first()
            if not existing:
                signal_entry = SignalModel(
                    timestamp=datetime.utcnow(),
                    symbol="XAU/USD",
                    direction=ai_eval.get("direction"),
                    trend_1h=evaluation.get("trend_1h"),
                    trend_15m=evaluation.get("trend_15m"),
                    entry_price=ai_eval.get("entry_price"),
                    stop_loss=ai_eval.get("stop_loss"),
                    take_profit=ai_eval.get("take_profit"),
                    risk_reward=ai_eval.get("risk_reward"),
                    setup_quality=ai_eval.get("setup_quality", "Medium"),
                    reason=ai_eval.get("reason", ""),
                    status="active",
                    signal_key=signal_key,
                )
                db.add(signal_entry)
                db.commit()
        except Exception as e:
            db.rollback()
            logger.warning(f"Signal persistence failed: {e}")

    # Build response identical to server.py _handle_analysis()
    price      = evaluation.get("current_price", evaluation.get("trigger_price", 3660.0))
    entry      = ai_eval.get("entry_price") or price
    entry_zone = [round(entry - 2, 2), round(entry + 2, 2)]
    tp         = ai_eval.get("take_profit")

    return {
        "timestamp":    evaluation.get("timestamp"),
        "session":      evaluation.get("session"),
        "in_session":   evaluation.get("in_session"),
        "data_source":  evaluation.get("data_source"),
        "current_price": price,
        "ai_evaluation": ai_eval,
        "risk_validation": risk_val,

        "technical": {
            "strategy":        "Donchian Chandelier Breakout",
            "trend_h4":        tech_1h.get("trend", "sideways"),
            "trend_m15":       tech_15m.get("trend", "sideways"),
            "setup_direction": ai_eval.get("direction", "WAIT"),
            "entry_zone":      entry_zone,
            "technical_sl":    ai_eval.get("stop_loss"),
            "trailing_stop":   ai_eval.get("trailing_stop"),
            "tp1":             tp,
            "tp2":             round(tp * 1.012, 2) if tp else None,
            "atr_value":       tech_15m.get("atr"),
            "rsi":             tech_15m.get("rsi"),
            "macd_hist":       tech_15m.get("macd_hist"),
            "bb_position":     tech_15m.get("bb_position"),
            "donchian_high":   tech_15m.get("donchian_high"),
            "donchian_low":    tech_15m.get("donchian_low"),
            "breakout_state":  tech_15m.get("breakout_state", "ranging"),
            "momentum":        tech_15m.get("momentum"),
            "signal_strength": tech_15m.get("signal_strength"),
            "support":         tech_15m.get("support"),
            "resistance":      tech_15m.get("resistance"),
            "volatility":      tech_15m.get("volatility"),
        },

        "macro": {
            "summary":                ai_eval.get("reason", ""),
            "ai_insight":             ai_eval.get("ai_insight", ""),
            "ai_provider":            ai_eval.get("ai_provider", "deterministic_quant"),
            "macro_risks":            ai_eval.get("macro_risks", ""),
            "invalidation":           ai_eval.get("invalidation_conditions", ""),
            "sentiment_score":        (5 if ai_eval.get("direction") == "BUY"
                                       else -5 if ai_eval.get("direction") == "SELL"
                                       else 0),
            "dxy_correlation":        "negative",
            "key_catalysts":          ["FOMC", "CPI", "NFP"],
            "high_impact_news_in_2h": False,
        },

        "risk": {
            "approved":         risk_val.get("approved", False),
            "rejection_reason": (risk_val.get("reason") if not risk_val.get("approved") else None),
            "calculated_lots":  risk_val.get("calculated_lot_size", 0.0),
            "risk_amount_usd":  round(
                evaluation.get("account", {}).get("equity", 10_000.0) * 0.0025, 2
            ),
            "rr_ratio":         ai_eval.get("risk_reward", 0.0),
            "adjusted_sl":      ai_eval.get("stop_loss"),
        },

        "live_risk": evaluation.get("live_risk", {}),
    }


@router.get("/market/indicators")
def get_market_indicators():
    """Rich 15M + 1H technical snapshot — used by dashboard charts."""
    candles_15m = market_data_engine.get_historical_candles("15M", count=100,
                                                             closed_only=True)
    candles_1h  = market_data_engine.get_historical_candles("1H",  count=200)
    from backend.app.technical_analysis.engine import technical_engine
    tech_15m = technical_engine.analyze_market_structure(candles_15m)
    tech_1h  = technical_engine.analyze_market_structure(candles_1h)
    return {
        "1h":              tech_1h,
        "15m":             tech_15m,
        "last_candles_15m": candles_15m[-20:],
    }


# ── Signals ───────────────────────────────────────────────────────────────────

@router.get("/signals")
def get_signals(db: Session = Depends(get_db)):
    _expire_stale_signals(db)
    signals = (
        db.query(SignalModel)
        .order_by(SignalModel.timestamp.desc())
        .limit(20)
        .all()
    )
    return [_signal_payload(signal) for signal in signals]


@router.delete("/signals")
def clear_signals(db: Session = Depends(get_db)):
    """Clear historical signals from the database."""
    deleted_count = db.query(SignalModel).delete()
    db.commit()
    return {"status": "success", "deleted_count": deleted_count}


@router.get("/dashboard/overview")
def get_dashboard_overview(db: Session = Depends(get_db)):
    """One transparent, low-frequency operator snapshot for the frontend.

    This intentionally skips hosted LLM enrichment on the four-second polling
    loop. It exposes market, deterministic strategy, macro and news provenance
    so an operator can distinguish an executable quote from an indication.
    """
    _expire_stale_signals(db)
    evaluation = strategy_engine.evaluate_market(include_ai_enrichment=False)
    tick = market_data_engine.get_current_tick()
    account = market_data_engine.get_account_info()
    state = db.query(BotStateModel).first()
    if not state:
        state = BotStateModel(
            mode="analysis",
            is_running=False,
            emergency_stop=False,
            mt5_connected=market_data_engine.connected,
        )
        db.add(state)
        db.commit()
        db.refresh(state)

    signals = (
        db.query(SignalModel)
        .order_by(SignalModel.timestamp.desc())
        .limit(50)
        .all()
    )
    from backend.app.macro_engine.engine import macro_engine
    from backend.app.news_engine.engine import news_engine

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "market": {
            "tick": tick,
            "account": account,
            "feed": market_data_engine.get_feed_status(tick),
        },
        "strategy": evaluation,
        "agents": {
            "macro": evaluation.get("macro", {}),
            "macro_status": macro_engine.get_status(),
            "news": news_engine.get_latest_news(),
            "news_status": news_engine.get_status(),
        },
        "signals": [_signal_payload(signal) for signal in signals],
        "bot": _bot_status_payload(state),
        "research": {"status": RESEARCH_STATUS, "reason": RESEARCH_REASON},
    }


# ── Macro & News ──────────────────────────────────────────────────────────────

@router.get("/macro")
def get_macro_data():
    return {
        "indicators": macro_engine.get_macro_indicators(),
        "calendar":   macro_engine.get_economic_calendar(),
    }


@router.get("/news")
def get_news_data():
    return news_engine.get_latest_news()


# ── Backtest ──────────────────────────────────────────────────────────────────

@router.post("/backtest")
def run_backtest():
    candles = market_data_engine.get_historical_candles("1H", count=500)
    return backtest_engine.run_backtest(candles)
