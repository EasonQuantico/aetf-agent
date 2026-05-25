"""测试 ETFState 数据结构"""

import pytest
from core.data.schema import (
    ETFState, BasicInfo, MarketData, ValuationData,
    AgentSignal, SignalType, Score,
)


class TestETFState:
    """ETFState 数据结构测试"""

    def test_create_empty_state(self):
        """创建空 ETFState"""
        state = ETFState()
        assert state.basic_info.code == ""
        assert state.market_data.current_price is None
        assert state.score.final_score is None

    def test_create_full_state(self):
        """创建完整 ETFState"""
        state = ETFState(
            basic_info=BasicInfo(
                code="516000", name="科技ETF",
                industry="科技", sub_industry="半导体/芯片",
                market_cap=8.5,
            ),
            market_data=MarketData(
                current_price=1.25, open=1.23, high=1.27,
                low=1.22, change_pct=1.63,
            ),
            score=Score(
                quant_factor_score=3.8,
                agent_opinion_score=3.5,
                sentiment_adjust=4.0,
                final_score=3.76,
                recommendation=SignalType.BUY,
            ),
        )
        assert state.basic_info.code == "516000"
        assert state.market_data.current_price == 1.25
        assert state.score.final_score == 3.76
        assert state.score.recommendation == SignalType.BUY

    def test_agent_signal(self):
        """测试 Agent 信号"""
        sig = AgentSignal(
            signal=SignalType.BUY,
            confidence=0.72,
            reasoning="PE偏低，安全边际充足",
        )
        assert sig.signal == SignalType.BUY
        assert sig.confidence == 0.72

    def test_signal_types(self):
        """测试信号类型枚举"""
        assert SignalType.BUY.value == "buy"
        assert SignalType.HOLD.value == "hold"
        assert SignalType.SELL.value == "sell"

    def test_serialization(self):
        """测试序列化"""
        state = ETFState(
            basic_info=BasicInfo(code="510300", name="沪深300ETF"),
        )
        data = state.model_dump()
        assert data["basic_info"]["code"] == "510300"

        # 反序列化
        state2 = ETFState.model_validate(data)
        assert state2.basic_info.code == "510300"
