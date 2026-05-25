"""测试回测模块"""

import pytest
import pandas as pd
import numpy as np

from core.backtest.broker import SimulatedBroker
from core.backtest.metrics.calculator import MetricsCalculator


class TestSimulatedBroker:
    """模拟券商测试"""

    def test_buy(self):
        """测试买入"""
        broker = SimulatedBroker(initial_capital=100000)
        trade = broker.buy("510300", 4.0, quantity=1000)
        assert trade is not None
        assert trade.code == "510300"
        assert trade.direction == "buy"
        assert "510300" in broker.positions

    def test_sell(self):
        """测试卖出"""
        broker = SimulatedBroker(initial_capital=100000)
        broker.buy("510300", 4.0, quantity=1000)
        trade = broker.sell("510300", 4.2, quantity=1000)
        assert trade is not None
        assert trade.direction == "sell"
        assert "510300" not in broker.positions

    def test_commission(self):
        """测试手续费计算"""
        broker = SimulatedBroker(initial_capital=100000, commission_rate=0.0003)
        trade = broker.buy("510300", 4.0, quantity=1000)
        assert trade.commission > 0

    def test_slippage(self):
        """测试滑点"""
        broker = SimulatedBroker(initial_capital=100000, slippage_rate=0.001)
        trade = broker.buy("510300", 4.0, quantity=1000)
        # 买入滑点：价格上浮
        assert trade.price > 4.0

    def test_portfolio_value(self):
        """测试组合市值"""
        broker = SimulatedBroker(initial_capital=100000)
        broker.buy("510300", 4.0, quantity=1000)
        value = broker.get_portfolio_value({"510300": 4.0})
        assert value > 0

    def test_insufficient_funds(self):
        """测试资金不足"""
        broker = SimulatedBroker(initial_capital=1000)
        trade = broker.buy("510300", 100.0, quantity=1000)
        assert trade is None  # 资金不足


class TestMetricsCalculator:
    """绩效指标测试"""

    def setup_method(self):
        self.calc = MetricsCalculator()

    def test_annual_return(self):
        """测试年化收益率"""
        pv = pd.Series([100, 105, 110, 108, 112])
        ret = self.calc.annual_return(pv)
        assert ret > 0

    def test_max_drawdown(self):
        """测试最大回撤"""
        pv = pd.Series([100, 105, 95, 90, 100])
        mdd = self.calc.max_drawdown(pv)
        assert mdd < 0

    def test_sharpe_ratio(self):
        """测试夏普比率"""
        returns = pd.Series([0.01, -0.005, 0.02, 0.015, -0.01] * 50)
        sharpe = self.calc.sharpe_ratio(returns)
        assert isinstance(sharpe, float)

    def test_win_rate(self):
        """测试胜率"""
        returns = pd.Series([0.01, -0.01, 0.02, -0.005, 0.01])
        wr = self.calc.win_rate(returns)
        assert 0 < wr < 1

    def test_evaluate(self):
        """测试综合评估"""
        pv = pd.Series([100 + i * 0.5 for i in range(252)])
        returns = pv.pct_change().dropna()
        result = self.calc.evaluate(returns, pv)
        assert "annual_return" in result
        assert "sharpe_ratio" in result
        assert "max_drawdown" in result
