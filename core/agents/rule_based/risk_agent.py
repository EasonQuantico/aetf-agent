"""风险 Agent（规则型）

VaR/波动率/流动性 —— 纯量化计算，不调用 LLM
"""

from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, RiskSignal


class RiskAgent:
    """风险 Agent

    规则型 Agent：基于风险指标计算
    """

    name = "risk_agent"
    description = "风险分析 Agent（规则型）"

    # 风险评分阈值
    VOLATILITY_THRESHOLDS = {
        "low": 0.15,
        "moderate": 0.25,
        "high": 0.35,
    }

    def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF 风险

        Returns:
            AgentSignal
        """
        risk = state.risk_metrics
        reasons = []
        risk_score = 0  # 0=低风险, 5=极高风险

        # 波动率风险
        vol = risk.volatility_30d
        if vol is not None:
            if vol > 0.35:
                risk_score += 2
                reasons.append(f"30日波动率极高({vol:.2%})")
            elif vol > 0.25:
                risk_score += 1
                reasons.append(f"30日波动率偏高({vol:.2%})")
            else:
                reasons.append(f"30日波动率正常({vol:.2%})")

        # 最大回撤风险
        mdd = risk.max_drawdown_1y
        if mdd is not None:
            if mdd < -0.30:
                risk_score += 2
                reasons.append(f"1年最大回撤严重({mdd:.2%})")
            elif mdd < -0.20:
                risk_score += 1
                reasons.append(f"1年最大回撤较大({mdd:.2%})")
            else:
                reasons.append(f"1年最大回撤可控({mdd:.2%})")

        # 流动性风险
        liquidity = risk.liquidity_score
        if liquidity is not None:
            if liquidity < 0.1:
                risk_score += 2
                reasons.append(f"流动性极差({liquidity:.2f})")
            elif liquidity < 0.3:
                risk_score += 1
                reasons.append(f"流动性较差({liquidity:.2f})")
            else:
                reasons.append(f"流动性正常({liquidity:.2f})")

        # 清盘风险
        if risk.delisting_risk == "high":
            risk_score += 3
            reasons.append("存在清盘风险")
        elif risk.delisting_risk == "moderate":
            risk_score += 1
            reasons.append("清盘风险提示")

        # VaR
        var = risk.var_95
        if var is not None:
            if var < -0.05:
                risk_score += 1
                reasons.append(f"VaR(95%)较大({var:.2%})")

        # 映射为信号
        if risk_score >= 5:
            signal = SignalType.SELL
            confidence = 0.9
        elif risk_score >= 3:
            signal = SignalType.SELL
            confidence = 0.7
        elif risk_score >= 2:
            signal = SignalType.HOLD
            confidence = 0.6
        else:
            signal = SignalType.BUY
            confidence = 0.5

        # 写入风险信号子字段
        risk_level = "low"
        if risk_score >= 5:
            risk_level = "extreme"
        elif risk_score >= 3:
            risk_level = "high"
        elif risk_score >= 2:
            risk_level = "moderate"

        state.agent_signals.risk = RiskSignal(
            var_95=var,
            risk_score=risk_score,
            risk_level=risk_level,
        )

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "风险可控",
        )
