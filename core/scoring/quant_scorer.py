"""量化因子评分模块（权重 70%）

动量因子 15% + 估值因子 20% + 资金因子 15% + 趋势因子 10% + 波动因子 10%
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState
from core.quant.signals import SignalEngine


class QuantScorer:
    """量化因子评分器

    三层评分结构第一层：量化因子评分（权重 70%）
    """

    # 因子子权重（合计 70%）
    FACTOR_WEIGHTS = {
        "momentum": 0.15,     # 动量因子
        "valuation": 0.20,    # 估值因子
        "capital": 0.15,      # 资金因子
        "trend": 0.10,        # 趋势因子
        "volatility": 0.10,   # 波动因子
    }

    def __init__(self):
        self.signal_engine = SignalEngine()

    def _normalize_score(self, raw_score: float) -> float:
        """将 0-1 评分映射到 1-5"""
        return round(1 + raw_score * 4, 2)

    def compute_valuation_score(self, state: ETFState) -> float:
        """计算估值因子评分

        PE/PB 分位数 → 评分
        """
        val = state.valuation_data
        score = 0.5  # 中性基线

        # PE 分位数
        pe = val.pe_ttm
        if pe is not None:
            if pe < 0:
                score -= 0.3  # 亏损股
            elif pe < 15:
                score += 0.3  # 低 PE
            elif pe < 30:
                score += 0.1
            elif pe > 60:
                score -= 0.2  # 高 PE
            elif pe > 40:
                score -= 0.1

        # PB 分位数
        pb = val.pb
        if pb is not None:
            if pb < 0.8:
                score += 0.2  # 低 PB
            elif pb < 1.5:
                score += 0.1
            elif pb > 5:
                score -= 0.2
            elif pb > 3:
                score -= 0.1

        # PEG
        peg = val.peg
        if peg is not None:
            if 0 < peg < 1:
                score += 0.2  # PEG < 1 成长性好
            elif peg > 2:
                score -= 0.1

        return max(0, min(1, score))

    def compute(self, state: ETFState) -> dict:
        """计算量化因子评分

        Returns:
            {
                "factor_scores": dict,         # 各因子评分
                "weighted_score": float,        # 加权评分 0-1
                "normalized_score": float,       # 映射后评分 1-5
                "details": dict,                # 因子详情
            }
        """
        # 计算所有因子
        factor_results = self.signal_engine.compute_all_factors(state)

        # 估值因子（特殊计算）
        valuation_score = self.compute_valuation_score(state)

        # 收集各因子评分
        factor_scores = {
            "momentum": factor_results.get("momentum", {}).get("momentum_score", 0.5),
            "valuation": valuation_score,
            "capital": factor_results.get("capital", {}).get("capital_score", 0.5),
            "trend": factor_results.get("trend", {}).get("trend_score", 0.5),
            "volatility": factor_results.get("volatility", {}).get("volatility_score", 0.5),
        }

        # 加权计算
        weighted_score = 0
        for factor, weight in self.FACTOR_WEIGHTS.items():
            weighted_score += factor_scores.get(factor, 0.5) * weight

        # 归一化到总权重
        total_weight = sum(self.FACTOR_WEIGHTS.values())
        weighted_score /= total_weight if total_weight > 0 else 1

        normalized = self._normalize_score(weighted_score)

        return {
            "factor_scores": factor_scores,
            "weighted_score": round(weighted_score, 4),
            "normalized_score": normalized,
            "details": factor_results,
        }
