"""评分映射模块

Agent 综合信号 [-1, +1] → 线性映射 → 最终评分 [1, 5]
"""

from core.data.schema import ETFState, SignalType


class ScoreMapper:
    """评分映射器

    映射关系：
      -1.0 → 1.0 分（强烈卖出）
      -0.5 → 2.0 分（卖出）
       0.0 → 3.0 分（中性/持有）
      +0.5 → 4.0 分（买入）
      +1.0 → 5.0 分（强烈买入）
    """

    @staticmethod
    def signal_to_score(signal_value: float) -> float:
        """将 [-1, +1] 信号映射到 [1, 5] 评分

        线性映射: score = 3 + signal_value * 2

        Args:
            signal_value: 信号值 [-1, +1]

        Returns:
            评分 [1, 5]
        """
        signal_value = max(-1, min(1, signal_value))
        return round(3 + signal_value * 2, 2)

    @staticmethod
    def score_to_signal(score: float) -> SignalType:
        """将评分 [1, 5] 映射到信号

        >= 3.5 → buy
        <= 2.0 → sell
        else → hold
        """
        if score >= 3.5:
            return SignalType.BUY
        elif score <= 2.0:
            return SignalType.SELL
        else:
            return SignalType.HOLD

    @staticmethod
    def score_to_label(score: float) -> str:
        """评分 → 文字标签"""
        if score >= 4.5:
            return "强烈买入"
        elif score >= 3.5:
            return "买入"
        elif score >= 3.5:
            return "偏多持有"
        elif score >= 2.5:
            return "中性持有"
        elif score >= 2.0:
            return "偏空持有"
        elif score >= 1.5:
            return "卖出"
        else:
            return "强烈卖出"

    @staticmethod
    def score_to_color(score: float) -> str:
        """评分 → 颜色标识"""
        if score >= 3.5:
            return "green"
        elif score >= 3.0:
            return "yellow"
        else:
            return "red"

    def compute_final_score(
        self,
        quant_score: float,
        agent_score: float,
        sentiment_score: float,
        quant_weight: float = 0.70,
        agent_weight: float = 0.25,
        sentiment_weight: float = 0.10,
    ) -> dict:
        """计算最终综合评分

        最终评分 = 量化因子评分 × 70% + Agent 意见评分 × 20% + 新闻情绪微调 × 10%

        Args:
            quant_score: 量化因子评分 1-5
            agent_score: Agent 意见评分 1-5
            sentiment_score: 情绪微调评分 1-5
            quant_weight: 量化权重
            agent_weight: Agent 权重
            sentiment_weight: 情绪权重

        Returns:
            {
                "quant_factor_score": float,
                "agent_opinion_score": float,
                "sentiment_adjust": float,
                "final_score": float,
                "recommendation": SignalType,
                "label": str,
                "color": str,
            }
        """
        final = (
            quant_score * quant_weight
            + agent_score * agent_weight
            + sentiment_score * sentiment_weight
        )

        recommendation = self.score_to_signal(final)
        label = self.score_to_label(final)
        color = self.score_to_color(final)

        return {
            "quant_factor_score": round(quant_score, 2),
            "agent_opinion_score": round(agent_score, 2),
            "sentiment_adjust": round(sentiment_score, 2),
            "final_score": round(final, 2),
            "recommendation": recommendation,
            "label": label,
            "color": color,
        }
