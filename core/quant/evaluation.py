"""策略评估指标

年化收益率、夏普比率、Sortino 比率、Calmar 比率、胜率、Alpha/Beta、信息比率
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from app.config.settings import backtest_config


class EvaluationEngine:
    """策略评估引擎"""

    def __init__(self, risk_free_rate: Optional[float] = None):
        self.risk_free_rate = risk_free_rate or backtest_config.risk_free_rate

    @staticmethod
    def annual_return(returns: pd.Series, periods_per_year: int = 252) -> float:
        """年化收益率"""
        if returns.empty:
            return 0.0
        cumulative = (1 + returns).prod()
        n_periods = len(returns)
        return float((cumulative ** (periods_per_year / n_periods) - 1))

    @staticmethod
    def max_drawdown(returns: pd.Series) -> float:
        """最大回撤"""
        if returns.empty:
            return 0.0
        cumulative = (1 + returns).cumprod()
        running_max = cumulative.cummax()
        drawdown = (cumulative - running_max) / running_max
        return float(drawdown.min())

    def sharpe_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """夏普比率"""
        if returns.empty or returns.std() == 0:
            return 0.0
        excess = returns - self.risk_free_rate / periods_per_year
        return float(np.sqrt(periods_per_year) * excess.mean() / returns.std())

    def sortino_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """Sortino 比率（下行风险调整）"""
        if returns.empty:
            return 0.0
        excess = returns - self.risk_free_rate / periods_per_year
        downside = returns[returns < 0]
        if downside.empty or downside.std() == 0:
            return float("inf") if excess.mean() > 0 else 0.0
        return float(np.sqrt(periods_per_year) * excess.mean() / downside.std())

    def calmar_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """Calmar 比率（最大回撤调整）"""
        mdd = self.max_drawdown(returns)
        if mdd == 0:
            return 0.0
        annual_ret = self.annual_return(returns, periods_per_year)
        return float(annual_ret / abs(mdd))

    @staticmethod
    def win_rate(returns: pd.Series) -> float:
        """胜率"""
        if returns.empty:
            return 0.0
        return float((returns > 0).sum() / len(returns))

    def alpha_beta(
        self, returns: pd.Series, benchmark_returns: pd.Series, periods_per_year: int = 252
    ) -> tuple[float, float]:
        """计算 Alpha 和 Beta

        Returns:
            (alpha, beta)
        """
        if returns.empty or benchmark_returns.empty:
            return 0.0, 1.0

        # 对齐
        common_idx = returns.index.intersection(benchmark_returns.index)
        if len(common_idx) < 2:
            return 0.0, 1.0

        r = returns.loc[common_idx]
        b = benchmark_returns.loc[common_idx]

        # Beta = Cov(R, B) / Var(B)
        cov_matrix = np.cov(r, b)
        beta = float(cov_matrix[0, 1] / cov_matrix[1, 1]) if cov_matrix[1, 1] != 0 else 1.0

        # Alpha = R_annual - [Rf + Beta * (B_annual - Rf)]
        r_annual = self.annual_return(r, periods_per_year)
        b_annual = self.annual_return(b, periods_per_year)
        alpha = r_annual - (self.risk_free_rate + beta * (b_annual - self.risk_free_rate))

        return float(alpha), float(beta)

    @staticmethod
    def turnover(weights_history: list[dict[str, float]]) -> float:
        """换手率

        Args:
            weights_history: 权重变化历史
        """
        if len(weights_history) < 2:
            return 0.0

        total_turnover = 0
        for i in range(1, len(weights_history)):
            prev = weights_history[i - 1]
            curr = weights_history[i]
            all_codes = set(prev.keys()) | set(curr.keys())
            for code in all_codes:
                total_turnover += abs(curr.get(code, 0) - prev.get(code, 0))

        return round(total_turnover / (2 * (len(weights_history) - 1)), 4)

    def information_ratio(
        self, returns: pd.Series, benchmark_returns: pd.Series
    ) -> float:
        """信息比率"""
        if returns.empty or benchmark_returns.empty:
            return 0.0

        common_idx = returns.index.intersection(benchmark_returns.index)
        if len(common_idx) < 2:
            return 0.0

        active = returns.loc[common_idx] - benchmark_returns.loc[common_idx]
        if active.std() == 0:
            return 0.0

        return float(active.mean() / active.std() * np.sqrt(252))

    def evaluate(
        self,
        returns: pd.Series,
        benchmark_returns: Optional[pd.Series] = None,
        weights_history: Optional[list[dict[str, float]]] = None,
    ) -> dict:
        """综合评估

        Returns:
            dict: 所有评估指标
        """
        results = {
            "annual_return": round(self.annual_return(returns), 4),
            "max_drawdown": round(self.max_drawdown(returns), 4),
            "sharpe_ratio": round(self.sharpe_ratio(returns), 4),
            "sortino_ratio": round(self.sortino_ratio(returns), 4),
            "calmar_ratio": round(self.calmar_ratio(returns), 4),
            "win_rate": round(self.win_rate(returns), 4),
        }

        if benchmark_returns is not None:
            alpha, beta = self.alpha_beta(returns, benchmark_returns)
            results["alpha"] = round(alpha, 4)
            results["beta"] = round(beta, 4)
            results["information_ratio"] = round(
                self.information_ratio(returns, benchmark_returns), 4
            )

        if weights_history is not None:
            results["turnover"] = self.turnover(weights_history)

        return results
