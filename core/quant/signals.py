"""信号生成引擎

因子聚合 + 阈值触发 → 统一信号
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, SignalType
from core.quant.factors.trend import TrendFactor
from core.quant.factors.momentum import MomentumFactor
from core.quant.factors.volatility import VolatilityFactor
from core.quant.factors.capital import CapitalFactor
from core.quant.factors.sentiment import SentimentFactor
from core.quant.factors.rotation import RotationFactor


class SignalEngine:
    """信号生成引擎

    聚合 5 大因子，生成统一交易信号
    """

    def __init__(self):
        self.trend_factor = TrendFactor()
        self.momentum_factor = MomentumFactor()
        self.volatility_factor = VolatilityFactor()
        self.capital_factor = CapitalFactor()
        self.sentiment_factor = SentimentFactor()
        self.rotation_factor = RotationFactor()

    # 因子权重
    FACTOR_WEIGHTS = {
        "momentum": 0.25,
        "valuation": 0.20,  # 估值因子由 valuation agent 提供
        "capital": 0.20,
        "trend": 0.15,
        "volatility": 0.10,
        "rotation": 0.10,
    }

    def compute_all_factors(self, state: ETFState) -> dict:
        """计算所有因子

        Returns:
            {
                "trend": dict,
                "momentum": dict,
                "volatility": dict,
                "capital": dict,
                "sentiment": dict,
                "rotation": dict,
            }
        """
        results = {}
        try:
            results["trend"] = self.trend_factor.compute(state)
        except Exception as e:
            logger.error(f"趋势因子计算失败: {e}")
            results["trend"] = {"trend_score": 0.5}

        try:
            results["momentum"] = self.momentum_factor.compute(state)
        except Exception as e:
            logger.error(f"动量因子计算失败: {e}")
            results["momentum"] = {"momentum_score": 0.5}

        try:
            results["volatility"] = self.volatility_factor.compute(state)
        except Exception as e:
            logger.error(f"波动因子计算失败: {e}")
            results["volatility"] = {"volatility_score": 0.5}

        try:
            results["capital"] = self.capital_factor.compute(state)
        except Exception as e:
            logger.error(f"资金因子计算失败: {e}")
            results["capital"] = {"capital_score": 0.5}

        try:
            results["sentiment"] = self.sentiment_factor.compute(state)
        except Exception as e:
            logger.error(f"情绪因子计算失败: {e}")
            results["sentiment"] = {"sentiment_score": 0.5}

        try:
            results["rotation"] = self.rotation_factor.compute(state)
        except Exception as e:
            logger.error(f"轮动因子计算失败: {e}")
            results["rotation"] = {"rotation_score": 0.5}

        return results

    def aggregate_signal(self, factor_results: dict) -> tuple[float, SignalType, str]:
        """聚合所有因子生成统一信号

        Returns:
            (composite_score, signal_type, reasoning)
        """
        # 获取各因子评分
        scores = {
            "trend": factor_results.get("trend", {}).get("trend_score", 0.5),
            "momentum": factor_results.get("momentum", {}).get("momentum_score", 0.5),
            "volatility": factor_results.get("volatility", {}).get("volatility_score", 0.5),
            "capital": factor_results.get("capital", {}).get("capital_score", 0.5),
            "sentiment": factor_results.get("sentiment", {}).get("sentiment_score", 0.5),
            "rotation": factor_results.get("rotation", {}).get("rotation_score", 0.5),
        }

        # 加权聚合
        composite = 0
        total_weight = 0
        for factor_name, weight in self.FACTOR_WEIGHTS.items():
            score = scores.get(factor_name, 0.5)
            composite += score * weight
            total_weight += weight

        if total_weight > 0:
            composite /= total_weight

        # 映射为信号
        if composite >= 0.65:
            signal = SignalType.BUY
        elif composite <= 0.35:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        # 生成推理链
        reasoning_parts = []
        for name, score in scores.items():
            if score > 0.6:
                reasoning_parts.append(f"{name}:看多({score:.2f})")
            elif score < 0.4:
                reasoning_parts.append(f"{name}:看空({score:.2f})")
            else:
                reasoning_parts.append(f"{name}:中性({score:.2f})")

        reasoning = f"综合评分{composite:.2f}，" + "，".join(reasoning_parts)

        return round(composite, 4), signal, reasoning

    def generate_signal(self, state: ETFState) -> dict:
        """为 ETFState 生成信号

        Returns:
            {
                "composite_score": float,
                "signal": SignalType,
                "reasoning": str,
                "factors": dict,
            }
        """
        factor_results = self.compute_all_factors(state)
        composite, signal, reasoning = self.aggregate_signal(factor_results)

        return {
            "composite_score": composite,
            "signal": signal,
            "reasoning": reasoning,
            "factors": factor_results,
        }
