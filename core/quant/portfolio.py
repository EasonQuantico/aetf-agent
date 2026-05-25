"""组合构建引擎

权重分配 + 行业分散
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, SignalType


class PortfolioEngine:
    """组合构建引擎

    根据信号和风险约束构建投资组合
    """

    # 行业集中度上限
    MAX_INDUSTRY_WEIGHT = 0.40  # 40%
    MAX_SINGLE_ETF_WEIGHT = 0.15  # 15%

    def __init__(self):
        self.positions = {}  # code → weight

    def compute_weights(
        self, states: list[ETFState], method: str = "equal_weight"
    ) -> dict[str, float]:
        """计算组合权重

        Args:
            states: ETFState 列表
            method: 权重分配方法
                - equal_weight: 等权重
                - score_weight: 按评分加权
                - risk_parity: 风险平价（简化版）

        Returns:
            {code: weight}
        """
        if not states:
            return {}

        # 过滤掉无买入信号的
        buy_states = [s for s in states if s.score.recommendation == SignalType.BUY]
        if not buy_states:
            # 如果没有买入信号，取评分最高的 N 个
            buy_states = sorted(states, key=lambda s: s.score.final_score or 0, reverse=True)[:10]

        if method == "equal_weight":
            return self._equal_weight(buy_states)
        elif method == "score_weight":
            return self._score_weight(buy_states)
        elif method == "risk_parity":
            return self._risk_parity_weight(buy_states)
        else:
            return self._equal_weight(buy_states)

    def _equal_weight(self, states: list[ETFState]) -> dict[str, float]:
        """等权重分配"""
        n = len(states)
        if n == 0:
            return {}
        weight = min(1.0 / n, self.MAX_SINGLE_ETF_WEIGHT)
        total = weight * n
        # 归一化
        return {s.basic_info.code: round(weight / total, 4) for s in states}

    def _score_weight(self, states: list[ETFState]) -> dict[str, float]:
        """按评分加权"""
        scores = {}
        for s in states:
            score = s.score.final_score or 3.0
            scores[s.basic_info.code] = max(score, 0.1)

        total = sum(scores.values())
        if total == 0:
            return self._equal_weight(states)

        weights = {code: round(score / total, 4) for code, score in scores.items()}

        # 约束检查
        weights = self._apply_constraints(weights, states)
        return weights

    def _risk_parity_weight(self, states: list[ETFState]) -> dict[str, float]:
        """简化风险平价（按波动率倒数加权）"""
        inv_vols = {}
        for s in states:
            vol = s.risk_metrics.volatility_30d or 0.25
            inv_vols[s.basic_info.code] = 1.0 / max(vol, 0.01)

        total = sum(inv_vols.values())
        if total == 0:
            return self._equal_weight(states)

        weights = {code: round(iv / total, 4) for code, iv in inv_vols.items()}
        weights = self._apply_constraints(weights, states)
        return weights

    def _apply_constraints(
        self, weights: dict[str, float], states: list[ETFState]
    ) -> dict[str, float]:
        """应用约束条件

        1. 单个 ETF 权重不超过上限
        2. 行业集中度不超过上限
        """
        # 构建代码→行业映射
        code_to_industry = {}
        for s in states:
            code_to_industry[s.basic_info.code] = s.basic_info.industry

        # 约束单个 ETF 权重
        for code in weights:
            weights[code] = min(weights[code], self.MAX_SINGLE_ETF_WEIGHT)

        # 约束行业集中度
        industry_weights = {}
        for code, weight in weights.items():
            ind = code_to_industry.get(code, "unknown")
            industry_weights[ind] = industry_weights.get(ind, 0) + weight

        for ind, ind_w in industry_weights.items():
            if ind_w > self.MAX_INDUSTRY_WEIGHT:
                # 按比例缩减该行业 ETF 权重
                scale = self.MAX_INDUSTRY_WEIGHT / ind_w
                for code, w in weights.items():
                    if code_to_industry.get(code) == ind:
                        weights[code] = round(w * scale, 4)

        # 归一化
        total = sum(weights.values())
        if total > 0:
            weights = {code: round(w / total, 4) for code, w in weights.items()}

        return weights

    def check_portfolio_risk(self, states: list[ETFState], weights: dict[str, float]) -> dict:
        """检查组合风险

        Returns:
            {
                "industry_concentration": dict,  # 行业集中度
                "max_single_weight": float,      # 最大单只权重
                "warnings": list[str],           # 风险警告
            }
        """
        warnings = []
        code_to_industry = {s.basic_info.code: s.basic_info.industry for s in states}

        # 行业集中度
        industry_weights = {}
        for code, weight in weights.items():
            ind = code_to_industry.get(code, "unknown")
            industry_weights[ind] = industry_weights.get(ind, 0) + weight

        for ind, w in industry_weights.items():
            if w > self.MAX_INDUSTRY_WEIGHT:
                warnings.append(f"行业集中度过高: {ind} = {w:.1%}")

        # 最大单只权重
        max_weight = max(weights.values()) if weights else 0
        if max_weight > self.MAX_SINGLE_ETF_WEIGHT:
            warnings.append(f"单只ETF权重过高: {max_weight:.1%}")

        # 波动率检查
        portfolio_vol = 0
        for s in states:
            w = weights.get(s.basic_info.code, 0)
            vol = s.risk_metrics.volatility_30d or 0.25
            portfolio_vol += w * vol
        if portfolio_vol > 0.30:
            warnings.append(f"组合波动率偏高: {portfolio_vol:.2%}")

        return {
            "industry_concentration": industry_weights,
            "max_single_weight": round(max_weight, 4),
            "portfolio_volatility": round(portfolio_vol, 4),
            "warnings": warnings,
        }
