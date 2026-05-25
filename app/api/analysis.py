"""Agent 分析接口

/agent/run - 运行 Agent 分析
"""

from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.data.schema import ETFState
from core.data.astock.provider import get_data_provider
from core.data.preprocess.transformer import get_preprocessor
from core.workflows.graph import get_workflow
from core.explain.enhancer import BuffettSkillEnhancer, MungerSkillEnhancer

router = APIRouter(prefix="/agent", tags=["Agent分析"])


@router.post("/run", summary="运行Agent分析")
async def run_analysis(
    code: str = Query(..., description="ETF代码"),
    enrich: bool = Query(True, description="是否运行解释增强"),
):
    """运行完整 Agent 分析流程

    数据获取 → Agent 并行分析 → 评分 → 汇总 → 解释增强
    """
    try:
        provider = get_data_provider()
        preprocessor = get_preprocessor()
        workflow = get_workflow()

        # 1. 获取实时行情
        spot_df = provider.get_etf_spot()
        if spot_df.empty:
            raise HTTPException(status_code=503, detail="数据源暂时不可用")

        # 查找目标 ETF
        row = spot_df[spot_df["code"] == code]
        if row.empty:
            raise HTTPException(status_code=404, detail=f"ETF {code} 不存在")

        row_data = row.iloc[0]
        name = str(row_data.get("name", ""))

        # 2. 构建基础 ETFState
        state = preprocessor.build_etf_state_from_spot(code, name, row_data)

        # 3. 丰富数据（技术指标、风险、资金、新闻）
        state = preprocessor.enrich_etf_state(state)

        # 4. 运行 Agent 分析工作流
        state = await workflow.run(state)

        # 5. 解释增强
        enhancement = {}
        if enrich:
            try:
                buffett_enhancer = BuffettSkillEnhancer()
                munger_enhancer = MungerSkillEnhancer()

                buffett_result = await buffett_enhancer.enhance(state)
                munger_result = await munger_enhancer.enhance(state)

                enhancement = {
                    "buffett_skill": buffett_result,
                    "munger_skill": munger_result,
                }
            except Exception as e:
                logger.error(f"解释增强失败: {e}")
                enhancement = {"error": str(e)}

        return {
            "etf_state": state.model_dump(),
            "enhancement": enhancement,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Agent 分析失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", summary="批量Agent分析")
async def batch_analysis(
    codes: list[str] = Query(..., description="ETF代码列表"),
    enrich: bool = Query(False, description="是否运行解释增强（批量建议关闭）"),
):
    """批量运行 Agent 分析"""
    import asyncio

    results = []
    workflow = get_workflow()
    provider = get_data_provider()
    preprocessor = get_preprocessor()

    spot_df = provider.get_etf_spot()

    for code in codes:
        try:
            row = spot_df[spot_df["code"] == code]
            if row.empty:
                results.append({"code": code, "error": "ETF 不存在"})
                continue

            row_data = row.iloc[0]
            name = str(row_data.get("name", ""))

            state = preprocessor.build_etf_state_from_spot(code, name, row_data)
            state = preprocessor.enrich_etf_state(state)
            state = await workflow.run(state)

            results.append({
                "code": code,
                "name": name,
                "score": state.score.model_dump(),
                "recommendation": state.score.recommendation.value if state.score.recommendation else None,
            })
        except Exception as e:
            results.append({"code": code, "error": str(e)})

    return {"total": len(results), "results": results}
