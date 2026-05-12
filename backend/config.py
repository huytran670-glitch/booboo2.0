# backend/config.py
CONFIG = {
    # Signal weights (must sum to 1.0)
    'news_weight':      0.30,
    'macro_weight':     0.25,
    'trend_weight':     0.20,
    'liquidity_weight': 0.15,
    'funding_weight':   0.10,

    # Entry thresholds
    'long_threshold':   0.60,
    'short_threshold': -0.60,

    # Risk sizing
    'risk_per_trade':       0.005,  # 0.5% of balance per trade
    'max_open_positions':   1,

    # ATR-based stop
    'min_stop_pct':     0.015,
    'max_stop_pct':     0.05,
    'atr_stop_mult':    2.0,

    # Three-tier exits
    'tp1_r':            1.5,    # TP1 at 1.5R
    'tp1_close_pct':    0.40,   # close 40% at TP1
    'tp2_r':            2.5,    # TP2 at 2.5R
    'tp2_close_pct':    0.30,   # close 30% at TP2
    'runner_pct':       0.30,   # trail remaining 30% by ATR x2

    # Kill switch limits
    'max_daily_loss':   -0.02,  # -2% of balance
    'max_weekly_loss':  -0.06,  # -6% of balance
    'stop_after_losses': 2,     # consecutive losses

    # API safety limits
    'max_api_errors':   5,
    'max_failed_orders': 3,

    # Pre-entry filters
    'max_spread_pct':   0.0015,
    'max_atr_pct':      0.08,
}
