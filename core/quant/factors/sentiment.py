"""情绪因子计算

新闻情绪、龙虎榜热度、研报覆盖度
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState


class SentimentFactor:
    """情绪因子引擎"""

    @staticmethod
    def news_sentiment_score(news_data: list) -> tuple[float, str]:
        """计算新闻情绪评分

        Args:
            news_data: 新闻列表

        Returns:
            (score, label) 评分和标签
        """
        if not news_data:
            return 0.5, "neutral"

        positive_count = 0
        negative_count = 0
        total = len(news_data)

        for news in news_data:
            sentiment = getattr(news, "sentiment", None) or "neutral"
            if sentiment == "positive":
                positive_count += 1
            elif sentiment == "negative":
                negative_count += 1

        # 如果没有 LLM 标注的情绪，默认中性
        if positive_count == 0 and negative_count == 0:
            return 0.5, "neutral"

        score = 0.5 + (positive_count - negative_count) / (2 * total)

        if score > 0.7:
            label = "positive"
        elif score > 0.6:
            label = "slightly_positive"
        elif score > 0.4:
            label = "neutral"
        elif score > 0.3:
            label = "slightly_negative"
        else:
            label = "negative"

        return round(score, 4), label

    def compute(self, state: ETFState) -> dict:
        """计算情绪因子

        Returns:
            {
                "news_sentiment_score": float,   # 新闻情绪评分
                "news_sentiment_label": str,     # 情绪标签
                "sentiment_score": float,        # 综合情绪评分 0-1
            }
        """
        news_score, news_label = self.news_sentiment_score(state.news_data)

        # 综合情绪评分（当前仅基于新闻）
        sentiment_score = news_score

        return {
            "news_sentiment_score": news_score,
            "news_sentiment_label": news_label,
            "sentiment_score": round(sentiment_score, 4),
        }
