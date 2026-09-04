"""芒格 Agent（混合型）

规则部分：投资简单性/逆向思维
LLM 部分：多元验证/逆向检验解释
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import MUNGER_SYSTEM_PROMPT


class MungerAgent:
    """芒格 Agent

    混合型 Agent：
    - 规则部分：逆向思维检验、投资简单性
    - LLM 部分：多元思维模型交叉验证
    """

    name = "munger_agent"
    description = "芒格逆向思维 Agent（混合型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _rule_based_analysis(self, state: ETFState) -> tuple[float, list[str]]:
        """规则部分：逆向思维检验

        反过来想：如果现在卖出，会错过什么？
        如果现在买入，会面临什么风险？

        Returns:
            (score, reasons)
        """
        score = 0.0
        reasons = []

        # 逆向检验1：波动率——高波动意味着不确定性
        vol = state.risk_metrics.volatility_30d
        if vol is not None:
            if vol > 0.35:
                score -= 0.3
                reasons.append(f"[逆向] 波动率{vol:.0%}过高，不确定性大")
            elif vol < 0.15:
                score += 0.1
                reasons.append(f"[逆向] 波动率{vol:.0%}较低，确定性高")

        # 逆向检验2：如果卖出——是否错过低估机会
        pe = state.valuation_data.pe_ttm
        if pe is not None and 0 < pe < 15:
            score += 0.2
            reasons.append("[逆向] 如果卖出将错过低估值机会")

        # 逆向检验3：如果买入——是否接盘高估值
        if pe is not None and pe > 50:
            score -= 0.3
            reasons.append("[逆向] 如果买入可能在接盘高估值")

        # 逆向检验4：资金流向——聪明钱在做什么
        main_flow = state.capital_flow.main_net_inflow
        if main_flow is not None:
            if main_flow > 0:
                score += 0.1
                reasons.append("[逆向] 主力资金净流入，聪明钱在看多")
            elif main_flow < -5e7:
                score -= 0.15
                reasons.append("[逆向] 主力资金大幅流出，聪明钱在离场")

        # 投资简单性检验——行业是否简单易懂
        industry = state.basic_info.industry
        simple_industries = ["消费", "金融", "医药"]
        if industry in simple_industries:
            score += 0.05
            reasons.append(f"[简单性] {industry}行业相对简单易懂")
        elif industry in ["科技", "新能源"]:
            reasons.append(f"[简单性] {industry}行业较复杂，需谨慎")

        return score, reasons

    async def _llm_analysis(self, state: ETFState, rule_score: float,
                             rule_reasons: list[str]) -> Optional[str]:
        """LLM 多元验证"""
        # 检查 LLM 客户端可用性
        if self.llm._get_client() is None:
            logger.warning("LLM 客户端不可用，跳过 LLM 增强分析")
            return None
            
        try:
            # 准备数据，标记缺失项
            data_parts = []
            missing_data = []
            
            data_parts.append(f"ETF: {state.basic_info.name} ({state.basic_info.code})")
            data_parts.append(f"行业: {state.basic_info.industry}")
            
            if state.valuation_data.pe_ttm is not None:
                data_parts.append(f"PE(TTM): {state.valuation_data.pe_ttm}")
            else:
                missing_data.append("PE")
                
            if state.risk_metrics.volatility_30d is not None:
                data_parts.append(f"30日波动率: {state.risk_metrics.volatility_30d:.2%}")
            else:
                missing_data.append("波动率")
                
            if state.capital_flow.main_net_inflow is not None:
                data_parts.append(f"主力资金净流入: {state.capital_flow.main_net_inflow/1e8:.2f}亿")
            else:
                missing_data.append("资金流向")

            # 添加规则分析结果
            data_parts.append(f"\n规则分析评分: {rule_score:.2f}")
            data_parts.append(f"规则分析理由: {'；'.join(rule_reasons)}")
            
            # 添加数据缺失提示
            if missing_data:
                data_parts.append(f"\n[注意] 以下数据缺失: {', '.join(missing_data)}")
                data_parts.append("请在分析中说明数据缺失对结论的影响")

            prompt = "\n".join(data_parts) + "\n\n请从多元思维模型角度交叉验证，引用具体数据指出可能被忽略的风险。"

            return await self.llm.ainvoke(
                system_prompt=MUNGER_SYSTEM_PROMPT,
                user_prompt=prompt,
            )
        except Exception as e:
            logger.error(f"芒格 Agent LLM 调用失败: {e}")
            return None

    async def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF"""
        rule_score, rule_reasons = self._rule_based_analysis(state)
        llm_response = await self._llm_analysis(state, rule_score, rule_reasons)

        if rule_score > 0.2:
            signal = SignalType.BUY
        elif rule_score < -0.2:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.85, 0.35 + abs(rule_score) * 0.5)

        # 构建 reasoning，区分规则分析和 LLM 增强
        reasoning_parts = []
        
        # 添加规则分析结论
        if rule_reasons:
            reasoning_parts.append(f"[规则分析]\n{'；'.join(rule_reasons)}")
        
        # 添加 LLM 增强分析
        if llm_response:
            # 保留完整的 LLM 分析，不截断
            reasoning_parts.append(f"[LLM深度分析]\n{llm_response}")
        else:
            reasoning_parts.append("[LLM增强不可用] 仅基于规则分析")

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="\n\n".join(reasoning_parts) if reasoning_parts else "逆向思维检验中性",
        )
