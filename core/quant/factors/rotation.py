"""行业轮动因子计算

行业相对强度、行业资金流、行业拥挤度、轮动信号
"""

from typing import Optional
import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import ETFState
from core.data.astock.provider import get_data_provider


class RotationFactor:
    """行业轮动因子引擎"""

    def __init__(self):
        self.provider = get_data_provider()

    def compute_industry_relative_strength(
        self, etf_return: Optional[float], industry: str
    ) -> Optional[float]:
        """计算行业相对强度

        Args:
            etf_return: ETF 涨幅
            industry: 行业名称
        """
        if etf_return is None:
            return None
        try:
            # 获取行业板块数据
            sector_df = self.provider.get_industry_sectors()
            if sector_df.empty:
                return None
            # 尝试匹配行业
            matched = sector_df[sector_df["板块名称"].str.contains(industry, na=False)]
            if matched.empty:
                return None
            sector_return = safe_float(matched.iloc[0].get("涨跌幅"))
            if sector_return is None:
                return None
            return round(etf_return - sector_return, 2)
        except Exception as e:
            logger.debug(f"行业相对强度计算失败: {e}")
            return None

    def compute_industry_fund_flow(self, industry: str) -> Optional[str]:
        """计算行业资金流排名

        Returns:
            "strong_inflow" / "inflow" / "outflow" / "strong_outflow"
        """
        try:
            flow_df = self.provider.get_sector_fund_flow()
            if flow_df.empty:
                return None
            matched = flow_df[flow_df.get("名称", flow_df.get("板块", pd.Series())).str.contains(industry, na=False)]
            if matched.empty:
                return None
            net_inflow = safe_float(matched.iloc[0].get("主力净流入-净额") or matched.iloc[0].get("今日主力净流入-净额"))
            if net_inflow is None:
                return None
            if net_inflow > 1e9:
                return "strong_inflow"
            elif net_inflow > 0:
                return "inflow"
            elif net_inflow > -1e9:
                return "outflow"
            else:
                return "strong_outflow"
        except Exception as e:
            logger.debug(f"行业资金流计算失败: {e}")
            return None

    def compute(self, state: ETFState) -> dict:
        """计算行业轮动因子

        Returns:
            {
                "industry_relative_strength": float,    # 行业相对强度
                "industry_fund_flow": str,              # 行业资金流信号
                "rotation_signal": str,                 # 轮动信号
                "rotation_score": float,               # 轮动评分 0-1
            }
        """
        industry = state.basic_info.industry
        change_pct = state.market_data.change_pct

        rel_strength = self.compute_industry_relative_strength(change_pct, industry)
        industry_flow = self.compute_industry_fund_flow(industry)

        # 轮动信号
        rotation_signal = "neutral"
        if rel_strength is not None and rel_strength > 3:
            rotation_signal = "leading"
        elif rel_strength is not None and rel_strength < -3:
            rotation_signal = "lagging"

        # 轮动评分
        score = 0.5
        if rel_strength is not None:
            score = max(0, min(1, 0.5 + rel_strength / 20))
        if industry_flow == "strong_inflow":
            score = min(1, score + 0.15)
        elif industry_flow == "inflow":
            score = min(1, score + 0.08)
        elif industry_flow == "outflow":
            score = max(0, score - 0.08)
        elif industry_flow == "strong_outflow":
            score = max(0, score - 0.15)

        return {
            "industry_relative_strength": rel_strength,
            "industry_fund_flow": industry_flow or "unknown",
            "rotation_signal": rotation_signal,
            "rotation_score": round(score, 4),
        }


def safe_float(val) -> Optional[float]:
    """安全转换 float"""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None
