"""绩效指标计算模块

年化收益率、最大回撤、夏普比率、Sortino 比率、Calmar 比率、胜率、Alpha/Beta、信息比率
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from app.config.settings import backtest_config


class MetricsCalculator:
    """绩效指标计算器"""

    def __init__(self, risk_free_rate: Optional[float] = None):
        self.risk_free_rate = risk_free_rate or backtest_config.risk_free_rate

    @staticmethod
    def annual_return(portfolio_values: pd.Series, periods_per_year: int = 252) -> float:
        """年化收益率"""
        if portfolio_values.empty or len(portfolio_values) < 2:
            return 0.0
        total_return = portfolio_values.iloc[-1] / portfolio_values.iloc[0] - 1
        n_days = len(portfolio_values)
        return float((1 + total_return) ** (periods_per_year / n_days) - 1)

    @staticmethod
    def max_drawdown(portfolio_values: pd.Series) -> float:
        """最大回撤"""
        if portfolio_values.empty or len(portfolio_values) < 2:
            return 0.0
        cummax = portfolio_values.cummax()
        drawdown = (portfolio_values - cummax) / cummax
        return float(drawdown.min())

    def sharpe_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """夏普比率"""
        if returns.empty or returns.std() == 0:
            return 0.0
        excess = returns - self.risk_free_rate / periods_per_year
        return float(np.sqrt(periods_per_year) * excess.mean() / returns.std())

    def sortino_ratio(self, returns: pd.Series, periods_per_year: int = 252) -> float:
        """Sortino 比率"""
        if returns.empty:
            return 0.0
        excess = returns - self.risk_free_rate / periods_per_year
        downside = returns[returns < 0]
        if downside.empty or downside.std() == 0:
            return float("inf") if excess.mean() > 0 else 0.0
        return float(np.sqrt(periods_per_year) * excess.mean() / downside.std())

    def calmar_ratio(self, returns: pd.Series, portfolio_values: pd.Series,
                     periods_per_year: int = 252) -> float:
        """Calmar 比率"""
        mdd = self.max_drawdown(portfolio_values)
        if mdd == 0:
            return 0.0
        annual_ret = self.annual_return(portfolio_values, periods_per_year)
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
        """计算 Alpha 和 Beta"""
        if returns.empty or benchmark_returns.empty:
            return 0.0, 1.0

        common_idx = returns.index.intersection(benchmark_returns.index)
        if len(common_idx) < 2:
            return 0.0, 1.0

        r = returns.loc[common_idx]
        b = benchmark_returns.loc[common_idx]

        cov_matrix = np.cov(r, b)
        beta = float(cov_matrix[0, 1] / cov_matrix[1, 1]) if cov_matrix[1, 1] != 0 else 1.0

        r_annual = self.annual_return_from_returns(r, periods_per_year)
        b_annual = self.annual_return_from_returns(b, periods_per_year)
        alpha = r_annual - (self.risk_free_rate + beta * (b_annual - self.risk_free_rate))

        return float(alpha), float(beta)

    @staticmethod
    def annual_return_from_returns(returns: pd.Series, periods_per_year: int = 252) -> float:
        """从日收益率计算年化收益"""
        if returns.empty:
            return 0.0
        cumulative = (1 + returns).prod()
        n_periods = len(returns)
        return float((cumulative ** (periods_per_year / n_periods) - 1))

    def information_ratio(self, returns: pd.Series, benchmark_returns: pd.Series) -> float:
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

    def evaluate(self, returns: pd.Series, portfolio_values: pd.Series,
                 benchmark_returns: Optional[pd.Series] = None) -> dict:
        """综合评估"""
        result = {
            "annual_return": round(self.annual_return(portfolio_values), 4),
            "max_drawdown": round(self.max_drawdown(portfolio_values), 4),
            "sharpe_ratio": round(self.sharpe_ratio(returns), 4),
            "sortino_ratio": round(self.sortino_ratio(returns), 4),
            "calmar_ratio": round(self.calmar_ratio(returns, portfolio_values), 4),
            "win_rate": round(self.win_rate(returns), 4),
        }

        if benchmark_returns is not None:
            alpha, beta = self.alpha_beta(returns, benchmark_returns)
            result["alpha"] = round(alpha, 4)
            result["beta"] = round(beta, 4)
            result["information_ratio"] = round(
                self.information_ratio(returns, benchmark_returns), 4
            )

        return result
