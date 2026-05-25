# -*- coding: utf-8 -*-
"""解释增强模块 - 增强可解释性与数据对比"""

from typing import Optional
from loguru import logger
from core.data.schema import ETFState
from core.agents.llm.llm_client import get_llm_client


class BuffettSkillEnhancer:
    """Buffett Skill 深度价值分析增强"""

    def __init__(self):
        self.llm = get_llm_client()

    def _compute_moat_score(self, state: ETFState) -> dict:
        industry = state.basic_info.industry
        market_cap = state.basic_info.market_cap
        industry_moat = {
            "金融": 0.7, "医药": 0.6, "科技": 0.5, "消费": 0.6,
            "新能源": 0.4, "制造": 0.3, "周期": 0.2, "军工": 0.7,
            "电子科技": 0.5, "医药医疗": 0.6, "高端制造": 0.3,
            "消费领域": 0.6, "能源板块": 0.4, "周期板块": 0.2,
            "金融板块": 0.7, "军工领域": 0.7,
        }
        base_score = industry_moat.get(industry, 0.3)
        if market_cap and market_cap > 5:
            base_score += 0.1
        elif market_cap and market_cap < 2:
            base_score -= 0.1
        return {
            "moat_score": round(min(1.0, max(0.0, base_score)), 2),
            "moat_level": "strong" if base_score > 0.6 else ("moderate" if base_score > 0.4 else "weak"),
            "industry_type": industry,
        }

    def _compute_factor_contributions(self, state: ETFState) -> dict:
        """计算各因子对评分的贡献度"""
        contributions = {}
        pe = state.valuation_data.pe_ttm
        if pe is not None and pe > 0:
            if pe < 15:
                contributions["PE"] = {"dir": "positive", "strength": "strong", "desc": f"PE={pe:.1f}低估"}
            elif pe < 25:
                contributions["PE"] = {"dir": "positive", "strength": "medium", "desc": f"PE={pe:.1f}合理"}
            elif pe < 40:
                contributions["PE"] = {"dir": "neutral", "strength": "weak", "desc": f"PE={pe:.1f}偏高"}
            else:
                contributions["PE"] = {"dir": "negative", "strength": "strong", "desc": f"PE={pe:.1f}高估风险"}
        pb = state.valuation_data.pb
        if pb is not None:
            if pb < 1:
                contributions["PB"] = {"dir": "positive", "strength": "strong", "desc": f"PB={pb:.2f}破净"}
            elif pb < 2:
                contributions["PB"] = {"dir": "positive", "strength": "medium", "desc": f"PB={pb:.2f}合理"}
            elif pb > 5:
                contributions["PB"] = {"dir": "negative", "strength": "medium", "desc": f"PB={pb:.2f}偏高"}
        vol = state.risk_metrics.volatility_30d
        if vol is not None:
            if vol < 0.15:
                contributions["volatility"] = {"dir": "positive", "strength": "medium", "desc": f"波动率{vol:.2%}低"}
            elif vol > 0.25:
                contributions["volatility"] = {"dir": "negative", "strength": "strong", "desc": f"波动率{vol:.2%}高"}
        main_net = state.capital_flow.main_net_inflow
        if main_net is not None:
            if main_net > 1e8:
                contributions["capital_flow"] = {"dir": "positive", "strength": "strong", "desc": f"主力净流入{main_net/1e8:.2f}亿"}
            elif main_net < -1e8:
                contributions["capital_flow"] = {"dir": "negative", "strength": "strong", "desc": f"主力净流出{abs(main_net)/1e8:.2f}亿"}
        rsi = state.technical_indicators.rsi_14
        if rsi is not None:
            if rsi < 30:
                contributions["RSI"] = {"dir": "positive", "strength": "strong", "desc": f"RSI={rsi:.1f}超卖"}
            elif rsi > 70:
                contributions["RSI"] = {"dir": "negative", "strength": "strong", "desc": f"RSI={rsi:.1f}超买"}
        return contributions

    async def enhance(self, state: ETFState) -> dict:
        moat = self._compute_moat_score(state)
        contributions = self._compute_factor_contributions(state)
        llm_explanation = None
        try:
            contrib_text = ""
            for factor, info in contributions.items():
                contrib_text += f"- {factor}: {info[chr(100)+chr(105)+chr(114)]} - {info[chr(100)+chr(101)+chr(115)+chr(99)]}\n"
            prompt = f"请评估{state.basic_info.name}({state.basic_info.code})的护城河质量。\n行业:{state.basic_info.industry}/{state.basic_info.sub_industry}\nPE:{state.valuation_data.pe_ttm}\nPB:{state.valuation_data.pb}\n市值:{state.basic_info.market_cap}亿\n护城河评分:{moat[chr(109)+chr(111)+chr(97)+chr(116)+chr(95)+chr(115)+chr(99)+chr(111)+chr(114)+chr(101)]}\n\n因子贡献:\n{contrib_text}\n请用2-3句话解释护城河特点。"
            llm_explanation = await self.llm.ainvoke(
                system_prompt="你是巴菲特投资风格的价值分析师。基于提供的原始数据分析，不要编造数据。",
                user_prompt=prompt,
            )
        except Exception as e:
            logger.debug(f"Buffett LLM failed: {e}")
        return {
            "moat_analysis": moat,
            "factor_contributions": contributions,
            "llm_explanation": llm_explanation,
            "margin_of_safety": state.agent_signals.valuation.margin_of_safety if state.agent_signals.valuation else None,
        }


