"""
GoldTrader AI — FastAPI application entry point.

Start with:
    uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload

This is the single authoritative backend entry point.
"""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings
from backend.app.api.router import router
from backend.app.market_data.engine import market_data_engine

logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "GoldTrader AI — Intelligent XAU/USD Algorithmic Trading Platform. "
        "Donchian Channel Breakout + Chandelier ATR Trailing Stop strategy."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix=settings.API_V1_STR)


@app.on_event("startup")
def startup_event():
    market_data_engine.connect()

    # Start the background trading worker
    # The worker wakes on each 15M bar and executes signals only when
    # bot state = automatic/semi_automatic AND is_running = True.
    from backend.app.trading_worker import trading_worker
    trading_worker.start()
    logger.info("TradingWorker started on FastAPI startup.")


@app.on_event("shutdown")
def shutdown_event():
    from backend.app.trading_worker import trading_worker
    trading_worker.stop()
    market_data_engine.disconnect()
    logger.info("TradingWorker stopped on FastAPI shutdown.")


@app.get("/")
def root():
    return {
        "app":     settings.PROJECT_NAME,
        "version": settings.VERSION,
        "status":  "online",
        "docs":    "/docs",
    }
