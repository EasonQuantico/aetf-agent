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
_SCORE_CACHE_DIR = Path("database/score_cache")
_SCORE_CACHE_DIR.mkdir(parents=True, exist_ok=True)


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


def _load_score_cache(pool_type: str) -> dict:
    """加载评分缓存"""
    today = datetime.now().strftime("%Y-%m-%d")
    cache_path = _SCORE_CACHE_DIR / f"{pool_type}_{today}.json"
    if cache_path.exists():
        try:
            import json
            with open(cache_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save_score_cache(pool_type: str, scores: dict):
    """保存评分缓存"""
    today = datetime.now().strftime("%Y-%m-%d")
    cache_path = _SCORE_CACHE_DIR / f"{pool_type}_{today}.json"
    try:
        import json
        with open(cache_path, 'w', encoding='utf-8') as f:
            json.dump(scores, f, ensure_ascii=False)
    except Exception as e:
        logger.warning(f"保存评分缓存失败: {e}")


def _score_item_quick(item: dict) -> dict:
    """快速评分 - 基于涨跌幅、换手率、成交额等指标"""
    try:
        change_pct = float(item.get("change_pct", 0) or 0)
        turnover = float(item.get("turnover_rate", 0) or 0)
        volume = float(item.get("volume_amount", 0) or 0)

        # 动量评分 (0-5)
        if change_pct >= 5:
            momentum = 4.5
        elif change_pct >= 3:
            momentum = 4.0
        elif change_pct >= 1:
            momentum = 3.5
        elif change_pct >= 0:
            momentum = 3.0
        elif change_pct >= -1:
            momentum = 2.5
        elif change_pct >= -3:
            momentum = 2.0
        elif change_pct >= -5:
            momentum = 1.5
        else:
            momentum = 1.0

        # 流动性评分 (0-5)
        if turnover >= 5:
            liquidity = 4.5
        elif turnover >= 2:
            liquidity = 4.0
        elif turnover >= 1:
            liquidity = 3.5
        elif turnover >= 0.5:
            liquidity = 3.0
        elif turnover >= 0.2:
            liquidity = 2.5
        else:
            liquidity = 2.0

        # 成交额评分 (0-5)
        if volume >= 1e9:
            volume_score = 4.5
        elif volume >= 5e8:
            volume_score = 4.0
        elif volume >= 1e8:
            volume_score = 3.5
        elif volume >= 5e7:
            volume_score = 3.0
        elif volume >= 1e7:
            volume_score = 2.5
        else:
            volume_score = 2.0

        return {
            "momentum": momentum,
            "liquidity": liquidity,
            "volume_score": volume_score,
        }
    except Exception:
        return {"momentum": None, "liquidity": None, "volume_score": None}


def _score_item_agent(item: dict) -> dict:
    """Agent评分 - 使用QuickScorer"""
    try:
        from core.scoring.quick_scorer import get_quick_scorer
        from core.data.schema import ETFState, BasicInfo, MarketData, ValuationData

        scorer = get_quick_scorer()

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

        scored = scorer.score(state)

        return {
            "quant_score": scored.score.quant_factor_score,
            "agent_score": scored.score.agent_opinion_score,
            "sentiment_score": scored.score.sentiment_adjust,
            "final_score": scored.score.final_score,
            "recommendation": scored.score.recommendation.value if scored.score.recommendation else "hold",
        }
    except Exception as e:
        logger.debug(f"Agent scoring failed for {item.get('code')}: {e}")
        return {
            "quant_score": None,
            "agent_score": None,
            "sentiment_score": None,
            "final_score": None,
            "recommendation": "hold",
        }


def _compute_combined_score(quick_scores: dict, agent_scores: dict) -> dict:
    """合并快速评分和Agent评分"""
    # 如果有Agent评分，优先使用
    if agent_scores.get("final_score") is not None:
        return {
            "quant_score": agent_scores.get("quant_score"),
            "agent_score": agent_scores.get("agent_score"),
            "sentiment_score": agent_scores.get("sentiment_score"),
            "final_score": agent_scores.get("final_score"),
            "recommendation": agent_scores.get("recommendation", "hold"),
            "momentum": quick_scores.get("momentum"),
            "liquidity": quick_scores.get("liquidity"),
            "volume_score": quick_scores.get("volume_score"),
            "score_type": "agent",
        }

    # 否则使用快速评分
    momentum = quick_scores.get("momentum") or 3.0
    liquidity = quick_scores.get("liquidity") or 2.0
    volume_score = quick_scores.get("volume_score") or 2.0
    final = round(momentum * 0.4 + liquidity * 0.3 + volume_score * 0.3, 2)

    if final >= 3.5:
        rec = "buy"
    elif final >= 2.5:
        rec = "hold"
    else:
        rec = "sell"

    return {
        "quant_score": None,
        "agent_score": None,
        "sentiment_score": None,
        "final_score": final,
        "recommendation": rec,
        "momentum": momentum,
        "liquidity": liquidity,
        "volume_score": volume_score,
        "score_type": "quick",
    }


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
    use_agent: bool = Query(False, description="使用Agent评分（较慢）"),
):
    """Score all items in a data pool."""
    try:
        if type == "etf":
            df = _load_etf_cache(n)
        elif type == "stock":
            df = _load_stock_cache(100)
            if not df.empty and "repeat_count" in df.columns:
                df = df[df["repeat_count"] >= min_repeat]
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

        if df.empty:
            raise HTTPException(404, "无缓存数据，请先在数据池页面刷新数据")

        items = df.to_dict(orient="records")

        # 修复 NaN/Inf 值（JSON 不支持）
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None

        # 检查是否有评分缓存
        cached_scores = _load_score_cache(type)
        has_cache = bool(cached_scores)

        # 快速评分（总是执行）
        for item in items:
            code = item.get("code", "")
            quick_scores = _score_item_quick(item)

            # 如果有缓存的Agent评分，使用它
            if code in cached_scores:
                item["score"] = cached_scores[code]
            else:
                # 使用快速评分
                item["score"] = _compute_combined_score(quick_scores, {})

        # 如果请求Agent评分且没有缓存，批量评分
        if use_agent and not has_cache:
            logger.info(f"开始Agent评分: {len(items)} 个项目")

            def batch_score():
                scores = {}
                for i, item in enumerate(items):
                    code = item.get("code", "")
                    agent_scores = _score_item_agent(item)
                    quick_scores = _score_item_quick(item)
                    combined = _compute_combined_score(quick_scores, agent_scores)
                    item["score"] = combined
                    scores[code] = combined
                    if (i + 1) % 10 == 0:
                        logger.info(f"Agent评分进度: {i+1}/{len(items)}")
                return scores

            scores = await asyncio.to_thread(batch_score)
            _save_score_cache(type, scores)
            logger.info(f"Agent评分完成: {len(scores)} 个项目")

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
            "has_agent_scores": has_cache or use_agent,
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
            df = _load_etf_cache(n)
        else:
            df = _load_stock_cache(100)
            if not df.empty and "repeat_count" in df.columns:
                df = df[df["repeat_count"] >= min_repeat]

        if df.empty:
            raise HTTPException(404, "无缓存数据，请先在数据池页面刷新数据")

        items = df.to_dict(orient="records")

        # 修复 NaN/Inf 值
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None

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