class MungerSkillEnhancer:
    """Munger Skill 交叉验证与解释"""

    def __init__(self):
        self.llm = get_llm_client()

    async def enhance(self, state: ETFState) -> dict:
        reverse_check = self._reverse_thinking_check(state)
        cross_validation = self._cross_validation(state)
        data_quality = self._assess_data_quality(state)
        llm_explanation = None
        try:
            missing_str = ", ".join(data_quality["missing_fields"]) if data_quality["missing_fields"] else "无"
            prompt = f"请对{state.basic_info.name}进行逆向检验。\n建议:{state.score.recommendation.value if state.score.recommendation else chr(78)+chr(47)+chr(65)}\n评分:{state.score.final_score}\n逆向:{reverse_check[chr(99)+chr(111)+chr(110)+chr(99)+chr(108)+chr(117)+chr(115)+chr(105)+chr(111)+chr(110)]}\n一致性:{cross_validation[chr(99)+chr(111)+chr(110)+chr(99)+chr(108)+chr(117)+chr(115)+chr(105)+chr(111)+chr(110)]}\n数据完整:{data_quality[chr(99)+chr(111)+chr(109)+chr(112)+chr(108)+chr(101)+chr(116)+chr(101)+chr(110)+chr(101)+chr(115)+chr(115)]:.0%}\n缺失:{missing_str}\n请指出被忽略的风险。"
            llm_explanation = await self.llm.ainvoke(
                system_prompt="你是查理·芒格，擅长逆向思维。基于原始数据分析，指出数据不可用处的影响，不编造数据。",
                user_prompt=prompt,
            )
        except Exception as e:
            logger.debug(f"Munger LLM failed: {e}")
        return {
            "reverse_thinking": reverse_check,
            "cross_validation": cross_validation,
            "data_quality": data_quality,
            "llm_explanation": llm_explanation,
        }

    @staticmethod
    def _assess_data_quality(state: ETFState) -> dict:
        checks = [
            ("PE", state.valuation_data.pe_ttm), ("PB", state.valuation_data.pb),
            ("market_cap", state.basic_info.market_cap), ("price", state.market_data.current_price),
            ("change_pct", state.market_data.change_pct), ("RSI", state.technical_indicators.rsi_14),
            ("MACD", state.technical_indicators.macd), ("ADX", state.technical_indicators.adx),
            ("volatility", state.risk_metrics.volatility_30d), ("drawdown", state.risk_metrics.max_drawdown_1y),
            ("liquidity", state.risk_metrics.liquidity_score), ("main_flow", state.capital_flow.main_net_inflow),
            ("northbound", state.capital_flow.northbound_net), ("volume", state.market_data.volume),
            ("turnover", state.market_data.turn_over_rate),
        ]
        total = len(checks)
        available = sum(1 for _, v in checks if v is not None)
        missing = [name for name, v in checks if v is None]
        completeness = available / total if total > 0 else 0
        return {
            "completeness": round(completeness, 2),
            "quality_level": "high" if completeness > 0.8 else ("medium" if completeness > 0.5 else "low"),
            "total_fields": total, "available_fields": available, "missing_fields": missing,
        }

    @staticmethod
    def _reverse_thinking_check(state: ETFState) -> dict:
        rec = state.score.recommendation
        args = []
        if rec == "buy" or (isinstance(rec, str) and rec == "buy"):
            if state.valuation_data.pe_ttm and state.valuation_data.pe_ttm > 40:
                args.append(f"PE({state.valuation_data.pe_ttm:.1f})偏高")
            if state.risk_metrics.volatility_30d and state.risk_metrics.volatility_30d > 0.25:
                args.append(f"波动率({state.risk_metrics.volatility_30d:.2%})偏高")
            if state.capital_flow.main_net_inflow and state.capital_flow.main_net_inflow < 0:
                args.append("主力资金流出")
        elif rec == "sell" or (isinstance(rec, str) and rec == "sell"):
            if state.valuation_data.pb and state.valuation_data.pb < 1:
                args.append("PB破净可能错过反弹")
        return {"counter_arguments": args, "conclusion": "passed" if not args else "caution"}

    @staticmethod
    def _cross_validation(state: ETFState) -> dict:
        directions = []
        for name in ["buffett", "munger", "graham", "lynch"]:
            sig = getattr(state.agent_signals, name, None)
            if sig and hasattr(sig, "signal"):
                sv = sig.signal.value if hasattr(sig.signal, "value") else str(sig.signal)
                directions.append(sv)
        if not directions:
            return {"consistency": 0, "conclusion": "insufficient_data", "directions": []}
        total = len(directions)
        ma = max(directions.count("buy"), directions.count("sell"), directions.count("hold"))
        c = ma / total if total > 0 else 0
        conc = "high_consensus" if c > 0.7 else ("partial" if c > 0.5 else "divergent")
        return {"directions": directions, "consistency": round(c, 2), "conclusion": conc}
