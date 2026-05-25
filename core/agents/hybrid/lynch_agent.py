"""彼得·林奇 Agent（混合型）

规则部分：PEG/增长率
LLM 部分：成长逻辑解释
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import LYNCH_SYSTEM_PROMPT


class LynchAgent:
    """林奇 Agent

    混合型 Agent：
    - 规则部分：PEG 分析、增长率评估
    - LLM 部分：成长逻辑、公司分类
    """

    name = "lynch_agent"
    description = "彼得·林奇成长投资 Agent（混合型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _rule_based_analysis(self, state: ETFState) -> tuple[float, list[str]]:
        """规则部分：PEG/增长率分析

        Returns:
            (score, reasons)
        """
        score = 0.0
        reasons = []
        val = state.valuation_data

        # PEG 分析
        if val.peg is not None:
            if val.peg < 0.5:
                score += 0.4
                reasons.append(f"PEG={val.peg:.2f}，极度低估，增长远超估值")
            elif val.peg < 1.0:
                score += 0.3
                reasons.append(f"PEG={val.peg:.2f}，增长超预期，估值合理偏低")
            elif val.peg < 1.5:
                score += 0.1
                reasons.append(f"PEG={val.peg:.2f}，增长与估值匹配")
            elif val.peg < 2.0:
                score -= 0.1
                reasons.append(f"PEG={val.peg:.2f}，增长不及估值")
            else:
                score -= 0.2
                reasons.append(f"PEG={val.peg:.2f}，增长远不及估值")

        # 用 PE 替代 PEG（当 PEG 不可用时）
        elif val.pe_ttm is not None and val.pe_ttm > 0:
            # 简化：PE < 25 且行业有成长性 → 偏多
            industry = state.basic_info.industry
            growth_industries = ["科技", "新能源", "医药"]
            if val.pe_ttm < 20 and industry in growth_industries:
                score += 0.2
                reasons.append(f"PE={val.pe_ttm:.1f}在成长行业中偏低")
            elif val.pe_ttm < 15:
                score += 0.15
                reasons.append(f"PE={val.pe_ttm:.1f}，估值偏低")
            elif val.pe_ttm > 40:
                score -= 0.15
                reasons.append(f"PE={val.pe_ttm:.1f}，需要高增长才能支撑")

        # 动量因子——林奇也关注市场表现
        change_pct = state.market_data.change_pct
        if change_pct is not None:
            if -5 < change_pct < 15:
                score += 0.05
                reasons.append(f"近一月涨幅{change_pct:.1f}%，走势稳健")
            elif change_pct > 30:
                score -= 0.1
                reasons.append(f"近一月涨幅{change_pct:.1f}%，过热风险")

        # 行业成长性
        industry = state.basic_info.industry
        industry_growth = {
            "科技": 0.15, "新能源": 0.12, "医药": 0.10,
            "消费": 0.08, "制造": 0.05, "金融": 0.03,
            "周期": 0.02, "军工": 0.05,
        }
        growth_bonus = industry_growth.get(industry, 0)
        score += growth_bonus
        if growth_bonus > 0.05:
            reasons.append(f"{industry}行业成长性较好")

        return score, reasons

    async def _llm_analysis(self, state: ETFState, rule_score: float,
                             rule_reasons: list[str]) -> Optional[str]:
        """LLM 成长逻辑解释"""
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
            
            if state.valuation_data.peg is not None:
                data_parts.append(f"PEG: {state.valuation_data.peg}")
            else:
                missing_data.append("PEG")
                
            if state.valuation_data.pe_ttm is not None:
                data_parts.append(f"PE(TTM): {state.valuation_data.pe_ttm}")
            else:
                missing_data.append("PE(TTM)")
                
            if state.market_data.change_pct is not None:
                data_parts.append(f"近期涨幅: {state.market_data.change_pct:.1f}%")
            else:
                missing_data.append("近期涨幅")
                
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

            prompt = "\n".join(data_parts) + "\n\n请从成长投资角度分析，判断该 ETF 属于哪种投资类型（缓慢增长/稳定增长/快速增长/周期），引用具体数据进行分析。"

            response = await self.llm.ainvoke(
                system_prompt=LYNCH_SYSTEM_PROMPT,
                user_prompt=prompt,
            )
            return response
        except Exception as e:
            logger.error(f"林奇 Agent LLM 调用失败: {e}")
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
        elif rule_score < -0.2:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.85, 0.35 + abs(rule_score) * 0.4)

        # 构建 reasoning，区分规则分析和 LLM 增强
        reasoning_parts = []
        
        # 添加规则分析结论
        if rule_reasons:
            reasoning_parts.append(f"[规则分析] {'；'.join(rule_reasons)}")
        
        # 添加 LLM 增强分析
        if llm_response:
            # 保留完整的 LLM 分析，不截断
            reasoning_parts.append(f"[LLM深度分析] {llm_response}")
        else:
            reasoning_parts.append("[LLM增强不可用] 仅基于规则分析")

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasoning_parts) if reasoning_parts else "成长投资分析中性",
        )
