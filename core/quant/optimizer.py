"""权重优化器

基于因子评分和风险约束的组合权重优化
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState


class PortfolioOptimizer:
    """组合权重优化器"""

    def __init__(self):
        self.max_single_weight = 0.15
        self.max_industry_weight = 0.40
        self.target_count = 10  # 目标持仓数量

    def optimize(
        self, states: list[ETFState], method: str = "score_optimized"
    ) -> dict[str, float]:
        """优化组合权重

        Args:
            states: ETFState 列表
            method: 优化方法

        Returns:
            {code: weight}
        """
        if not states:
            return {}

        # 按综合评分排序
        ranked = sorted(
            states,
            key=lambda s: s.score.final_score or 0,
            reverse=True,
        )

        # 取 Top N
        selected = ranked[: self.target_count]

        if method == "score_optimized":
            return self._score_optimized(selected)
        else:
            return self._equal_weight(selected)

    def _equal_weight(self, states: list[ETFState]) -> dict[str, float]:
        """等权重"""
        n = len(states)
        if n == 0:
            return {}
        w = min(1.0 / n, self.max_single_weight)
        total = w * n
        return {s.basic_info.code: round(w / total, 4) for s in states}

    def _score_optimized(self, states: list[ETFState]) -> dict[str, float]:
        """评分优化权重

        根据综合评分和风险评分联合优化
        """
        raw_weights = {}
        for s in states:
            # 综合评分 + 风险评分
            score = s.score.final_score or 3.0
            risk = s.risk_metrics.liquidity_score or 0.5

            # 综合权重 = 评分 × 风险调整
            # 高风险降低权重
            risk_adj = min(risk, 0.8)  # 上限 0.8
            raw_weights[s.basic_info.code] = score * risk_adj

        total = sum(raw_weights.values())
        if total == 0:
            return self._equal_weight(states)

        weights = {code: round(w / total, 4) for code, w in raw_weights.items()}

        # 应用约束
        weights = self._apply_constraints(weights, states)
        return weights

    def _apply_constraints(
        self, weights: dict[str, float], states: list[ETFState]
    ) -> dict[str, float]:
        """应用权重约束"""
        code_to_industry = {s.basic_info.code: s.basic_info.industry for s in states}

        # 单只权重上限
        for code in weights:
            weights[code] = min(weights[code], self.max_single_weight)

        # 行业集中度上限
        industry_weights = {}
        for code, w in weights.items():
            ind = code_to_industry.get(code, "unknown")
            industry_weights[ind] = industry_weights.get(ind, 0) + w

        for ind, ind_w in industry_weights.items():
            if ind_w > self.max_industry_weight:
                scale = self.max_industry_weight / ind_w
                for code, w in weights.items():
                    if code_to_industry.get(code) == ind:
                        weights[code] = round(w * scale, 4)

        # 归一化
        total = sum(weights.values())
        if total > 0:
            weights = {code: round(w / total, 4) for code, w in weights.items()}

        return weights
