"""Scoring API endpoints for data pool analysis."""

import asyncio
from fastapi import APIRouter, Query, HTTPException
from datetime import datetime
from typing import Optional
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.pool.etf_pool import ETFPool
from core.data.pool.stock_pool import StockPool

router = APIRouter(prefix="/scoring", tags=["评分分析"])

# Shared instances
_config = PoolConfig()
_rate_limiter = RateLimiter(calls_per_second=2.0, burst_size=5)
_etf_pool = ETFPool(_config, _rate_limiter)
_stock_pool = StockPool(_config, _rate_limiter)


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
):
    """Score all items in a data pool."""
    try:
        if type == "etf":
            df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
        elif type == "stock":
            # 从ETF数据池获取ETF代码
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
            if etf_df.empty:
                raise HTTPException(500, detail="无法获取ETF数据池")
            codes = etf_df["code"].tolist()
            _stock_pool.config.stock_min_repeat = min_repeat
            df = await asyncio.to_thread(_stock_pool.extract_stocks_from_etfs, etf_codes=codes, force_refresh=False)
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

        items = df.to_dict(orient="records")

        # Industry distribution
        industry_counts = {}
        industry_changes = {}
        for item in items:
            ind = item.get("industry", "未知")
            industry_counts[ind] = industry_counts.get(ind, 0) + 1
            change = item.get("change_pct", 0) or 0
            if ind not in industry_changes:
                industry_changes[ind] = []
            industry_changes[ind].append(change)

        industry_avg_change = {
            k: round(sum(v) / len(v), 4) for k, v in industry_changes.items()
        }

        return {
            "type": type,
            "total": len(items),
            "items": items,
            "industry_distribution": industry_counts,
            "industry_avg_change": industry_avg_change,
            "generated_at": datetime.now().isoformat(),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Scoring error: {e}")
        raise HTTPException(500, str(e))


@router.get("/industry")
async def industry_analysis(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs"),
    min_repeat: int = Query(3, description="Min repeat count for stocks"),
):
    """Get industry distribution and performance analysis."""
    try:
        if type == "etf":
            df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
        else:
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
            codes = etf_df["code"].tolist() if not etf_df.empty else []
            _stock_pool.config.stock_min_repeat = min_repeat
            df = await asyncio.to_thread(_stock_pool.extract_stocks_from_etfs, etf_codes=codes, force_refresh=False)

        items = df.to_dict(orient="records")

        industry_data = {}
        for item in items:
            ind = item.get("industry", "未知")
            if ind not in industry_data:
                industry_data[ind] = {"count": 0, "changes": [], "volumes": []}
            industry_data[ind]["count"] += 1
            industry_data[ind]["changes"].append(item.get("change_pct", 0) or 0)
            industry_data[ind]["volumes"].append(item.get("volume_amount", 0) or 0)

        result = []
        for ind, data in industry_data.items():
            result.append({
                "industry": ind,
                "count": data["count"],
                "avg_change": round(sum(data["changes"]) / len(data["changes"]), 4),
                "total_volume": sum(data["volumes"]),
            })

        result.sort(key=lambda x: x["count"], reverse=True)

        return {"type": type, "industries": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Industry analysis error: {e}")
        raise HTTPException(500, str(e))
