"""Scoring API endpoints for data pool analysis."""

import asyncio
import pandas as pd
from fastapi import APIRouter, Query, HTTPException
from datetime import datetime
from typing import Optional
from pathlib import Path
from loguru import logger

router = APIRouter(prefix="/scoring", tags=["评分分析"])

# 每日缓存目录
_DAILY_CACHE_DIR = Path("database/daily_cache")


def _load_etf_cache(n: int = 100) -> pd.DataFrame:
    """从每日缓存加载ETF数据"""
    today = datetime.now().strftime("%Y-%m-%d")
    cache_path = _DAILY_CACHE_DIR / f"etf_pool_{today}.parquet"
    if cache_path.exists():
        try:
            df = pd.read_parquet(cache_path)
            return df.head(n) if len(df) > n else df
        except Exception as e:
            logger.warning(f"加载ETF缓存失败: {e}")
    return pd.DataFrame()


def _load_stock_cache(etf_count: int = 100) -> pd.DataFrame:
    """从每日缓存加载个股数据"""
    today = datetime.now().strftime("%Y-%m-%d")
    cache_path = _DAILY_CACHE_DIR / f"stock_pool_{today}_{etf_count}etfs.parquet"
    if cache_path.exists():
        try:
            return pd.read_parquet(cache_path)
        except Exception as e:
            logger.warning(f"加载个股缓存失败: {e}")
    return pd.DataFrame()


def _score_item(item: dict) -> dict:
    """快速评分 - 基于涨跌幅、换手率等指标计算"""
    try:
        change_pct = float(item.get("change_pct", 0) or 0)
        turnover = float(item.get("turnover_rate", 0) or 0)
        volume = float(item.get("volume_amount", 0) or 0)

        # 动量评分 (0-5): 涨跌幅映射
        if change_pct >= 5:
            momentum_score = 4.5
        elif change_pct >= 3:
            momentum_score = 4.0
        elif change_pct >= 1:
            momentum_score = 3.5
        elif change_pct >= 0:
            momentum_score = 3.0
        elif change_pct >= -1:
            momentum_score = 2.5
        elif change_pct >= -3:
            momentum_score = 2.0
        elif change_pct >= -5:
            momentum_score = 1.5
        else:
            momentum_score = 1.0

        # 流动性评分 (0-5): 换手率映射
        if turnover >= 5:
            liquidity_score = 4.5
        elif turnover >= 2:
            liquidity_score = 4.0
        elif turnover >= 1:
            liquidity_score = 3.5
        elif turnover >= 0.5:
            liquidity_score = 3.0
        elif turnover >= 0.2:
            liquidity_score = 2.5
        else:
            liquidity_score = 2.0

        # 综合评分 = 动量 * 0.6 + 流动性 * 0.4
        final_score = round(momentum_score * 0.6 + liquidity_score * 0.4, 2)

        # 推荐
        if final_score >= 3.5:
            recommendation = "buy"
        elif final_score >= 2.5:
            recommendation = "hold"
        else:
            recommendation = "sell"

        return {
            "momentum_score": momentum_score,
            "liquidity_score": liquidity_score,
            "final_score": final_score,
            "recommendation": recommendation,
        }
    except Exception as e:
        logger.debug(f"Scoring failed for {item.get('code')}: {e}")
        return {
            "momentum_score": None,
            "liquidity_score": None,
            "final_score": None,
            "recommendation": "hold",
        }


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
):
    """Score all items in a data pool."""
    try:
        if type == "etf":
            df = await asyncio.to_thread(_load_etf_cache, n)
        elif type == "stock":
            df = await asyncio.to_thread(_load_stock_cache, 100)
            # 按 min_repeat 过滤
            if not df.empty and "repeat_count" in df.columns:
                df = df[df["repeat_count"] >= min_repeat]
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

        if df.empty:
            raise HTTPException(404, "无缓存数据，请先在数据池页面刷新数据")

        items = df.to_dict(orient="records")

        # 对每个项目进行快速评分
        for item in items:
            item["score"] = _score_item(item)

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
            df = await asyncio.to_thread(_load_etf_cache, n)
        else:
            df = await asyncio.to_thread(_load_stock_cache, 100)
            if not df.empty and "repeat_count" in df.columns:
                df = df[df["repeat_count"] >= min_repeat]

        if df.empty:
            raise HTTPException(404, "无缓存数据，请先在数据池页面刷新数据")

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
