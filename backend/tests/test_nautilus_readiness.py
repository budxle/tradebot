from backend.app.research.nautilus_readiness import assess_replay_readiness


def test_mid_price_data_is_blocked_for_nautilus_replay():
    result = assess_replay_readiness(
        {"timestamp_utc", "open", "high", "low", "close"},
        set(),
        nautilus_version="test",
    )
    assert result.status == "BLOCKED"
    assert "bid_open" in result.missing_quote_fields
    assert "symbol" in result.missing_instrument_fields


def test_complete_contract_is_only_ready_for_offline_adapter():
    result = assess_replay_readiness(
        {
            "timestamp_utc",
            "bid_open",
            "bid_high",
            "bid_low",
            "bid_close",
            "ask_open",
            "ask_high",
            "ask_low",
            "ask_close",
        },
        {
            "symbol",
            "quote_currency",
            "price_increment",
            "size_increment",
            "lot_size",
            "trading_hours_utc",
        },
        nautilus_version="test",
    )
    assert result.status == "READY_FOR_OFFLINE_ADAPTER"
    assert not result.reasons
