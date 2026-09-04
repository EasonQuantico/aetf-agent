"""Agent 意见评分模块（权重 20%）

巴菲特 25% + 芒格 20% + 格雷厄姆 15% + 估值 15% + 技术 10% + 情绪 10% + 其他 5%
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, SignalType, AgentSignal


class AgentScorer:
    """Agent 意见评分器

    三层评分结构第二层：Agent 意见评分（权重 20%）
    """

    # Agent 权重
    AGENT_WEIGHTS = {
        "buffett": 0.25,
        "munger": 0.20,
        "graham": 0.15,
        "valuation": 0.15,
        "technicals": 0.10,
        "sentiment": 0.10,
        "other": 0.05,
    }

    @staticmethod
    def signal_to_score(signal: Optional[SignalType], confidence: float = 0.5) -> float:
        """将信号 + 置信度映射为 0-1 评分

        buy + high confidence → 高分
        sell + high confidence → 低分
        hold → 中性
        """
        if signal is None:
            return 0.5

        base = {
            SignalType.BUY: 0.75,
            SignalType.HOLD: 0.5,
            SignalType.SELL: 0.25,
        }
        score = base.get(signal, 0.5)

        # 置信度调整
        if signal == SignalType.BUY:
            score += (confidence - 0.5) * 0.5  # 高置信度 → 更高分
        elif signal == SignalType.SELL:
            score -= (confidence - 0.5) * 0.5  # 高置信度 → 更低分

        return max(0, min(1, score))

    def compute(self, state: ETFState) -> dict:
        """计算 Agent 意见评分

        Returns:
            {
                "agent_scores": dict,          # 各 Agent 评分
                "weighted_score": float,        # 加权评分 0-1
                "normalized_score": float,       # 映射后评分 1-5
                "buy_ratio": float,             # 买入支持率
                "details": dict,                # 各 Agent 详情
            }
        """
        signals = state.agent_signals
        agent_scores = {}
        agent_details = {}

        # 混合型 Agent（有 signal + confidence）
        for name in ["buffett", "munger", "graham", "lynch"]:
            sig = getattr(signals, name, None)
            if sig and isinstance(sig, AgentSignal):
                score = self.signal_to_score(sig.signal, sig.confidence)
                agent_scores[name] = score
                agent_details[name] = {
                    "signal": sig.signal.value,
                    "confidence": sig.confidence,
                    "reasoning": sig.reasoning,
                    "score": score,
                }
            else:
                agent_scores[name] = 0.5
                agent_details[name] = {"signal": "unknown", "confidence": 0, "score": 0.5}

        # 规则型 Agent
        # 估值 Agent
        if signals.valuation:
            val_score = 0.5
            if signals.valuation.pe_percentile is not None:
                val_score = 1 - signals.valuation.pe_percentile / 100  # 低分位 → 高分
            if signals.valuation.margin_of_safety is not None:
                if signals.valuation.margin_of_safety > 0.2:
                    val_score += 0.1
                elif signals.valuation.margin_of_safety < 0:
                    val_score -= 0.1
            agent_scores["valuation"] = max(0, min(1, val_score))
            agent_details["valuation"] = {"score": val_score}
        else:
            agent_scores["valuation"] = 0.5

        # 技术 Agent
        if signals.technicals:
            tech_score = 0.5
            if signals.technicals.trend == "up":
                tech_score += 0.2
            elif signals.technicals.trend == "down":
                tech_score -= 0.2
            if signals.technicals.rsi_signal == "oversold":
                tech_score += 0.1
            elif signals.technicals.rsi_signal == "overbought":
                tech_score -= 0.1
            agent_scores["technicals"] = max(0, min(1, tech_score))
            agent_details["technicals"] = {"score": tech_score}
        else:
            agent_scores["technicals"] = 0.5

        # 情绪 Agent
        if signals.sentiment:
            sent_score = signals.sentiment.score or 0.5
            agent_scores["sentiment"] = sent_score
            agent_details["sentiment"] = {"score": sent_score}
        else:
            agent_scores["sentiment"] = 0.5

        # 其他 Agent（不包含已单独计算的）
        other_agents = []
        other_scores = [agent_scores.get(a, 0.5) for a in other_agents]
        agent_scores["other"] = sum(other_scores) / len(other_scores) if other_scores else 0.5

        # 加权计算
        weighted_score = 0
        total_weight = 0
        for agent, weight in self.AGENT_WEIGHTS.items():
            score = agent_scores.get(agent, 0.5)
            weighted_score += score * weight
            total_weight += weight

        if total_weight > 0:
            weighted_score /= total_weight

        # 映射到 1-5
        normalized = round(1 + weighted_score * 4, 2)

        # 买入支持率
        buy_count = sum(1 for s in agent_details.values() if s.get("signal") == "buy")
        total_agents = len(agent_details)
        buy_ratio = round(buy_count / total_agents, 4) if total_agents > 0 else 0

        return {
            "agent_scores": agent_scores,
            "weighted_score": round(weighted_score, 4),
            "normalized_score": normalized,
            "buy_ratio": buy_ratio,
            "details": agent_details,
        }
