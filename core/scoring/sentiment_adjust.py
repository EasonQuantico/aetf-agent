"""新闻情绪微调模块（权重 10%，±0.5 分调节）

重大利好政策 +0.5 / 行业正面新闻密集 +0.3 / 北向资金突变流出 -0.5 / 负面新闻 -0.3
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState


class SentimentAdjuster:
    """新闻情绪微调器

    三层评分结构第三层：新闻情绪微调（权重 10%）
    """

    # 调节幅度
    MAJOR_POSITIVE = 0.5      # 重大利好政策
    POSITIVE_CLUSTER = 0.3    # 正面新闻密集
    NORTH_FLOW_SHOCK = -0.5   # 北向资金突变流出
    NEGATIVE_NEWS = -0.3      # 负面新闻/利空政策

    def _analyze_news_impact(self, state: ETFState) -> tuple[float, list[str]]:
        """分析新闻影响

        Returns:
            (adjustment, reasons)
        """
        adjustment = 0.0
        reasons = []
        news_data = state.news_data

        if not news_data:
            return 0.0, ["无新闻数据"]

        # 统计正面/负面新闻
        positive_count = 0
        negative_count = 0
        policy_keywords = ["政策", "国务院", "发改委", "工信部", "支持", "鼓励", "补贴", "规划", "纲要"]
        negative_keywords = ["制裁", "限制", "处罚", "违规", "退市", "暴雷", "爆仓", "违约"]

        for news in news_data:
            title = news.title or ""
            sentiment = news.sentiment or "neutral"

            if sentiment == "positive":
                positive_count += 1
            elif sentiment == "negative":
                negative_count += 1

            # 政策利好
            for kw in policy_keywords:
                if kw in title:
                    adjustment += self.MAJOR_POSITIVE * 0.3
                    reasons.append(f"政策相关新闻: {title[:30]}")
                    break

            # 利空关键词
            for kw in negative_keywords:
                if kw in title:
                    adjustment += self.NEGATIVE_NEWS * 0.3
                    reasons.append(f"负面关键词: {title[:30]}")
                    break

        # 正面新闻密集
        if positive_count >= 5:
            adjustment += self.POSITIVE_CLUSTER
            reasons.append(f"正面新闻密集: {positive_count} 条")
        elif positive_count >= 3:
            adjustment += self.POSITIVE_CLUSTER * 0.5
            reasons.append(f"正面新闻较多: {positive_count} 条")

        # 负面新闻密集
        if negative_count >= 3:
            adjustment += self.NEGATIVE_NEWS
            reasons.append(f"负面新闻密集: {negative_count} 条")
        elif negative_count >= 2:
            adjustment += self.NEGATIVE_NEWS * 0.5
            reasons.append(f"负面新闻: {negative_count} 条")

        return adjustment, reasons

    def _analyze_northbound_impact(self, state: ETFState) -> tuple[float, list[str]]:
        """分析北向资金影响"""
        adjustment = 0.0
        reasons = []

        nb = state.capital_flow.northbound_net
        if nb is not None:
            # 北向资金单日大幅流出 > 50 亿
            if nb < -5e9:
                adjustment += self.NORTH_FLOW_SHOCK
                reasons.append(f"北向资金大幅流出: {nb/1e8:.1f}亿")
            elif nb < -2e9:
                adjustment += self.NORTH_FLOW_SHOCK * 0.5
                reasons.append(f"北向资金流出: {nb/1e8:.1f}亿")

        return adjustment, reasons

    def compute(self, state: ETFState) -> dict:
        """计算新闻情绪微调

        Returns:
            {
                "news_adjustment": float,       # 新闻调节
                "northbound_adjustment": float, # 北向调节
                "total_adjustment": float,      # 总调节 ±0.5
                "reasons": list[str],           # 调节原因
                "adjusted_score": float,        # 调节后评分 1-5
            }
        """
        news_adj, news_reasons = self._analyze_news_impact(state)
        nb_adj, nb_reasons = self._analyze_northbound_impact(state)

        total = news_adj + nb_adj

        # 限制 ±0.5
        total = max(-0.5, min(0.5, total))

        # 基线 3.0 + 调节
        adjusted_score = round(3.0 + total, 2)
        adjusted_score = max(1, min(5, adjusted_score))

        return {
            "news_adjustment": round(news_adj, 4),
            "northbound_adjustment": round(nb_adj, 4),
            "total_adjustment": round(total, 4),
            "reasons": news_reasons + nb_reasons,
            "adjusted_score": adjusted_score,
        }
