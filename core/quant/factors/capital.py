"""资金因子计算

北向资金净流向、主力净流入、ETF 份额变化
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState


class CapitalFactor:
    """资金因子引擎"""

    @staticmethod
    def northbound_signal(northbound_net: Optional[float]) -> str:
        """北向资金信号判断

        Args:
            northbound_net: 北向资金净流入（元）
        """
        if northbound_net is None:
            return "unknown"
        if northbound_net > 1e8:  # > 1 亿
            return "strong_inflow"
        elif northbound_net > 0:
            return "inflow"
        elif northbound_net > -1e8:
            return "outflow"
        else:
            return "strong_outflow"

    @staticmethod
    def main_flow_signal(main_net: Optional[float]) -> str:
        """主力资金信号判断"""
        if main_net is None:
            return "unknown"
        if main_net > 5e7:  # > 5000 万
            return "strong_inflow"
        elif main_net > 0:
            return "inflow"
        elif main_net > -5e7:
            return "outflow"
        else:
            return "strong_outflow"

    @staticmethod
    def margin_signal(margin_balance: Optional[float]) -> str:
        """融资融券信号"""
        if margin_balance is None:
            return "unknown"
        # 简单判断（后续可加入趋势分析）
        return "normal"

    def compute(self, state: ETFState) -> dict:
        """计算资金因子

        Returns:
            {
                "northbound_signal": str,      # 北向资金信号
                "main_flow_signal": str,       # 主力资金信号
                "margin_signal": str,          # 融资融券信号
                "capital_score": float,        # 资金评分 0-1
            }
        """
        cf = state.capital_flow

        nb_signal = self.northbound_signal(cf.northbound_net)
        mf_signal = self.main_flow_signal(cf.main_net_inflow)
        mg_signal = self.margin_signal(cf.margin_balance)

        # 资金评分
        score = 0.5  # 中性基线

        # 北向资金
        if nb_signal == "strong_inflow":
            score += 0.2
        elif nb_signal == "inflow":
            score += 0.1
        elif nb_signal == "outflow":
            score -= 0.1
        elif nb_signal == "strong_outflow":
            score -= 0.2

        # 主力资金
        if mf_signal == "strong_inflow":
            score += 0.15
        elif mf_signal == "inflow":
            score += 0.08
        elif mf_signal == "outflow":
            score -= 0.08
        elif mf_signal == "strong_outflow":
            score -= 0.15

        score = max(0, min(1, score))

        return {
            "northbound_signal": nb_signal,
            "main_flow_signal": mf_signal,
            "margin_signal": mg_signal,
            "capital_score": round(score, 4),
        }
