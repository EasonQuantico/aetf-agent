"""测试评分模块"""

import pytest
from core.scoring.mapper import ScoreMapper
from core.data.schema import SignalType


class TestScoreMapper:
    """评分映射测试"""

    def setup_method(self):
        self.mapper = ScoreMapper()

    def test_signal_to_score_buy(self):
        """买入信号 → 高分"""
        score = self.mapper.signal_to_score(1.0)
        assert score == 5.0

    def test_signal_to_score_sell(self):
        """卖出信号 → 低分"""
        score = self.mapper.signal_to_score(-1.0)
        assert score == 1.0

    def test_signal_to_score_neutral(self):
        """中性信号 → 3分"""
        score = self.mapper.signal_to_score(0.0)
        assert score == 3.0

    def test_score_to_signal_buy(self):
        """高分 → 买入"""
        assert self.mapper.score_to_signal(4.0) == SignalType.BUY
        assert self.mapper.score_to_signal(5.0) == SignalType.BUY

    def test_score_to_signal_sell(self):
        """低分 → 卖出"""
        assert self.mapper.score_to_signal(2.0) == SignalType.SELL
        assert self.mapper.score_to_signal(1.0) == SignalType.SELL

    def test_score_to_signal_hold(self):
        """中间分 → 持有"""
        assert self.mapper.score_to_signal(3.0) == SignalType.HOLD

    def test_compute_final_score(self):
        """综合评分计算"""
        result = self.mapper.compute_final_score(
            quant_score=4.0,
            agent_score=3.5,
            sentiment_score=3.0,
        )
        assert 3.0 < result["final_score"] < 5.0
        assert result["recommendation"] == SignalType.BUY

    def test_score_to_label(self):
        """评分标签"""
        assert "买入" in self.mapper.score_to_label(4.5)
        assert "卖出" in self.mapper.score_to_label(1.5)
        assert "持有" in self.mapper.score_to_label(3.0)

    def test_score_to_color(self):
        """评分颜色"""
        assert self.mapper.score_to_color(4.0) == "green"
        assert self.mapper.score_to_color(3.0) == "yellow"
        assert self.mapper.score_to_color(1.5) == "red"
