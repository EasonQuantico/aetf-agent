"""投资组合经理 Agent

信号汇总/权重分配（规则） + 最终建议（LLM 解释）
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import PORTFOLIO_MANAGER_PROMPT
from core.scoring.mapper import ScoreMapper


class PortfolioManagerAgent:
    """投资组合经理 Agent

    职责：
    1. 汇总所有 Agent 信号
    2. 加权聚合 → 综合信号
    3. 生成最终评分和建议
    """

    name = "portfolio_manager"
    description = "投资组合经理 Agent"

    # Agent 信号权重
    AGENT_WEIGHTS = {
        "buffett": 0.25,
        "munger": 0.20,
        "graham": 0.15,
        "lynch": 0.10,
        "technical": 0.10,
        "valuation": 0.10,
        "risk": 0.05,
        "sentiment": 0.05,
    }

    def __init__(self):
        self.llm = get_llm_client()
        self.mapper = ScoreMapper()

    def _aggregate_signals(self, state: ETFState) -> tuple[float, dict]:
        """聚合所有 Agent 信号

        Returns:
            (composite_signal, details) composite_signal 范围 [-1, +1]
        """
        signals = state.agent_signals
        details = {}
        weighted_sum = 0
        total_weight = 0

        # 获取所有有信号的 Agent
        agent_signals = {}
        for name in ["buffett", "munger", "graham", "lynch"]:
            sig = getattr(signals, name, None)
            if sig and isinstance(sig, AgentSignal):
                # 信号映射到 [-1, +1]
                value = {
                    SignalType.BUY: 1.0,
                    SignalType.HOLD: 0.0,
                    SignalType.SELL: -1.0,
                }.get(sig.signal, 0.0)
                # 置信度加权
                adjusted = value * sig.confidence
                agent_signals[name] = {
                    "signal": sig.signal.value,
                    "confidence": sig.confidence,
                    "value": adjusted,
                    "reasoning": sig.reasoning[:50],
                }

        # 加入技术 Agent 信号
        if signals.technicals:
            tech_trend = signals.technicals.trend
            tech_value = {"up": 0.5, "down": -0.5, "sideways": 0.0}.get(tech_trend, 0.0)
            agent_signals["technical"] = {"signal": tech_trend, "value": tech_value}

        # 加入估值信号
        if signals.valuation:
            val_score = 0.0
            if signals.valuation.pe_percentile is not None:
                val_score = 1 - signals.valuation.pe_percentile / 50  # 低分位 → 正
            agent_signals["valuation"] = {"signal": "rule_based", "value": val_score}

        # 加入风险信号
        if signals.risk:
            risk_score = signals.risk.risk_score or 3
            risk_value = -risk_score / 5  # 高风险 → 负
            agent_signals["risk"] = {"signal": signals.risk.risk_level or "unknown", "value": risk_value}

        # 加入情绪信号
        if signals.sentiment:
            sent_score = signals.sentiment.score or 0.5
            sent_value = (sent_score - 0.5) * 2  # [0,1] → [-1,+1]
            agent_signals["sentiment"] = {"signal": signals.sentiment.news_sentiment or "neutral", "value": sent_value}

        # 加权聚合
        for name, weight in self.AGENT_WEIGHTS.items():
            if name in agent_signals:
                value = agent_signals[name].get("value", 0)
                weighted_sum += value * weight
                total_weight += weight
                details[name] = agent_signals[name]

        if total_weight > 0:
            composite = weighted_sum / total_weight
        else:
            composite = 0

        return composite, details

    def _compute_recommendation(self, composite: float) -> SignalType:
        """根据综合信号生成建议"""
        if composite > 0.3:
            return SignalType.BUY
        elif composite < -0.3:
            return SignalType.SELL
        else:
            return SignalType.HOLD

    async def analyze(self, state: ETFState) -> AgentSignal:
        """汇总分析所有 Agent 信号"""
        composite, details = self._aggregate_signals(state)
        recommendation = self._compute_recommendation(composite)

        # 映射到评分
        score = self.mapper.signal_to_score(composite)

        # 构建详细理由
        reason_parts = []
        for name, info in details.items():
            sig = info.get("signal", "?")
            val = info.get("value", 0)
            reason_parts.append(f"{name}:{sig}({val:+.2f})")

        reasoning = f"综合信号{composite:+.2f}→评分{score:.1f}；" + "；".join(reason_parts[:6])

        # LLM 解释增强
        try:
            prompt = PORTFOLIO_MANAGER_PROMPT.format(
                agent_results=json.dumps(details, ensure_ascii=False, indent=2),
                quant_score=state.score.quant_factor_score or "N/A",
                final_score=score,
            )

            llm_response = await self.llm.ainvoke(
                system_prompt="你是投资组合经理。",
                user_prompt=prompt,
            )
            if llm_response:
                reasoning += f"；[PM增强] {llm_response[:100]}"
        except Exception as e:
            logger.debug(f"PM LLM 增强失败: {e}")

        confidence = min(0.9, 0.4 + abs(composite) * 0.4)

        return AgentSignal(
            signal=recommendation,
            confidence=round(confidence, 4),
            reasoning=reasoning,
        )


import json
