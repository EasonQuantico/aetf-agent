"""报告生成接口

/report/generate - 生成分析报告
"""

from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.data.schema import ETFState
from core.explain.enhancer import BuffettSkillEnhancer, MungerSkillEnhancer

router = APIRouter(prefix="/report", tags=["报告"])


@router.post("/generate", summary="生成分析报告")
async def generate_report(
    code: str = Query(..., description="ETF代码"),
    report_type: str = Query("full", description="报告类型 full/summary/quick"),
):
    """生成 ETF 分析报告

    包含：基本信息、行情、因子分析、Agent 信号、评分、风险提示
    """
    try:
        from core.data.astock.provider import get_data_provider
        from core.data.preprocess.transformer import get_preprocessor
        from core.workflows.graph import get_workflow

        provider = get_data_provider()
        preprocessor = get_preprocessor()
        workflow = get_workflow()

        # 获取数据
        spot_df = provider.get_etf_spot()
        row = spot_df[spot_df["code"] == code]
        if row.empty:
            raise HTTPException(status_code=404, detail=f"ETF {code} 不存在")

        row_data = row.iloc[0]
        name = str(row_data.get("name", ""))

        # 构建并分析
        state = preprocessor.build_etf_state_from_spot(code, name, row_data)
        state = preprocessor.enrich_etf_state(state)
        state = await workflow.run(state)

        # 解释增强
        buffett_result = await BuffettSkillEnhancer().enhance(state)
        munger_result = await MungerSkillEnhancer().enhance(state)

        # 生成报告
        if report_type == "quick":
            return _quick_report(state)
        elif report_type == "summary":
            return _summary_report(state, buffett_result, munger_result)
        else:
            return _full_report(state, buffett_result, munger_result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"报告生成失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


def _quick_report(state: ETFState) -> dict:
    """快速报告"""
    return {
        "code": state.basic_info.code,
        "name": state.basic_info.name,
        "industry": state.basic_info.industry,
        "current_price": state.market_data.current_price,
        "change_pct": state.market_data.change_pct,
        "final_score": state.score.final_score,
        "recommendation": state.score.recommendation.value if state.score.recommendation else None,
    }


def _summary_report(state: ETFState, buffett: dict, munger: dict) -> dict:
    """摘要报告"""
    return {
        **_quick_report(state),
        "pe_ttm": state.valuation_data.pe_ttm,
        "pb": state.valuation_data.pb,
        "market_cap": state.basic_info.market_cap,
        "quant_score": state.score.quant_factor_score,
        "agent_score": state.score.agent_opinion_score,
        "sentiment_score": state.score.sentiment_adjust,
        "risk_level": state.agent_signals.risk.risk_level if state.agent_signals.risk else None,
        "agent_signals": {
            "buffett": state.agent_signals.buffett.model_dump() if state.agent_signals.buffett else None,
            "munger": state.agent_signals.munger.model_dump() if state.agent_signals.munger else None,
            "graham": state.agent_signals.graham.model_dump() if state.agent_signals.graham else None,
        },
        "buffett_skill": buffett.get("moat_analysis"),
        "munger_skill": munger.get("reverse_thinking"),
    }


def _full_report(state: ETFState, buffett: dict, munger: dict) -> dict:
    """完整报告"""
    return {
        "etf_state": state.model_dump(),
        "buffett_skill": buffett,
        "munger_skill": munger,
    }
