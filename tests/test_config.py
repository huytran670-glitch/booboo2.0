# tests/test_config.py
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.config import CONFIG

def test_config_has_required_keys():
    required = [
        'news_weight', 'macro_weight', 'trend_weight', 'liquidity_weight', 'funding_weight',
        'long_threshold', 'short_threshold',
        'risk_per_trade', 'max_open_positions',
        'min_stop_pct', 'max_stop_pct', 'atr_stop_mult',
        'tp1_r', 'tp1_close_pct', 'tp2_r', 'tp2_close_pct', 'runner_pct',
        'max_daily_loss', 'max_weekly_loss', 'stop_after_losses',
        'max_api_errors', 'max_failed_orders',
        'max_spread_pct', 'max_atr_pct',
    ]
    for key in required:
        assert key in CONFIG, f"Missing key: {key}"

def test_config_weights_sum_to_one():
    total = (CONFIG['news_weight'] + CONFIG['macro_weight'] +
             CONFIG['trend_weight'] + CONFIG['liquidity_weight'] +
             CONFIG['funding_weight'])
    assert abs(total - 1.0) < 1e-9

def test_config_thresholds():
    assert CONFIG['long_threshold'] > 0
    assert CONFIG['short_threshold'] < 0
    assert CONFIG['long_threshold'] == -CONFIG['short_threshold']

def test_config_stop_pct_order():
    assert CONFIG['min_stop_pct'] < CONFIG['max_stop_pct']
    assert CONFIG['min_stop_pct'] >= 0.01
    assert CONFIG['max_stop_pct'] <= 0.10

def test_config_tp_r_order():
    assert CONFIG['tp1_r'] < CONFIG['tp2_r']

def test_config_close_pcts_sum_to_one():
    total = CONFIG['tp1_close_pct'] + CONFIG['tp2_close_pct'] + CONFIG['runner_pct']
    assert abs(total - 1.0) < 1e-9

def test_config_loss_limits_negative():
    assert CONFIG['max_daily_loss'] < 0
    assert CONFIG['max_weekly_loss'] < 0
