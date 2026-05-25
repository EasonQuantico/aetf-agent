"""趋势因子计算

MA 均线排列、MACD 信号、ADX 趋势强度
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import ETFState


class TrendFactor:
    """趋势因子引擎"""

    @staticmethod
    def ma_alignment(ma5: Optional[float], ma10: Optional[float],
                     ma20: Optional[float], ma60: Optional[float] = None) -> str:
        """MA 均线排列判断

        Returns:
            "bullish" / "bearish" / "neutral"
        """
        if ma5 is None or ma10 is None or ma20 is None:
            return "neutral"

        # 多头排列：MA5 > MA10 > MA20
        if ma5 > ma10 > ma20:
            if ma60 and ma20 > ma60:
                return "strong_bullish"
            return "bullish"

        # 空头排列：MA5 < MA10 < MA20
        if ma5 < ma10 < ma20:
            if ma60 and ma20 < ma60:
                return "strong_bearish"
            return "bearish"

        return "neutral"

    @staticmethod
    def macd_signal(macd_hist: Optional[float]) -> str:
        """MACD 信号判断"""
        if macd_hist is None:
            return "neutral"
        if macd_hist > 0:
            return "bullish"
        elif macd_hist < 0:
            return "bearish"
        return "neutral"

    @staticmethod
    def adx_strength(adx: Optional[float]) -> str:
        """ADX 趋势强度判断

        ADX > 25 = 有趋势
        """
        if adx is None:
            return "unknown"
        if adx > 40:
            return "very_strong"
        elif adx > 25:
            return "strong"
        elif adx > 20:
            return "moderate"
        else:
            return "weak"

    def compute(self, state: ETFState) -> dict:
        """计算趋势因子

        Returns:
            {
                "ma_alignment": str,      # 均线排列
                "macd_signal": str,        # MACD 信号
                "adx_strength": str,       # ADX 强度
                "trend_score": float,       # 趋势评分 0-1
            }
        """
        tech = state.technical_indicators

        ma_align = self.ma_alignment(tech.ma5, tech.ma10, tech.ma20, tech.ma60)
        macd_sig = self.macd_signal(tech.macd_hist)
        adx_str = self.adx_strength(tech.adx)

        # 综合趋势评分
        score = 0.5  # 中性基线
        if ma_align in ("bullish", "strong_bullish"):
            score += 0.2
        elif ma_align in ("bearish", "strong_bearish"):
            score -= 0.2

        if macd_sig == "bullish":
            score += 0.15
        elif macd_sig == "bearish":
            score -= 0.15

        if adx_str in ("strong", "very_strong"):
            score += 0.1 * (1 if ma_align in ("bullish", "strong_bullish") else -1)

        score = max(0, min(1, score))

        return {
            "ma_alignment": ma_align,
            "macd_signal": macd_sig,
            "adx_strength": adx_str,
            "trend_score": round(score, 4),
        }
