"""快速评分引擎

仅使用规则型 Agent + 量化因子 + Agent 评分 + 情绪微调，不调用 LLM。
用于批量筛选时的快速评分，无需 API Key 也能运行。
"""

from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, Score
from core.agents.rule_based.technical_agent import TechnicalAgent
from core.agents.rule_based.risk_agent import RiskAgent
from core.agents.rule_based.valuation_agent import ValuationAgent
from core.scoring.quant_scorer import QuantScorer
from core.scoring.agent_scorer import AgentScorer
from core.scoring.sentiment_adjust import SentimentAdjuster
from core.scoring.mapper import ScoreMapper
from app.config.settings import scoring_config


class QuickScorer:
    """快速评分引擎

    仅使用规则型 Agent（无需 LLM），适用于批量筛选。
    混合型 Agent 用简化规则替代 LLM 增强部分。
    """

    def __init__(self):
        self.technical_agent = TechnicalAgent()
        self.risk_agent = RiskAgent()
        self.valuation_agent = ValuationAgent()

        self.quant_scorer = QuantScorer()
        self.agent_scorer = AgentScorer()
        self.sentiment_adjuster = SentimentAdjuster()
        self.score_mapper = ScoreMapper()

    def _simplified_buffett(self, state: ETFState) -> AgentSignal:
        """简化巴菲特 Agent：纯规则替代 LLM"""
        val = state.valuation_data
        market_data = state.market_data
        buy_points = 0
        sell_points = 0
        reasons = []

        # PE 评估
        if val.pe_ttm is not None and val.pe_ttm > 0:
            if val.pe_ttm < 15:
                buy_points += 2
                reasons.append(f"PE({val.pe_ttm:.1f})低估值，有护城河潜力")
            elif val.pe_ttm < 25:
                buy_points += 1
                reasons.append(f"PE({val.pe_ttm:.1f})合理估值")
            elif val.pe_ttm > 50:
                sell_points += 2
                reasons.append(f"PE({val.pe_ttm:.1f})偏高，安全边际不足")
            else:
                reasons.append(f"PE({val.pe_ttm:.1f})中等估值")

        # PB 评估
        if val.pb is not None:
            if val.pb < 1:
                buy_points += 2
                reasons.append(f"PB({val.pb:.2f})破净，安全边际高")
            elif val.pb < 2:
                buy_points += 1
                reasons.append(f"PB({val.pb:.2f})合理")
            elif val.pb > 5:
                sell_points += 1
                reasons.append(f"PB({val.pb:.2f})偏高")

        # 流动性
        if state.risk_metrics.liquidity_score is not None:
            if state.risk_metrics.liquidity_score < 0.1:
                sell_points += 1
                reasons.append("流动性差")

        net = (buy_points - sell_points)
        if net >= 2:
            signal = SignalType.BUY
        elif net <= -2:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD
        confidence = min(0.85, 0.4 + abs(net) * 0.1)

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "巴菲特规则：估值中性",
        )

    def _simplified_munger(self, state: ETFState) -> AgentSignal:
        """简化芒格 Agent：逆向思维规则"""
        risk = state.risk_metrics
        val = state.valuation_data
        buy_points = 0
        sell_points = 0
        reasons = []

        # 逆向思维：低波动 + 低估值 = 好机会
        if risk.volatility_30d is not None:
            if risk.volatility_30d < 0.15:
                buy_points += 1
                reasons.append(f"低波动({risk.volatility_30d:.2%})，逆向买入机会")
            elif risk.volatility_30d > 0.35:
                sell_points += 1
                reasons.append(f"高波动({risk.volatility_30d:.2%})，逆向回避")

        # PE 逆向
        if val.pe_ttm is not None and val.pe_ttm > 0:
            if val.pe_ttm < 12:
                buy_points += 2
                reasons.append("PE极低，逆向价值")
            elif val.pe_ttm > 60:
                sell_points += 1
                reasons.append("PE极高，逆向减仓")

        # 资金流向逆向
        cf = state.capital_flow
        if cf.main_net_inflow is not None:
            if cf.main_net_inflow < 0 and val.pe_ttm is not None and val.pe_ttm < 20:
                buy_points += 1
                reasons.append("主力流出但估值低，逆向看多")

        net = buy_points - sell_points
        if net >= 2:
            signal = SignalType.BUY
        elif net <= -1:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD
        confidence = min(0.8, 0.4 + abs(net) * 0.12)

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "芒格规则：多元思维中性",
        )

    def _simplified_graham(self, state: ETFState) -> AgentSignal:
        """简化格雷厄姆 Agent：安全边际规则"""
        val = state.valuation_data
        buy_points = 0
        sell_points = 0
        reasons = []

        # PB 破净
        if val.pb is not None:
            if val.pb < 0.8:
                buy_points += 3
                reasons.append(f"PB({val.pb:.2f})破净，安全边际极高")
            elif val.pb < 1.2:
                buy_points += 1
                reasons.append(f"PB({val.pb:.2f})接近净资产")
            elif val.pb > 4:
                sell_points += 1
                reasons.append(f"PB({val.pb:.2f})偏高")

        # PE 安全边际
        if val.pe_ttm is not None:
            if val.pe_ttm > 0 and val.pe_ttm < 10:
                buy_points += 2
                reasons.append(f"PE({val.pe_ttm:.1f})极低，有安全边际")
            elif val.pe_ttm < 0:
                sell_points += 2
                reasons.append("PE为负，无安全边际")

        # 波动率
        vol = state.risk_metrics.volatility_30d
        if vol is not None and vol > 0.30:
            sell_points += 1
            reasons.append(f"波动率({vol:.2%})过高")

        net = buy_points - sell_points
        if net >= 2:
            signal = SignalType.BUY
        elif net <= -1:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD
        confidence = min(0.85, 0.4 + abs(net) * 0.1)

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "格雷厄姆规则：安全边际中性",
        )

    def _simplified_lynch(self, state: ETFState) -> AgentSignal:
        """简化林奇 Agent：成长性规则"""
        val = state.valuation_data
        market_data = state.market_data
        buy_points = 0
        sell_points = 0
        reasons = []

        # PEG
        if val.peg is not None and val.peg > 0:
            if val.peg < 0.5:
                buy_points += 3
                reasons.append(f"PEG({val.peg:.2f})极低，成长性极好")
            elif val.peg < 1:
                buy_points += 2
                reasons.append(f"PEG({val.peg:.2f})<1，成长性好")
            elif val.peg < 2:
                buy_points += 1
                reasons.append(f"PEG({val.peg:.2f})合理")
            else:
                sell_points += 1
                reasons.append(f"PEG({val.peg:.2f})偏高，成长性不足")

        # 行业成长性（简化：科技/医药/新能源→成长性高）
        industry = state.basic_info.industry
        growth_industries = {"科技", "医药", "新能源"}
        if industry in growth_industries:
            buy_points += 1
            reasons.append(f"{industry}行业成长性高")
        elif industry in {"周期", "金融"}:
            reasons.append(f"{industry}行业为周期型")

        # 涨跌幅
        if market_data.change_pct is not None:
            if -5 < market_data.change_pct < 0:
                buy_points += 1
                reasons.append("回调买入机会")
            elif market_data.change_pct > 5:
                sell_points += 1
                reasons.append("短期涨幅过大")

        net = buy_points - sell_points
        if net >= 2:
            signal = SignalType.BUY
        elif net <= -1:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD
        confidence = min(0.8, 0.4 + abs(net) * 0.1)

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "林奇规则：成长性中性",
        )

    def score(self, state: ETFState) -> ETFState:
        """对单个 ETFState 执行快速评分

        步骤：
        1. 规则型 Agent 分析（技术/风险/估值）
        2. 简化混合型 Agent 分析（巴菲特/芒格/格雷厄姆/林奇）
        3. 三层评分计算（量化70% + Agent20% + 情绪10%）

        Args:
            state: 已有行情和估值数据的 ETFState

        Returns:
            更新了 agent_signals 和 score 的 ETFState
        """
        # Step 1: 规则型 Agent
        try:
            tech_signal = self.technical_agent.analyze(state)
        except Exception as e:
            logger.debug(f"技术Agent失败: {e}")
            tech_signal = AgentSignal(signal=SignalType.HOLD, confidence=0.3, reasoning="技术分析失败")

        try:
            risk_signal = self.risk_agent.analyze(state)
        except Exception as e:
            logger.debug(f"风险Agent失败: {e}")
            risk_signal = AgentSignal(signal=SignalType.HOLD, confidence=0.3, reasoning="风险分析失败")

        try:
            val_signal = self.valuation_agent.analyze(state)
        except Exception as e:
            logger.debug(f"估值Agent失败: {e}")
            val_signal = AgentSignal(signal=SignalType.HOLD, confidence=0.3, reasoning="估值分析失败")

        # Step 2: 简化混合型 Agent（写入 agent_signals）
        state.agent_signals.buffett = self._simplified_buffett(state)
        state.agent_signals.munger = self._simplified_munger(state)
        state.agent_signals.graham = self._simplified_graham(state)
        state.agent_signals.lynch = self._simplified_lynch(state)

        # Step 3: 三层评分
        try:
            quant_result = self.quant_scorer.compute(state)
            quant_score = quant_result["normalized_score"]
        except Exception as e:
            logger.debug(f"量化评分失败: {e}")
            quant_score = 3.0

        try:
            agent_result = self.agent_scorer.compute(state)
            agent_score = agent_result["normalized_score"]
        except Exception as e:
            logger.debug(f"Agent评分失败: {e}")
            agent_score = 3.0

        try:
            sentiment_result = self.sentiment_adjuster.compute(state)
            sentiment_score = sentiment_result["adjusted_score"]
        except Exception as e:
            logger.debug(f"情绪评分失败: {e}")
            sentiment_score = 3.0

        # 综合评分
        try:
            final = self.score_mapper.compute_final_score(
                quant_score=quant_score,
                agent_score=agent_score,
                sentiment_score=sentiment_score,
                quant_weight=scoring_config.quant_factor_weight,
                agent_weight=scoring_config.agent_opinion_weight,
                sentiment_weight=scoring_config.sentiment_adjust_weight,
            )
            state.score = Score(
                quant_factor_score=final["quant_factor_score"],
                agent_opinion_score=final["agent_opinion_score"],
                sentiment_adjust=final["sentiment_adjust"],
                final_score=final["final_score"],
                recommendation=final["recommendation"],
            )
        except Exception as e:
            logger.warning(f"综合评分计算失败: {e}")
            state.score = Score(
                quant_factor_score=quant_score,
                agent_opinion_score=agent_score,
                sentiment_adjust=sentiment_score,
                final_score=round(quant_score * 0.7 + agent_score * 0.2 + sentiment_score * 0.1, 2),
                recommendation=SignalType.HOLD,
            )

        return state


# 全局实例
_quick_scorer = None


def get_quick_scorer() -> QuickScorer:
    """获取全局快速评分器实例"""
    global _quick_scorer
    if _quick_scorer is None:
        _quick_scorer = QuickScorer()
    return _quick_scorer
