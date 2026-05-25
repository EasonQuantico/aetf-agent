"""动量因子计算

近一月涨幅、近三月涨幅、相对强度
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import ETFState
from core.data.astock.provider import get_data_provider


class MomentumFactor:
    """动量因子引擎"""

    def __init__(self):
        self.provider = get_data_provider()

    @staticmethod
    def compute_return(hist_df: pd.DataFrame, period: int) -> Optional[float]:
        """计算指定周期的收益率

        Args:
            hist_df: 历史K线
            period: 天数
        """
        if hist_df.empty or len(hist_df) < period:
            return None
        close = hist_df["close"].astype(float)
        try:
            return round(float((close.iloc[-1] / close.iloc[-period] - 1) * 100), 2)
        except (ZeroDivisionError, IndexError):
            return None

    @staticmethod
    def relative_strength(etf_return: Optional[float],
                          benchmark_return: Optional[float]) -> Optional[float]:
        """计算相对强度（超额收益）"""
        if etf_return is None or benchmark_return is None:
            return None
        return round(etf_return - benchmark_return, 2)

    def compute(self, state: ETFState) -> dict:
        """计算动量因子

        Returns:
            {
                "return_1m": float,        # 近一月涨幅 %
                "return_3m": float,        # 近三月涨幅 %
                "return_1m_rank": str,      # 涨幅排名等级
                "momentum_score": float,    # 动量评分 0-1
            }
        """
        code = state.basic_info.code

        # 获取历史数据
        hist_df = self.provider.get_etf_hist(code)
        if hist_df.empty:
            return {
                "return_1m": None,
                "return_3m": None,
                "return_1m_rank": "unknown",
                "momentum_score": 0.5,
            }

        ret_1m = self.compute_return(hist_df, 20)
        ret_3m = self.compute_return(hist_df, 60)

        # 涨幅排名等级
        rank = "neutral"
        if ret_1m is not None:
            if ret_1m > 10:
                rank = "strong_up"
            elif ret_1m > 5:
                rank = "up"
            elif ret_1m > -5:
                rank = "neutral"
            elif ret_1m > -10:
                rank = "down"
            else:
                rank = "strong_down"

        # 动量评分
        score = 0.5
        if ret_1m is not None:
            # 将涨幅映射到 0-1，以 ±20% 为界
            score = max(0, min(1, 0.5 + ret_1m / 40))
        if ret_3m is not None:
            score_3m = max(0, min(1, 0.5 + ret_3m / 60))
            score = 0.6 * score + 0.4 * score_3m  # 近1月权重更大

        return {
            "return_1m": ret_1m,
            "return_3m": ret_3m,
            "return_1m_rank": rank,
            "momentum_score": round(score, 4),
        }
