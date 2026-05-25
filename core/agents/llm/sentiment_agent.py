"""情绪分析 Agent（LLM 型）

市场情绪综合判断 + 风险解释
"""

import json
from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, SentimentSignal
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import SENTIMENT_ANALYSIS_PROMPT


class SentimentAgent:
    """情绪分析 Agent

    LLM 型 Agent：综合判断市场情绪
    """

    name = "sentiment_agent"
    description = "市场情绪分析 Agent（LLM 型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _fallback_analysis(self, state: ETFState) -> AgentSignal:
        """降级分析"""
        # 基于资金流向的简单情绪判断
        score = 0.5
        reasons = []

        main_flow = state.capital_flow.main_net_inflow
        if main_flow is not None:
            if main_flow > 5e7:
                score += 0.15
                reasons.append("主力资金大幅流入")
            elif main_flow < -5e7:
                score -= 0.15
                reasons.append("主力资金大幅流出")

        change_pct = state.market_data.change_pct
        if change_pct is not None:
            if change_pct > 5:
                score += 0.1
                reasons.append("近期涨幅较大，市场情绪偏暖")
            elif change_pct < -5:
                score -= 0.1
                reasons.append("近期跌幅较大，市场情绪偏冷")

        signal = SignalType.BUY if score > 0.6 else (SignalType.SELL if score < 0.4 else SignalType.HOLD)

        return AgentSignal(
            signal=signal,
            confidence=0.4,
            reasoning="；".join(reasons) if reasons else "资金流向情绪中性",
        )

    async def analyze(self, state: ETFState) -> AgentSignal:
        """分析市场情绪"""
        # 检查数据可用性
        missing_data = []
        if not state.market_data or state.market_data.change_pct is None:
            missing_data.append("涨跌幅")
        if not state.capital_flow:
            missing_data.append("资金流向")
        
        # 检查 LLM 客户端可用性
        if self.llm._get_client() is None:
            logger.warning("LLM 客户端不可用，使用降级分析")
            fallback_result = self._fallback_analysis(state)
            fallback_result.reasoning = f"[LLM不可用，数据降级分析] {fallback_result.reasoning}"
            return fallback_result

        try:
            # 准备情绪数据
            news_sentiment = "neutral"
            if state.news_data:
                for news in state.news_data:
                    if news.sentiment and news.sentiment != "neutral":
                        news_sentiment = news.sentiment
                        break
            else:
                missing_data.append("新闻数据")

            # 格式化资金流向数据
            northbound_net_str = "N/A"
            if state.capital_flow and state.capital_flow.northbound_net is not None:
                northbound_net_str = f"{state.capital_flow.northbound_net/1e8:.1f}亿"
            
            main_net_inflow_str = "N/A"
            if state.capital_flow and state.capital_flow.main_net_inflow is not None:
                main_net_inflow_str = f"{state.capital_flow.main_net_inflow/1e8:.1f}亿"

            change_pct_str = "N/A"
            if state.market_data and state.market_data.change_pct is not None:
                change_pct_str = str(state.market_data.change_pct)

            prompt = SENTIMENT_ANALYSIS_PROMPT.format(
                industry=state.basic_info.industry if state.basic_info else "未知",
                change_pct=change_pct_str,
                northbound_net=northbound_net_str,
                main_net_inflow=main_net_inflow_str,
                news_sentiment=news_sentiment,
            )

            response = await self.llm.ainvoke(
                system_prompt="你是市场情绪分析专家。请基于提供的实际数据进行分析，引用具体数值。",
                user_prompt=prompt,
            )

            if response:
                try:
                    json_str = response
                    if "```json" in response:
                        json_str = response.split("```json")[1].split("```")[0]
                    elif "```" in response:
                        json_str = response.split("```")[1].split("```")[0]

                    result = json.loads(json_str.strip())

                    sentiment = result.get("sentiment", "neutral")
                    score = float(result.get("score", 0.5))
                    reasoning = result.get("reasoning", "")
                    risk_warning = result.get("risk_warning", "")
                    data_analysis = result.get("data_analysis", {})

                    signal_map = {
                        "positive": SignalType.BUY,
                        "negative": SignalType.SELL,
                        "neutral": SignalType.HOLD,
                    }
                    signal = signal_map.get(sentiment, SignalType.HOLD)

                    # 写入情绪信号
                    state.agent_signals.sentiment = SentimentSignal(
                        score=score,
                        news_sentiment=sentiment,
                    )

                    # 构建详细的 reasoning
                    parts = [f"[LLM深度分析] {reasoning}"]
                    
                    # 添加数据引用
                    if data_analysis:
                        for key, value in data_analysis.items():
                            if value and value != "N/A":
                                parts.append(f"{key}: {value}")
                    
                    if risk_warning:
                        parts.append(f"风险提示: {risk_warning}")
                    
                    # 添加数据缺失提示
                    if missing_data:
                        parts.append(f"[数据缺失] {', '.join(missing_data)}")

                    return AgentSignal(
                        signal=signal,
                        confidence=min(0.85, score),
                        reasoning="；".join(parts),
                    )

                except (json.JSONDecodeError, KeyError, ValueError) as e:
                    logger.warning(f"情绪分析结果解析失败: {e}")
                    return AgentSignal(
                        signal=SignalType.HOLD,
                        confidence=0.3,
                        reasoning=f"[LLM响应解析失败] 原始分析: {response[:200]}...",
                    )

        except Exception as e:
            logger.error(f"情绪分析 Agent 失败: {e}")

        # 降级
        fallback_result = self._fallback_analysis(state)
        if missing_data:
            fallback_result.reasoning = f"[数据降级分析，缺失: {', '.join(missing_data)}] {fallback_result.reasoning}"
        else:
            fallback_result.reasoning = f"[LLM调用失败，数据降级分析] {fallback_result.reasoning}"
        return fallback_result
