"""Scoring API endpoints for data pool analysis."""

from fastapi import APIRouter, Query, HTTPException
from datetime import datetime
from typing import Optional
import pandas as pd
from loguru import logger

router = APIRouter(prefix="/scoring", tags=["评分分析"])


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
):
    """Score all items in a data pool."""
    try:
        from core.data.astock.provider import get_data_provider
        from core.data.pool.config import PoolConfig
        from core.data.pool.rate_limiter import RateLimiter
        from core.data.pool.etf_pool import ETFPool
        from core.data.pool.stock_pool import StockPool
        from core.scoring.quick_scorer import get_quick_scorer

        provider = get_data_provider()
        config = PoolConfig()
        limiter = RateLimiter(config)
        scorer = get_quick_scorer()

        if type == "etf":
            pool = ETFPool(config, limiter)
            df = pool.fetch_top_etfs(etf_codes=[], force_refresh=False)
            df = df.head(n)
            items = df.to_dict(orient="records")
        elif type == "stock":
            pool = StockPool(config, limiter)
            df = pool.extract_stocks_from_etfs(etf_codes=[], force_refresh=False)
            items = df.to_dict(orient="records")
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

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
):
    """Get industry distribution and performance analysis."""
    try:
        from core.data.astock.provider import get_data_provider
        from core.data.pool.config import PoolConfig
        from core.data.pool.rate_limiter import RateLimiter
        from core.data.pool.etf_pool import ETFPool
        from core.data.pool.stock_pool import StockPool

        provider = get_data_provider()
        config = PoolConfig()
        limiter = RateLimiter(config)

        if type == "etf":
            pool = ETFPool(config, limiter)
            df = pool.fetch_top_etfs(etf_codes=[], force_refresh=False)
        else:
            pool = StockPool(config, limiter)
            df = pool.extract_stocks_from_etfs(etf_codes=[], force_refresh=False)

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
    except Exception as e:
        raise HTTPException(500, str(e))
