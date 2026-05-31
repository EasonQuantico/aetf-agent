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
_rate_limiter = RateLimiter(calls_per_second=1.5, burst_size=3)
_etf_pool = ETFPool(_config, _rate_limiter)
_stock_pool = StockPool(_config, _rate_limiter)


def _score_item(item: dict, scorer) -> dict:
    """对单个数据项进行评分"""
    try:
        from core.data.schema import ETFState, BasicInfo, MarketData, ValuationData

        state = ETFState(
            basic_info=BasicInfo(
                code=str(item.get("code", "")),
                name=str(item.get("name", "")),
                industry=str(item.get("industry", "")),
            ),
            market_data=MarketData(
                current_price=item.get("close") or item.get("current_price"),
                change_pct=item.get("change_pct"),
                volume=item.get("volume"),
                amount=item.get("volume_amount") or item.get("amount"),
                turn_over_rate=item.get("turnover_rate"),
            ),
            valuation_data=ValuationData(
                pe_ttm=item.get("pe_ttm"),
                pb=item.get("pb"),
            ),
        )

        scored_state = scorer.score(state)

        return {
            "quant_score": scored_state.score.quant_factor_score,
            "agent_score": scored_state.score.agent_opinion_score,
            "sentiment_score": scored_state.score.sentiment_adjust,
            "final_score": scored_state.score.final_score,
            "recommendation": scored_state.score.recommendation.value if scored_state.score.recommendation else "hold",
        }
    except Exception as e:
        logger.debug(f"Scoring failed for {item.get('code')}: {e}")
        return {
            "quant_score": None,
            "agent_score": None,
            "sentiment_score": None,
            "final_score": None,
            "recommendation": "hold",
        }


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
):
    """Score all items in a data pool using QuickScorer."""
    try:
        from core.scoring.quick_scorer import get_quick_scorer

        scorer = get_quick_scorer()

        if type == "etf":
            df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
        elif type == "stock":
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=False)
            if etf_df.empty:
                raise HTTPException(500, detail="无法获取ETF数据池")
            codes = etf_df["code"].tolist()
            _stock_pool.config.stock_min_repeat = min_repeat
            df = await asyncio.to_thread(_stock_pool.extract_stocks_from_etfs, etf_codes=codes, force_refresh=False)
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

        items = df.to_dict(orient="records")

        # 对每个项目进行评分（在线程池中运行避免阻塞）
        def score_all():
            for item in items:
                score_result = _score_item(item, scorer)
                item["score"] = score_result
            return items

        items = await asyncio.to_thread(score_all)

        # Industry distribution
        industry_counts = {}
        industry_changes = {}
        industry_scores = {}
        for item in items:
            ind = item.get("industry", "未知")
            industry_counts[ind] = industry_counts.get(ind, 0) + 1
            change = item.get("change_pct", 0) or 0
            if ind not in industry_changes:
                industry_changes[ind] = []
            industry_changes[ind].append(change)
            # 收集行业评分
            final_score = item.get("score", {}).get("final_score")
            if final_score is not None:
                if ind not in industry_scores:
                    industry_scores[ind] = []
                industry_scores[ind].append(final_score)

        industry_avg_change = {
            k: round(sum(v) / len(v), 4) for k, v in industry_changes.items()
        }
        industry_avg_score = {
            k: round(sum(v) / len(v), 2) for k, v in industry_scores.items() if v
        }

        # 统计推荐分布
        recommendation_counts = {"buy": 0, "hold": 0, "sell": 0}
        for item in items:
            rec = item.get("score", {}).get("recommendation", "hold")
            recommendation_counts[rec] = recommendation_counts.get(rec, 0) + 1

        return {
            "type": type,
            "total": len(items),
            "items": items,
            "industry_distribution": industry_counts,
            "industry_avg_change": industry_avg_change,
            "industry_avg_score": industry_avg_score,
            "recommendation_counts": recommendation_counts,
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
