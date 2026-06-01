"""改进的评分系统 - 符合金融市场逻辑

评分体系：
1. 量化因子评分 (40%)
   - 动量因子 (15%)
   - 估值因子 (20%)
   - 流动性因子 (5%)

2. Agent评分 (40%)
   - 技术分析 (15%)
   - 风险评估 (10%)
   - 基本面分析 (15%)

3. 情绪微调 (20%)
   - 资金流向 (10%)
   - 市场情绪 (10%)
"""

import math
from typing import Optional
from loguru import logger


class ImprovedScoringSystem:
    """改进的评分系统

    符合金融市场逻辑，考虑多个维度的因素。
    """

    def __init__(self):
        # 评分权重
        self.weights = {
            "quant": 0.40,      # 量化因子
            "agent": 0.40,      # Agent评分
            "sentiment": 0.20,  # 情绪微调
        }

        # 量化因子权重
        self.quant_weights = {
            "momentum": 0.15,   # 动量因子
            "valuation": 0.20,  # 估值因子
            "liquidity": 0.05,  # 流动性因子
        }

        # Agent评分权重
        self.agent_weights = {
            "technical": 0.15,  # 技术分析
            "risk": 0.10,       # 风险评估
            "fundamental": 0.15,  # 基本面分析
        }

        # 情绪微调权重
        self.sentiment_weights = {
            "capital_flow": 0.10,  # 资金流向
            "market_sentiment": 0.10,  # 市场情绪
        }

    def score(self, item: dict) -> dict:
        """计算综合评分

        Args:
            item: 包含以下字段的字典
                - change_pct: 涨跌幅
                - pe_ttm: 市盈率
                - pb: 市净率
                - turnover_rate: 换手率
                - volume_amount: 成交额
                - industry: 行业

        Returns:
            评分结果字典
        """
        # 提取数据
        change_pct = self._safe_float(item.get("change_pct"))
        pe = self._safe_float(item.get("pe_ttm"))
        pb = self._safe_float(item.get("pb"))
        turnover = self._safe_float(item.get("turnover_rate"))
        volume = self._safe_float(item.get("volume_amount"))
        industry = item.get("industry", "")

        # 计算各维度评分
        momentum_score = self._calc_momentum(change_pct)
        valuation_score = self._calc_valuation(pe, pb, industry)
        liquidity_score = self._calc_liquidity(turnover, volume)

        technical_score = self._calc_technical(change_pct)
        risk_score = self._calc_risk(pe, pb, turnover)
        fundamental_score = self._calc_fundamental(pe, pb, industry)

        capital_flow_score = self._calc_capital_flow(item)
        market_sentiment_score = self._calc_market_sentiment(change_pct, turnover)

        # 计算量化因子评分
        quant_score = (
            momentum_score * self.quant_weights["momentum"] +
            valuation_score * self.quant_weights["valuation"] +
            liquidity_score * self.quant_weights["liquidity"]
        ) / sum(self.quant_weights.values())

        # 计算Agent评分
        agent_score = (
            technical_score * self.agent_weights["technical"] +
            risk_score * self.agent_weights["risk"] +
            fundamental_score * self.agent_weights["fundamental"]
        ) / sum(self.agent_weights.values())

        # 计算情绪微调评分
        sentiment_score = (
            capital_flow_score * self.sentiment_weights["capital_flow"] +
            market_sentiment_score * self.sentiment_weights["market_sentiment"]
        ) / sum(self.sentiment_weights.values())

        # 综合评分
        final_score = (
            quant_score * self.weights["quant"] +
            agent_score * self.weights["agent"] +
            sentiment_score * self.weights["sentiment"]
        )

        # 确定推荐
        recommendation = self._get_recommendation(final_score, pe, pb, change_pct)

        return {
            "quant_score": round(quant_score, 2),
            "agent_score": round(agent_score, 2),
            "sentiment_score": round(sentiment_score, 2),
            "final_score": round(final_score, 2),
            "recommendation": recommendation,
            "details": {
                "momentum": round(momentum_score, 2),
                "valuation": round(valuation_score, 2),
                "liquidity": round(liquidity_score, 2),
                "technical": round(technical_score, 2),
                "risk": round(risk_score, 2),
                "fundamental": round(fundamental_score, 2),
                "capital_flow": round(capital_flow_score, 2),
                "market_sentiment": round(market_sentiment_score, 2),
            },
            "score_type": "improved",
        }

    def _calc_momentum(self, change_pct: Optional[float]) -> float:
        """计算动量因子评分 (1-5)

        逻辑：
        - 强势上涨 (>5%): 4.5-5.0
        - 温和上涨 (1-5%): 3.5-4.5
        - 横盘 (-1% ~ 1%): 2.5-3.5
        - 温和下跌 (-5% ~ -1%): 1.5-2.5
        - 强势下跌 (<-5%): 1.0-1.5
        """
        if change_pct is None:
            return 3.0

        if change_pct >= 8:
            return 5.0
        elif change_pct >= 5:
            return 4.5
        elif change_pct >= 3:
            return 4.0
        elif change_pct >= 1:
            return 3.5
        elif change_pct >= 0:
            return 3.0
        elif change_pct >= -1:
            return 2.5
        elif change_pct >= -3:
            return 2.0
        elif change_pct >= -5:
            return 1.5
        else:
            return 1.0

    def _calc_valuation(self, pe: Optional[float], pb: Optional[float], industry: str) -> float:
        """计算估值因子评分 (1-5)

        逻辑：
        - 低估值 (PE<15, PB<1.5): 4.0-5.0
        - 合理估值 (PE 15-25, PB 1.5-3): 3.0-4.0
        - 高估值 (PE>25, PB>3): 1.0-3.0
        - 考虑行业特性（科技股PE通常较高）
        """
        scores = []

        # PE评分
        if pe is not None and pe > 0:
            # 根据行业调整PE阈值
            if industry in ["科技", "电子科技", "人工智能", "软件"]:
                # 科技股PE阈值较高
                if pe < 25:
                    pe_score = 4.5
                elif pe < 40:
                    pe_score = 3.5
                elif pe < 60:
                    pe_score = 2.5
                else:
                    pe_score = 1.5
            elif industry in ["银行", "金融", "保险"]:
                # 金融股PE阈值较低
                if pe < 8:
                    pe_score = 4.5
                elif pe < 12:
                    pe_score = 3.5
                elif pe < 18:
                    pe_score = 2.5
                else:
                    pe_score = 1.5
            else:
                # 通用PE评分
                if pe < 15:
                    pe_score = 4.5
                elif pe < 25:
                    pe_score = 3.5
                elif pe < 40:
                    pe_score = 2.5
                else:
                    pe_score = 1.5
            scores.append(pe_score)

        # PB评分
        if pb is not None and pb > 0:
            if pb < 1:
                pb_score = 5.0  # 破净，极高安全边际
            elif pb < 1.5:
                pb_score = 4.0
            elif pb < 2.5:
                pb_score = 3.0
            elif pb < 4:
                pb_score = 2.0
            else:
                pb_score = 1.0
            scores.append(pb_score)

        if not scores:
            return 3.0

        return sum(scores) / len(scores)

    def _calc_liquidity(self, turnover: Optional[float], volume: Optional[float]) -> float:
        """计算流动性因子评分 (1-5)

        逻辑：
        - 高流动性 (换手率>3%, 成交额>10亿): 4.0-5.0
        - 中等流动性 (换手率1-3%, 成交额1-10亿): 3.0-4.0
        - 低流动性 (换手率<1%, 成交额<1亿): 1.0-3.0
        """
        scores = []

        # 换手率评分
        if turnover is not None:
            if turnover >= 8:
                turnover_score = 5.0
            elif turnover >= 5:
                turnover_score = 4.5
            elif turnover >= 3:
                turnover_score = 4.0
            elif turnover >= 2:
                turnover_score = 3.5
            elif turnover >= 1:
                turnover_score = 3.0
            elif turnover >= 0.5:
                turnover_score = 2.5
            else:
                turnover_score = 2.0
            scores.append(turnover_score)

        # 成交额评分
        if volume is not None:
            if volume >= 5e9:  # 50亿
                volume_score = 5.0
            elif volume >= 2e9:  # 20亿
                volume_score = 4.5
            elif volume >= 1e9:  # 10亿
                volume_score = 4.0
            elif volume >= 5e8:  # 5亿
                volume_score = 3.5
            elif volume >= 1e8:  # 1亿
                volume_score = 3.0
            elif volume >= 5e7:  # 5000万
                volume_score = 2.5
            else:
                volume_score = 2.0
            scores.append(volume_score)

        if not scores:
            return 3.0

        return sum(scores) / len(scores)

    def _calc_technical(self, change_pct: Optional[float]) -> float:
        """计算技术分析评分 (1-5)

        逻辑：
        - 强势突破: 4.0-5.0
        - 温和上涨: 3.0-4.0
        - 横盘整理: 2.5-3.5
        - 温和下跌: 2.0-3.0
        - 强势下跌: 1.0-2.0
        """
        if change_pct is None:
            return 3.0

        if change_pct >= 5:
            return 4.5
        elif change_pct >= 2:
            return 4.0
        elif change_pct >= 0:
            return 3.5
        elif change_pct >= -2:
            return 3.0
        elif change_pct >= -5:
            return 2.5
        else:
            return 2.0

    def _calc_risk(self, pe: Optional[float], pb: Optional[float], turnover: Optional[float]) -> float:
        """计算风险评估评分 (1-5)

        逻辑：
        - 低风险 (低PE, 低PB, 适中换手率): 4.0-5.0
        - 中等风险: 3.0-4.0
        - 高风险 (高PE, 高PB, 高换手率): 1.0-3.0
        """
        scores = []

        # PE风险
        if pe is not None and pe > 0:
            if pe < 20:
                pe_risk = 4.5
            elif pe < 35:
                pe_risk = 3.5
            elif pe < 50:
                pe_risk = 2.5
            else:
                pe_risk = 1.5
            scores.append(pe_risk)

        # PB风险
        if pb is not None and pb > 0:
            if pb < 2:
                pb_risk = 4.5
            elif pb < 4:
                pb_risk = 3.5
            elif pb < 6:
                pb_risk = 2.5
            else:
                pb_risk = 1.5
            scores.append(pb_risk)

        # 换手率风险（过高换手率表示投机风险）
        if turnover is not None:
            if turnover < 1:
                turnover_risk = 4.5  # 低换手率，低风险
            elif turnover < 3:
                turnover_risk = 3.5  # 适中换手率
            elif turnover < 5:
                turnover_risk = 2.5  # 较高换手率
            else:
                turnover_risk = 1.5  # 高换手率，高风险
            scores.append(turnover_risk)

        if not scores:
            return 3.0

        return sum(scores) / len(scores)

    def _calc_fundamental(self, pe: Optional[float], pb: Optional[float], industry: str) -> float:
        """计算基本面分析评分 (1-5)

        逻辑：
        - 优质基本面 (低估值, 好行业): 4.0-5.0
        - 中等基本面: 3.0-4.0
        - 较差基本面: 1.0-3.0
        """
        scores = []

        # 估值基本面
        if pe is not None and pe > 0:
            if pe < 15:
                val_score = 4.5
            elif pe < 25:
                val_score = 3.5
            elif pe < 40:
                val_score = 2.5
            else:
                val_score = 1.5
            scores.append(val_score)

        # 行业基本面
        industry_scores = {
            "科技": 4.0,
            "电子科技": 4.0,
            "人工智能": 4.5,
            "软件": 4.0,
            "医药": 4.0,
            "医药医疗": 4.0,
            "新能源": 4.0,
            "消费": 3.5,
            "金融": 3.0,
            "银行": 3.0,
            "周期": 2.5,
        }
        industry_score = industry_scores.get(industry, 3.0)
        scores.append(industry_score)

        if not scores:
            return 3.0

        return sum(scores) / len(scores)

    def _calc_capital_flow(self, item: dict) -> float:
        """计算资金流向评分 (1-5)

        逻辑：
        - 主力资金流入: 4.0-5.0
        - 资金平衡: 3.0-4.0
        - 主力资金流出: 1.0-3.0
        """
        # 从item中提取资金流向数据
        main_net = self._safe_float(item.get("main_net_inflow"))
        if main_net is None:
            return 3.0

        if main_net > 1e8:  # 流入>1亿
            return 4.5
        elif main_net > 5e7:  # 流入>5000万
            return 4.0
        elif main_net > 0:
            return 3.5
        elif main_net > -5e7:  # 流出<5000万
            return 3.0
        elif main_net > -1e8:  # 流出<1亿
            return 2.5
        else:
            return 2.0

    def _calc_market_sentiment(self, change_pct: Optional[float], turnover: Optional[float]) -> float:
        """计算市场情绪评分 (1-5)

        逻辑：
        - 市场乐观 (上涨+高换手率): 4.0-5.0
        - 市场中性: 3.0-4.0
        - 市场悲观 (下跌+低换手率): 1.0-3.0
        """
        if change_pct is None:
            return 3.0

        # 基础情绪评分
        if change_pct >= 3:
            base_score = 4.5
        elif change_pct >= 1:
            base_score = 4.0
        elif change_pct >= 0:
            base_score = 3.5
        elif change_pct >= -1:
            base_score = 3.0
        elif change_pct >= -3:
            base_score = 2.5
        else:
            base_score = 2.0

        # 换手率调整（高换手率表示市场活跃）
        if turnover is not None and turnover > 3:
            base_score = min(5.0, base_score + 0.5)

        return base_score

    def _get_recommendation(self, final_score: float, pe: Optional[float], pb: Optional[float], change_pct: Optional[float]) -> str:
        """确定推荐

        逻辑：
        - 强烈买入: final_score >= 4.0 且估值合理
        - 买入: final_score >= 3.5
        - 持有: 2.5 <= final_score < 3.5
        - 卖出: final_score < 2.5
        """
        # 基础推荐
        if final_score >= 4.0:
            base_rec = "strong_buy"
        elif final_score >= 3.5:
            base_rec = "buy"
        elif final_score >= 2.5:
            base_rec = "hold"
        else:
            base_rec = "sell"

        # 估值调整
        if pe is not None and pe > 0:
            if pe > 60 and base_rec in ["strong_buy", "buy"]:
                # 高估值股票降低推荐
                return "hold"
            if pe < 15 and base_rec == "hold":
                # 低估值股票提升推荐
                return "buy"

        # 趋势调整
        if change_pct is not None:
            if change_pct < -5 and base_rec in ["strong_buy", "buy"]:
                # 强势下跌时降低推荐
                return "hold"
            if change_pct > 5 and base_rec == "sell":
                # 强势上涨时提升推荐
                return "hold"

        return base_rec

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        """安全转换为浮点数"""
        if val is None or val == "" or val == "-":
            return None
        try:
            v = float(val)
            return v if not math.isnan(v) and not math.isinf(v) else None
        except (ValueError, TypeError):
            return None


# 全局实例
_improved_scoring = None


def get_improved_scoring() -> ImprovedScoringSystem:
    """获取全局改进评分系统实例"""
    global _improved_scoring
    if _improved_scoring is None:
        _improved_scoring = ImprovedScoringSystem()
    return _improved_scoring
