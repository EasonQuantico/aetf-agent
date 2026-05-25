"""格雷厄姆 Agent（混合型）

规则部分：清算价值/净流动资产
LLM 部分：价值判断解释
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType
from core.agents.llm.llm_client import get_llm_client
from core.agents.prompts.templates import GRAHAM_SYSTEM_PROMPT


class GrahamAgent:
    """格雷厄姆 Agent

    混合型 Agent：
    - 规则部分：清算价值、净流动资产、安全边际
    - LLM 部分：价值判断解释
    """

    name = "graham_agent"
    description = "格雷厄姆价值投资 Agent（混合型）"

    def __init__(self):
        self.llm = get_llm_client()

    def _rule_based_analysis(self, state: ETFState) -> tuple[float, list[str]]:
        """规则部分：清算价值/安全边际分析

        Returns:
            (score, reasons)
        """
        score = 0.0
        reasons = []
        val = state.valuation_data

        # PB 分析（核心：破净 = 低于清算价值）
        if val.pb is not None:
            if val.pb < 0.8:
                score += 0.4
                reasons.append(f"PB={val.pb:.2f}，远低于净资产，安全边际极高")
            elif val.pb < 1.0:
                score += 0.3
                reasons.append(f"PB={val.pb:.2f}，破净，存在清算价值保护")
            elif val.pb < 1.5:
                score += 0.1
                reasons.append(f"PB={val.pb:.2f}，接近净资产，安全边际尚可")
            elif val.pb > 3:
                score -= 0.2
                reasons.append(f"PB={val.pb:.2f}，远高于净资产，缺乏价值保护")
            elif val.pb > 5:
                score -= 0.3
                reasons.append(f"PB={val.pb:.2f}，估值泡沫")

        # PE 分析
        if val.pe_ttm is not None:
            if val.pe_ttm < 0:
                score -= 0.3
                reasons.append("企业亏损，不符合价值投资标准")
            elif val.pe_ttm < 10:
                score += 0.2
                reasons.append(f"PE={val.pe_ttm:.1f}，极低估值")
            elif val.pe_ttm < 20:
                score += 0.1
                reasons.append(f"PE={val.pe_ttm:.1f}，估值合理")
            elif val.pe_ttm > 40:
                score -= 0.2
                reasons.append(f"PE={val.pe_ttm:.1f}，估值过高")

        # 安全边际评估
        # 简化：PB < 1.5 且 PE < 25 → 充足安全边际
        has_safety = False
        if val.pb and val.pb < 1.5 and val.pe_ttm and 0 < val.pe_ttm < 25:
            has_safety = True
            score += 0.1
            reasons.append("估值指标显示安全边际充足")

        # 市场先生检验——波动率越大越需要安全边际
        vol = state.risk_metrics.volatility_30d
        if vol is not None:
            if vol > 0.30 and not has_safety:
                score -= 0.2
                reasons.append(f"高波动({vol:.0%})但缺乏安全边际保护")

        return score, reasons

    async def _llm_analysis(self, state: ETFState, rule_score: float,
                             rule_reasons: list[str]) -> Optional[str]:
        """LLM 价值判断"""
        # 检查 LLM 客户端可用性
        if self.llm._get_client() is None:
            logger.warning("LLM 客户端不可用，跳过 LLM 增强分析")
            return None
            
        try:
            # 准备数据，标记缺失项
            data_parts = []
            missing_data = []
            
            data_parts.append(f"ETF: {state.basic_info.name} ({state.basic_info.code})")
            
            if state.valuation_data.pb is not None:
                data_parts.append(f"PB: {state.valuation_data.pb}")
            else:
                missing_data.append("PB")
                
            if state.valuation_data.pe_ttm is not None:
                data_parts.append(f"PE(TTM): {state.valuation_data.pe_ttm}")
            else:
                missing_data.append("PE")
                
            if state.risk_metrics.volatility_30d is not None:
                data_parts.append(f"30日波动率: {state.risk_metrics.volatility_30d:.2%}")
            else:
                missing_data.append("波动率")

            # 添加规则分析结果
            data_parts.append(f"\n规则分析评分: {rule_score:.2f}")
            data_parts.append(f"规则分析理由: {'；'.join(rule_reasons)}")
            
            # 添加数据缺失提示
            if missing_data:
                data_parts.append(f"\n[注意] 以下数据缺失: {', '.join(missing_data)}")
                data_parts.append("请在分析中说明数据缺失对结论的影响")

            prompt = "\n".join(data_parts) + "\n\n请从价值投资角度判断安全边际，引用具体PE/PB数据与格雷厄姆标准对比。"

            return await self.llm.ainvoke(
                system_prompt=GRAHAM_SYSTEM_PROMPT,
                user_prompt=prompt,
            )
        except Exception as e:
            logger.error(f"格雷厄姆 Agent LLM 调用失败: {e}")
            return None

    async def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF"""
        rule_score, rule_reasons = self._rule_based_analysis(state)
        llm_response = await self._llm_analysis(state, rule_score, rule_reasons)

        if rule_score > 0.3:
            signal = SignalType.BUY
        elif rule_score < -0.3:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.85, 0.35 + abs(rule_score) * 0.5)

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
            reasoning="；".join(reasoning_parts) if reasoning_parts else "价值投资分析中性",
        )
