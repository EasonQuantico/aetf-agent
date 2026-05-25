"""新闻分析 Agent（LLM 型）

标题摘要 + 情感极性 + 关键事件提取
"""

import json
from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, SentimentSignal
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import NEWS_ANALYSIS_PROMPT


class NewsAgent:
    """新闻分析 Agent

    LLM 型 Agent：分析新闻标题和内容，提取情感极性和关键事件
    """

    name = "news_agent"
    description = "新闻分析 Agent（LLM 型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _format_news_list(self, state: ETFState) -> str:
        """格式化新闻列表"""
        if not state.news_data:
            return "暂无新闻数据"

        lines = []
        for i, news in enumerate(state.news_data[:10], 1):
            sentiment = news.sentiment or "未分析"
            lines.append(f"{i}. [{sentiment}] {news.title} ({news.time or ''})")
        return "\n".join(lines)

    def _fallback_analysis(self, state: ETFState) -> AgentSignal:
        """降级分析（LLM 不可用时）"""
        news_data = state.news_data
        if not news_data:
            return AgentSignal(
                signal=SignalType.HOLD,
                confidence=0.3,
                reasoning="无新闻数据",
            )

        # 简单关键词匹配
        positive_kw = ["利好", "增长", "突破", "创新", "支持", "上涨"]
        negative_kw = ["利空", "下跌", "风险", "限制", "制裁", "亏损"]
        pos = sum(1 for n in news_data if any(k in (n.title or "") for k in positive_kw))
        neg = sum(1 for n in news_data if any(k in (n.title or "") for k in negative_kw))

        if pos > neg + 2:
            signal = SignalType.BUY
        elif neg > pos + 2:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        return AgentSignal(
            signal=signal,
            confidence=0.4,
            reasoning=f"关键词匹配: 正面{pos}条，负面{neg}条",
        )

    async def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF 相关新闻"""
        # 检查新闻数据可用性
        if not state.news_data:
            logger.warning(f"新闻数据为空: {state.basic_info.code if state.basic_info else 'unknown'}")
            return AgentSignal(
                signal=SignalType.HOLD,
                confidence=0.2,
                reasoning="[数据缺失] 无新闻数据可供分析，无法判断新闻情绪。建议手动查看最新新闻后再做决策。",
            )

        news_list = self._format_news_list(state)

        # 检查 LLM 客户端可用性
        if self.llm._get_client() is None:
            logger.warning("LLM 客户端不可用，使用关键词降级分析")
            fallback_result = self._fallback_analysis(state)
            fallback_result.reasoning = f"[LLM不可用，关键词降级分析] {fallback_result.reasoning}"
            return fallback_result

        try:
            prompt = NEWS_ANALYSIS_PROMPT.format(news_list=news_list)
            response = await self.llm.ainvoke(
                system_prompt="你是专业的财经新闻分析师。请基于提供的实际新闻数据进行分析，引用具体新闻标题。",
                user_prompt=prompt,
            )

            if response:
                # 尝试解析 JSON
                try:
                    # 提取 JSON 部分
                    json_str = response
                    if "```json" in response:
                        json_str = response.split("```json")[1].split("```")[0]
                    elif "```" in response:
                        json_str = response.split("```")[1].split("```")[0]

                    result = json.loads(json_str.strip())

                    sentiment = result.get("news_sentiment", "neutral")
                    confidence = float(result.get("confidence", 0.5))
                    key_events = result.get("key_events", [])
                    reasoning = result.get("reasoning", "")
                    positive_count = result.get("positive_count", 0)
                    negative_count = result.get("negative_count", 0)

                    # 映射信号
                    signal_map = {
                        "positive": SignalType.BUY,
                        "negative": SignalType.SELL,
                        "neutral": SignalType.HOLD,
                    }
                    signal = signal_map.get(sentiment, SignalType.HOLD)

                    # 更新新闻情感
                    for news in state.news_data:
                        if not news.sentiment:
                            news.sentiment = sentiment

                    # 写入情绪信号
                    state.agent_signals.sentiment = SentimentSignal(
                        score=confidence if sentiment == "positive" else (1 - confidence if sentiment == "negative" else 0.5),
                        news_sentiment=sentiment,
                    )

                    # 构建更详细的 reasoning，包含数据引用
                    event_summary = ', '.join(key_events[:3]) if key_events else "无关键事件"
                    data_summary = f"正面新闻{positive_count}条，负面新闻{negative_count}条"
                    
                    return AgentSignal(
                        signal=signal,
                        confidence=min(0.9, confidence),
                        reasoning=f"[LLM深度分析] {reasoning}；数据统计: {data_summary}；关键事件: {event_summary}",
                    )

                except (json.JSONDecodeError, KeyError) as e:
                    logger.warning(f"新闻分析结果解析失败: {e}")
                    # LLM 返回了响应但解析失败，使用原始响应作为 reasoning
                    return AgentSignal(
                        signal=SignalType.HOLD,
                        confidence=0.3,
                        reasoning=f"[LLM响应解析失败] 原始分析: {response[:200]}...",
                    )

        except Exception as e:
            logger.error(f"新闻分析 Agent 失败: {e}")

        # 降级
        fallback_result = self._fallback_analysis(state)
        fallback_result.reasoning = f"[LLM调用失败，关键词降级分析] {fallback_result.reasoning}"
        return fallback_result
