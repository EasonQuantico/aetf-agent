"""估值 Agent（规则型）

PE/PB/PS 分位数 —— 基准比对，不调用 LLM
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, ValuationSignal


class ValuationAgent:
    """估值 Agent

    规则型 Agent：基于估值指标的分位数比对
    """

    name = "valuation_agent"
    description = "估值分析 Agent（规则型）"

    # PE 分位数阈值
    PE_THRESHOLDS = {
        "very_low": 10,     # 极低估值
        "low": 20,          # 低估值
        "moderate_low": 30, # 偏低
        "moderate": 40,     # 中等
        "moderate_high": 50,# 偏高
        "high": 60,         # 高估值
        "very_high": 80,    # 极高估值
    }

    def _pe_percentile_estimate(self, pe: float) -> tuple[float, str]:
        """估算 PE 分位数（简化版）

        在没有历史分位数据时，用阈值估算
        """
        if pe < 0:
            return 95, "亏损"
        elif pe < 10:
            return 10, "极低"
        elif pe < 20:
            return 25, "偏低"
        elif pe < 30:
            return 40, "中等偏低"
        elif pe < 40:
            return 50, "中等"
        elif pe < 60:
            return 65, "偏高"
        elif pe < 80:
            return 80, "高估值"
        else:
            return 95, "极高估值"

    def _pb_percentile_estimate(self, pb: float) -> tuple[float, str]:
        """估算 PB 分位数"""
        if pb < 0.8:
            return 15, "破净"
        elif pb < 1.2:
            return 25, "低估值"
        elif pb < 2.0:
            return 45, "中等"
        elif pb < 3.0:
            return 65, "偏高"
        elif pb < 5.0:
            return 80, "高估值"
        else:
            return 90, "极高估值"

    def _compute_margin_of_safety(self, current_price: Optional[float],
                                    fair_value: Optional[float]) -> Optional[float]:
        """计算安全边际"""
        if current_price and fair_value and fair_value > 0:
            return round((fair_value - current_price) / fair_value, 4)
        return None

    def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF 估值

        Returns:
            AgentSignal
        """
        val = state.valuation_data
        reasons = []
        buy_points = 0
        sell_points = 0
        total_evaluations = 0

        pe_percentile = None
        pb_percentile = None

        # PE 分析
        if val.pe_ttm is not None:
            pe_percentile, pe_label = self._pe_percentile_estimate(val.pe_ttm)
            total_evaluations += 1

            if val.pe_ttm < 0:
                sell_points += 2
                reasons.append(f"PE(TTM)为负({val.pe_ttm:.1f})，企业亏损")
            elif val.pe_ttm < 15:
                buy_points += 2
                reasons.append(f"PE(TTM)偏低({val.pe_ttm:.1f})，估值有吸引力")
            elif val.pe_ttm < 30:
                buy_points += 1
                reasons.append(f"PE(TTM)适中({val.pe_ttm:.1f})")
            elif val.pe_ttm < 50:
                reasons.append(f"PE(TTM)偏高({val.pe_ttm:.1f})")
            elif val.pe_ttm < 80:
                sell_points += 1
                reasons.append(f"PE(TTM)较高({val.pe_ttm:.1f})")
            else:
                sell_points += 2
                reasons.append(f"PE(TTM)极高({val.pe_ttm:.1f})，估值泡沫风险")

        # PB 分析
        if val.pb is not None:
            pb_percentile, pb_label = self._pb_percentile_estimate(val.pb)
            total_evaluations += 1

            if val.pb < 1:
                buy_points += 2
                reasons.append(f"PB({val.pb:.2f})破净，安全边际高")
            elif val.pb < 1.5:
                buy_points += 1
                reasons.append(f"PB({val.pb:.2f})偏低，估值合理")
            elif val.pb < 3:
                reasons.append(f"PB({val.pb:.2f})适中")
            elif val.pb < 5:
                sell_points += 1
                reasons.append(f"PB({val.pb:.2f})偏高")
            else:
                sell_points += 2
                reasons.append(f"PB({val.pb:.2f})极高")

        # 市值分析
        market_cap = state.basic_info.market_cap
        if market_cap is not None:
            if market_cap < 1:
                sell_points += 2
                reasons.append(f"总市值{market_cap:.1f}亿，清盘风险高")
            elif market_cap < 5:
                sell_points += 1
                reasons.append(f"总市值{market_cap:.1f}亿，规模偏小")

        # 综合判断
        if total_evaluations == 0:
            return AgentSignal(
                signal=SignalType.HOLD,
                confidence=0.3,
                reasoning="估值数据不足",
            )

        net_score = (buy_points - sell_points) / total_evaluations

        if net_score > 1:
            signal = SignalType.BUY
        elif net_score < -1:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.9, 0.4 + abs(net_score) * 0.15)

        # 计算安全边际
        margin = self._compute_margin_of_safety(
            state.market_data.current_price,
            val.pe_ttm,  # 简化：用 PE 反推
        )

        # 写入估值信号子字段
        state.agent_signals.valuation = ValuationSignal(
            pe_percentile=pe_percentile,
            pb_percentile=pb_percentile,
            margin_of_safety=margin,
        )

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "估值中性",
        )
