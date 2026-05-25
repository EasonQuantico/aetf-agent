"""LangGraph 工作流定义

多 Agent 并行调度 + 统一状态机
"""

import asyncio
from typing import Optional, Annotated
from datetime import datetime

from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, Score
from core.agents.rule_based.technical_agent import TechnicalAgent
from core.agents.rule_based.risk_agent import RiskAgent
from core.agents.rule_based.valuation_agent import ValuationAgent
from core.agents.hybrid.buffett_agent import BuffettAgent
from core.agents.hybrid.munger_agent import MungerAgent
from core.agents.hybrid.graham_agent import GrahamAgent
from core.agents.hybrid.lynch_agent import LynchAgent
from core.agents.llm.news_agent import NewsAgent
from core.agents.llm.sentiment_agent import SentimentAgent
from core.agents.portfolio_manager import PortfolioManagerAgent
from core.scoring.quant_scorer import QuantScorer
from core.scoring.agent_scorer import AgentScorer
from core.scoring.sentiment_adjust import SentimentAdjuster
from core.scoring.mapper import ScoreMapper
from app.config.settings import scoring_config


class ETFAnalysisWorkflow:
    """ETF 分析工作流

    LangGraph 编排：数据获取 → Agent 并行分析 → 评分 → 汇总
    """

    def __init__(self):
        # 规则型 Agent
        self.technical_agent = TechnicalAgent()
        self.risk_agent = RiskAgent()
        self.valuation_agent = ValuationAgent()

        # 混合型 Agent
        self.buffett_agent = BuffettAgent()
        self.munger_agent = MungerAgent()
        self.graham_agent = GrahamAgent()
        self.lynch_agent = LynchAgent()

        # LLM 型 Agent
        self.news_agent = NewsAgent()
        self.sentiment_agent = SentimentAgent()

        # Portfolio Manager
        self.pm_agent = PortfolioManagerAgent()

        # 评分器
        self.quant_scorer = QuantScorer()
        self.agent_scorer = AgentScorer()
        self.sentiment_adjuster = SentimentAdjuster()
        self.score_mapper = ScoreMapper()

    async def _run_rule_agents(self, state: ETFState) -> dict:
        """并行运行规则型 Agent"""
        results = {}
        for name, agent in [
            ("technical", self.technical_agent),
            ("risk", self.risk_agent),
            ("valuation", self.valuation_agent),
        ]:
            try:
                results[name] = agent.analyze(state)
            except Exception as e:
                logger.error(f"规则 Agent {name} 运行失败: {e}")
                results[name] = AgentSignal(
                    signal=SignalType.HOLD, confidence=0.3, reasoning=f"Agent 运行失败: {e}"
                )
        return results

    async def _run_hybrid_agents(self, state: ETFState) -> dict:
        """并行运行混合型 Agent"""
        tasks = [
            self.buffett_agent.analyze(state),
            self.munger_agent.analyze(state),
            self.graham_agent.analyze(state),
            self.lynch_agent.analyze(state),
        ]
        names = ["buffett", "munger", "graham", "lynch"]

        results = {}
        try:
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            for name, resp in zip(names, responses):
                if isinstance(resp, Exception):
                    logger.error(f"混合 Agent {name} 运行失败: {resp}")
                    results[name] = AgentSignal(
                        signal=SignalType.HOLD, confidence=0.3,
                        reasoning=f"Agent 运行失败: {resp}"
                    )
                else:
                    results[name] = resp
        except Exception as e:
            logger.error(f"混合 Agent 并行运行失败: {e}")
            for name in names:
                if name not in results:
                    results[name] = AgentSignal(
                        signal=SignalType.HOLD, confidence=0.3, reasoning="运行异常"
                    )

        return results

    async def _run_llm_agents(self, state: ETFState) -> dict:
        """并行运行 LLM 型 Agent"""
        tasks = [
            self.news_agent.analyze(state),
            self.sentiment_agent.analyze(state),
        ]
        names = ["news", "sentiment"]

        results = {}
        try:
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            for name, resp in zip(names, responses):
                if isinstance(resp, Exception):
                    logger.error(f"LLM Agent {name} 运行失败: {resp}")
                    results[name] = AgentSignal(
                        signal=SignalType.HOLD, confidence=0.3,
                        reasoning=f"Agent 运行失败: {resp}"
                    )
                else:
                    results[name] = resp
        except Exception as e:
            logger.error(f"LLM Agent 并行运行失败: {e}")
            for name in names:
                results[name] = AgentSignal(
                    signal=SignalType.HOLD, confidence=0.3, reasoning="运行异常"
                )

        return results

    def _update_agent_signals(self, state: ETFState, results: dict):
        """更新 ETFState 中的 agent_signals"""
        signals = state.agent_signals

        if "buffett" in results:
            signals.buffett = results["buffett"]
        if "munger" in results:
            signals.munger = results["munger"]
        if "graham" in results:
            signals.graham = results["graham"]
        if "lynch" in results:
            signals.lynch = results["lynch"]

    def _compute_final_score(self, state: ETFState) -> Score:
        """计算三层评分"""
        # 第一层：量化因子评分
        quant_result = self.quant_scorer.compute(state)
        quant_score = quant_result["normalized_score"]

        # 第二层：Agent 意见评分
        agent_result = self.agent_scorer.compute(state)
        agent_score = agent_result["normalized_score"]

        # 第三层：新闻情绪微调
        sentiment_result = self.sentiment_adjuster.compute(state)
        sentiment_score = sentiment_result["adjusted_score"]

        # 综合评分
        final = self.score_mapper.compute_final_score(
            quant_score=quant_score,
            agent_score=agent_score,
            sentiment_score=sentiment_score,
            quant_weight=scoring_config.quant_factor_weight,
            agent_weight=scoring_config.agent_opinion_weight,
            sentiment_weight=scoring_config.sentiment_adjust_weight,
        )

        return Score(
            quant_factor_score=final["quant_factor_score"],
            agent_opinion_score=final["agent_opinion_score"],
            sentiment_adjust=final["sentiment_adjust"],
            final_score=final["final_score"],
            recommendation=final["recommendation"],
        )

    async def run(self, state: ETFState) -> ETFState:
        """执行完整分析工作流

        流程：
        1. 规则型 Agent 并行分析
        2. 混合型 Agent 并行分析
        3. LLM 型 Agent 并行分析
        4. 评分计算
        5. Portfolio Manager 汇总

        Args:
            state: ETFState

        Returns:
            更新后的 ETFState
        """
        logger.info(f"开始分析 ETF: {state.basic_info.name} ({state.basic_info.code})")

        # Step 1: 规则型 Agent
        logger.debug("Step 1: 运行规则型 Agent...")
        rule_results = await self._run_rule_agents(state)
        self._update_agent_signals(state, rule_results)

        # Step 2: 混合型 Agent
        logger.debug("Step 2: 运行混合型 Agent...")
        hybrid_results = await self._run_hybrid_agents(state)
        self._update_agent_signals(state, hybrid_results)

        # Step 3: LLM 型 Agent
        logger.debug("Step 3: 运行 LLM 型 Agent...")
        llm_results = await self._run_llm_agents(state)
        # LLM Agent 结果不直接写入 agent_signals（由它们内部更新）

        # Step 4: 评分计算
        logger.debug("Step 4: 计算三层评分...")
        state.score = self._compute_final_score(state)

        # Step 5: Portfolio Manager 汇总
        logger.debug("Step 5: Portfolio Manager 汇总...")
        pm_signal = await self.pm_agent.analyze(state)

        # 更新最终建议
        state.score.recommendation = pm_signal.signal

        state.updated_at = datetime.now().isoformat()
        logger.info(
            f"分析完成: {state.basic_info.name} "
            f"评分={state.score.final_score} "
            f"建议={state.score.recommendation.value}"
        )

        return state


# 全局工作流实例
_workflow: Optional[ETFAnalysisWorkflow] = None


def get_workflow() -> ETFAnalysisWorkflow:
    """获取全局工作流实例"""
    global _workflow
    if _workflow is None:
        _workflow = ETFAnalysisWorkflow()
    return _workflow
