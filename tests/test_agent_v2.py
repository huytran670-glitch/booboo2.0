import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from backend.agents.booboo import BoobooAgent

def test_compute_returns_tuple():
    agent = BoobooAgent(coin='BTC')
    result = agent.compute({'BTC': 50000.0})
    assert isinstance(result, tuple)
    assert len(result) == 2

def test_composite_is_float():
    agent = BoobooAgent(coin='BTC')
    composite, decision = agent.compute({'BTC': 50000.0})
    assert isinstance(composite, float)
    assert isinstance(decision, str)

def test_decision_long_on_high_composite():
    agent = BoobooAgent(coin='BTC')
    agent._signal_overrides = {
        'news': 1.0, 'macro': 1.0, 'trend': 1.0, 'liquidity': 1.0, 'funding': 1.0
    }
    composite, decision = agent.compute({'BTC': 50000.0})
    assert composite >= 0.60
    assert decision == 'LONG'

def test_decision_short_on_low_composite():
    agent = BoobooAgent(coin='BTC')
    agent._signal_overrides = {
        'news': -1.0, 'macro': -1.0, 'trend': -1.0, 'liquidity': -1.0, 'funding': -1.0
    }
    composite, decision = agent.compute({'BTC': 50000.0})
    assert composite <= -0.60
    assert decision == 'SHORT'

def test_decision_hold_on_weak_composite():
    agent = BoobooAgent(coin='BTC')
    agent._signal_overrides = {
        'news': 0.1, 'macro': 0.0, 'trend': 0.0, 'liquidity': 0.0, 'funding': 0.0
    }
    composite, decision = agent.compute({'BTC': 50000.0})
    assert decision == 'HOLD'

def test_atr_computed_from_price_history():
    agent = BoobooAgent(coin='BTC')
    prices = [50000.0 + i * 10 for i in range(20)]
    for p in prices:
        agent._update_prices(p)
    atr = agent._compute_atr()
    assert atr > 0.0

def test_atr_zero_with_insufficient_data():
    agent = BoobooAgent(coin='BTC')
    agent._update_prices(50000.0)
    atr = agent._compute_atr()
    assert atr == 0.0

def test_composite_formula():
    agent = BoobooAgent(coin='BTC')
    agent._signal_overrides = {
        'news': 1.0, 'macro': 0.5, 'trend': -1.0, 'liquidity': 0.0, 'funding': 0.5
    }
    composite, _ = agent.compute({'BTC': 50000.0})
    # 1.0*0.30 + 0.5*0.25 + (-1.0)*0.20 + 0.0*0.15 + 0.5*0.10
    expected = 1.0*0.30 + 0.5*0.25 + (-1.0)*0.20 + 0.0*0.15 + 0.5*0.10
    assert abs(composite - expected) < 1e-9
