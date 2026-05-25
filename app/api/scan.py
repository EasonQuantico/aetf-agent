"""ETF 筛选接口

/etf/scan - ETF 筛选与分类
"""

from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.data.astock.provider import get_data_provider
from core.data.etf_pool.classifier import (
    classify_etf, get_all_industries, get_sub_industries,
    INDUSTRY_CATEGORIES, INDUSTRIES, ALL_SUB_INDUSTRIES,
)
from core.data.preprocess.transformer import get_preprocessor
from core.data.schema import ETFState
from app.config.settings import etf_filter_config

router = APIRouter(prefix="/etf", tags=["ETF筛选"])


@router.get("/scan", summary="筛选ETF")
async def scan_etfs(
    industry: Optional[str] = Query(None, description="一级行业门类筛选"),
    sub_industry: Optional[str] = Query(None, description="二级细分赛道筛选"),
    max_market_cap: Optional[float] = Query(None, description="最大市值(亿)"),
    top_n: Optional[int] = Query(None, description="每赛道取前N只"),
    sort_by: str = Query("change_pct", description="排序字段"),
    sort_order: str = Query("desc", description="排序方向 asc/desc"),
):
    """筛选 ETF

    按 8 大行业门类 → 36 个细分赛道 → 规模过滤 → 涨幅排序 → 数量控制
    """
    try:
        provider = get_data_provider()
        preprocessor = get_preprocessor()

        # 获取 ETF 实时行情
        df = provider.get_etf_spot()
        if df.empty:
            raise HTTPException(status_code=503, detail="数据源暂时不可用")

        # 参数默认值
        max_cap = max_market_cap or etf_filter_config.max_market_cap
        n = top_n or etf_filter_config.top_n_per_sector

        # 行业筛选
        if industry and industry in INDUSTRIES:
            pass  # 后面按分类过滤

        # 为每只 ETF 分类
        results = []
        for _, row in df.iterrows():
            code = str(row.get("code", ""))
            name = str(row.get("name", ""))

            if not code or not name:
                continue

            # 分类
            etf_industry, etf_sub = classify_etf(name, code)

            # 行业筛选
            if industry and etf_industry != industry:
                continue
            if sub_industry and etf_sub != sub_industry:
                continue

            # 构建基础 ETFState
            try:
                state = preprocessor.build_etf_state_from_spot(code, name, row)
            except Exception as e:
                logger.warning(f"构建 ETFState 失败 {code}: {e}")
                continue

            # 市值过滤
            if state.basic_info.market_cap and state.basic_info.market_cap > max_cap:
                continue

            results.append(state.model_dump())

        # 排序
        if sort_by and results:
            reverse = sort_order == "desc"
            results.sort(
                key=lambda x: x.get("market_data", {}).get(sort_by, 0) or 0,
                reverse=reverse,
            )

        # 每赛道数量控制
        sector_count = {}
        filtered = []
        for item in results:
            sub = item.get("basic_info", {}).get("sub_industry", "")
            count = sector_count.get(sub, 0)
            if count < n:
                filtered.append(item)
                sector_count[sub] = count + 1

        return {
            "total": len(filtered),
            "industry_filter": industry,
            "sub_industry_filter": sub_industry,
            "max_market_cap": max_cap,
            "top_n_per_sector": n,
            "data": filtered,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"ETF 筛选失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/industries", summary="获取行业分类")
async def get_industries():
    """获取 8 大行业 × 36 赛道分类"""
    return {
        "industries": INDUSTRIES,
        "categories": INDUSTRY_CATEGORIES,
        "total_sub_industries": len(ALL_SUB_INDUSTRIES),
    }


@router.get("/classify", summary="自动分类ETF")
async def classify_etf_endpoint(name: str = Query(..., description="ETF名称")):
    """根据 ETF 名称自动归类"""
    industry, sub_industry = classify_etf(name)
    return {
        "name": name,
        "industry": industry,
        "sub_industry": sub_industry,
    }
