"""巴菲特 Agent（混合型）

规则部分：ROE/PB/PE/现金流
LLM 部分：护城河/安全边际解释
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import BUFFETT_SYSTEM_PROMPT


class BuffettAgent:
    """巴菲特 Agent

    混合型 Agent：
    - 规则部分：基于 ROE、PB、PE、自由现金流计算
    - LLM 部分：护城河评估、安全边际解释
    """

    name = "buffett_agent"
    description = "巴菲特价值投资 Agent（混合型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _rule_based_analysis(self, state: ETFState) -> tuple[float, list[str]]:
        """规则部分分析

        Returns:
            (score, reasons) score 范围 [-1, 1]
        """
        score = 0.0
        reasons = []
        val = state.valuation_data

        # PE 分析（安全边际）
        if val.pe_ttm is not None:
            if val.pe_ttm > 0 and val.pe_ttm < 15:
                score += 0.3
                reasons.append(f"PE(TTM)={val.pe_ttm:.1f}，低估值，安全边际充足")
            elif val.pe_ttm < 25:
                score += 0.1
                reasons.append(f"PE(TTM)={val.pe_ttm:.1f}，估值合理")
            elif val.pe_ttm < 40:
                score -= 0.1
                reasons.append(f"PE(TTM)={val.pe_ttm:.1f}，估值偏高")
            elif val.pe_ttm > 0:
                score -= 0.3
                reasons.append(f"PE(TTM)={val.pe_ttm:.1f}，估值过高，安全边际不足")
            else:
                score -= 0.4
                reasons.append("PE 为负，企业亏损")

        # PB 分析
        if val.pb is not None:
            if val.pb < 1:
                score += 0.2
                reasons.append(f"PB={val.pb:.2f}，破净，资产价值支撑")
            elif val.pb < 2:
                score += 0.1
                reasons.append(f"PB={val.pb:.2f}，估值合理")
            elif val.pb > 4:
                score -= 0.2
                reasons.append(f"PB={val.pb:.2f}，估值过高")

        # 市值分析（能力圈 + 规模）
        market_cap = state.basic_info.market_cap
        if market_cap is not None:
            if market_cap < 1:
                score -= 0.3
                reasons.append(f"市值{market_cap:.1f}亿，规模过小，超出能力圈")
            elif market_cap < 5:
                score -= 0.1
                reasons.append(f"市值{market_cap:.1f}亿，规模偏小")

        # 现金流分析（简化：用成交额代表流动性）
        amount = state.market_data.amount
        if amount is not None:
            if amount < 100:  # < 100万
                score -= 0.2
                reasons.append(f"日均成交额{amount:.0f}万，流动性不足")

        return score, reasons

    async def _llm_analysis(self, state: ETFState, rule_score: float,
                             rule_reasons: list[str]) -> Optional[str]:
        """LLM 解释增强"""
        # 检查 LLM 客户端可用性
        if self.llm._get_client() is None:
            logger.warning("LLM 客户端不可用，跳过 LLM 增强分析")
            return None
            
        try:
            # 准备数据，标记缺失项
            data_parts = []
            missing_data = []
            
            data_parts.append(f"ETF: {state.basic_info.name} ({state.basic_info.code})")
            data_parts.append(f"行业: {state.basic_info.industry} / {state.basic_info.sub_industry}")
            
            if state.market_data.current_price is not None:
                data_parts.append(f"当前价: {state.market_data.current_price}")
            else:
                missing_data.append("当前价")
                
            if state.valuation_data.pe_ttm is not None:
                data_parts.append(f"PE(TTM): {state.valuation_data.pe_ttm}")
            else:
                missing_data.append("PE")
                
            if state.valuation_data.pb is not None:
                data_parts.append(f"PB: {state.valuation_data.pb}")
            else:
                missing_data.append("PB")
                
            if state.basic_info.market_cap is not None:
                data_parts.append(f"总市值: {state.basic_info.market_cap}亿")
            else:
                missing_data.append("市值")

            # 添加规则分析结果
            data_parts.append(f"\n规则分析评分: {rule_score:.2f}（-1到1）")
            data_parts.append(f"规则分析理由: {'；'.join(rule_reasons)}")
            
            # 添加数据缺失提示
            if missing_data:
                data_parts.append(f"\n[注意] 以下数据缺失: {', '.join(missing_data)}")
                data_parts.append("请在分析中说明数据缺失对结论的影响")

            prompt = "\n".join(data_parts) + "\n\n请评估护城河质量和安全边际，引用具体数据进行分析。"

            response = await self.llm.ainvoke(
                system_prompt=BUFFETT_SYSTEM_PROMPT,
                user_prompt=prompt,
            )
            return response
        except Exception as e:
            logger.error(f"巴菲特 Agent LLM 调用失败: {e}")
            return None

    async def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF

        Returns:
            AgentSignal
        """
        # 规则部分
        rule_score, rule_reasons = self._rule_based_analysis(state)

        # LLM 解释增强
        llm_response = await self._llm_analysis(state, rule_score, rule_reasons)

        # 综合判断
        if rule_score > 0.3:
            signal = SignalType.BUY
        elif rule_score < -0.3:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.9, 0.4 + abs(rule_score) * 0.5)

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
            reasoning="\n\n".join(reasoning_parts) if reasoning_parts else "价值投资分析中性",
        )
