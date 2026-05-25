"""波动因子计算

ATR、历史波动率、下行波动率
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import ETFState
from core.data.astock.provider import get_data_provider


class VolatilityFactor:
    """波动因子引擎"""

    def __init__(self):
        self.provider = get_data_provider()

    @staticmethod
    def historical_volatility(hist_df: pd.DataFrame, period: int = 20) -> Optional[float]:
        """计算历史波动率（年化）

        Args:
            hist_df: 历史K线
            period: 计算周期
        """
        if hist_df.empty or len(hist_df) < period + 1:
            return None
        close = hist_df["close"].astype(float)
        returns = close.pct_change().dropna().tail(period)
        return round(float(returns.std() * np.sqrt(252)), 4)

    @staticmethod
    def downside_volatility(hist_df: pd.DataFrame, period: int = 20) -> Optional[float]:
        """计算下行波动率（仅统计负收益波动）

        Args:
            hist_df: 历史K线
            period: 计算周期
        """
        if hist_df.empty or len(hist_df) < period + 1:
            return None
        close = hist_df["close"].astype(float)
        returns = close.pct_change().dropna().tail(period)
        neg_returns = returns[returns < 0]
        if neg_returns.empty:
            return 0.0
        return round(float(neg_returns.std() * np.sqrt(252)), 4)

    @staticmethod
    def volatility_percentile(vol: Optional[float],
                               thresholds: Optional[dict] = None) -> str:
        """波动率分位数等级

        Returns:
            "low" / "moderate" / "high" / "extreme"
        """
        if vol is None:
            return "unknown"
        th = thresholds or {"low": 0.15, "moderate": 0.25, "high": 0.35}
        if vol < th["low"]:
            return "low"
        elif vol < th["moderate"]:
            return "moderate"
        elif vol < th["high"]:
            return "high"
        else:
            return "extreme"

    def compute(self, state: ETFState) -> dict:
        """计算波动因子

        Returns:
            {
                "hist_vol_20d": float,       # 20日历史波动率
                "hist_vol_60d": float,       # 60日历史波动率
                "downside_vol": float,        # 下行波动率
                "vol_percentile": str,        # 波动率等级
                "atr": float,                # ATR
                "volatility_score": float,   # 波动评分 0-1（低波动高分）
            }
        """
        code = state.basic_info.code
        hist_df = self.provider.get_etf_hist(code)

        vol_20d = self.historical_volatility(hist_df, 20)
        vol_60d = self.historical_volatility(hist_df, 60)
        down_vol = self.downside_volatility(hist_df, 20)
        vol_pct = self.volatility_percentile(vol_20d)

        # ATR（从 state 获取）
        atr = state.technical_indicators.atr

        # 波动评分（低波动 → 高分，高波动 → 低分）
        score = 0.5
        if vol_20d is not None:
            # 波动率 < 15% → 高分，> 35% → 低分
            score = max(0, min(1, 1 - (vol_20d - 0.10) / 0.30))
        if down_vol is not None:
            down_score = max(0, min(1, 1 - (down_vol - 0.08) / 0.25))
            score = 0.6 * score + 0.4 * down_score

        return {
            "hist_vol_20d": vol_20d,
            "hist_vol_60d": vol_60d,
            "downside_vol": down_vol,
            "vol_percentile": vol_pct,
            "atr": atr,
            "volatility_score": round(score, 4),
        }
