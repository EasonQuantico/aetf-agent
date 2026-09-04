"""Scoring API endpoints for data pool analysis."""

import math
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


def _find_latest_cache(pattern: str) -> Optional[Path]:
    """查找最新的缓存文件，如果今日无缓存则回退到最近的缓存"""
    today = datetime.now().strftime("%Y-%m-%d")
    today_path = _DAILY_CACHE_DIR / pattern.format(date=today)
    if today_path.exists():
        return today_path
    # 回退：找所有匹配的缓存文件，按日期排序取最新
    import re
    all_files = sorted(_DAILY_CACHE_DIR.glob(pattern.replace("{date}", "*")), reverse=True)
    for f in all_files:
        if re.search(r"\d{4}-\d{2}-\d{2}", f.name):
            logger.info(f"今日缓存不存在，回退到: {f.name}")
            return f
    return None


def _load_etf_cache(n: int = 100) -> pd.DataFrame:
    """从每日缓存加载ETF数据，自动回退到最近缓存"""
    cache_path = _find_latest_cache("etf_pool_{date}.parquet")
    if cache_path:
        try:
            df = pd.read_parquet(cache_path)
            logger.info(f"已加载ETF缓存: {cache_path.name}, {len(df)} 条")
            return df.head(n) if len(df) > n else df
        except Exception as e:
            logger.warning(f"加载ETF缓存失败: {e}")
    return pd.DataFrame()


def _load_stock_cache(etf_count: int = 100) -> pd.DataFrame:
    """从每日缓存加载个股数据，自动回退到最近缓存"""
    cache_path = _find_latest_cache(f"stock_pool_{{date}}_{etf_count}etfs.parquet")
    if cache_path:
        try:
            df = pd.read_parquet(cache_path)
            logger.info(f"已加载个股缓存: {cache_path.name}, {len(df)} 条")
            return df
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


def _safe_float(val, default=0.0):
    """安全转换为浮点数，处理 NaN/Inf"""
    try:
        v = float(val) if val is not None else default
        if math.isnan(v) or math.isinf(v):
            return default
        return v
    except (ValueError, TypeError):
        return default


def _score_item_comprehensive(item: dict) -> dict:
    """综合评分 - 计算量化评分、Agent评分、综合评分"""
    change_pct = _safe_float(item.get("change_pct"))
    turnover = _safe_float(item.get("turnover_rate"))
    volume = _safe_float(item.get("volume_amount"))
    pe = _safe_float(item.get("pe_ttm"))
    pb = _safe_float(item.get("pb"))

    # === 量化评分 (1-5) ===
    # 动量因子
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

    # 流动性因子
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

    # 成交额因子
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

    # 量化评分 = 动量*0.4 + 流动性*0.3 + 成交额*0.3
    quant_score = round(momentum * 0.4 + liquidity * 0.3 + volume_score * 0.3, 2)

    # === Agent评分 (1-5) ===
    # 估值因子
    if pe > 0 and pe < 15:
        valuation = 4.5
    elif pe >= 15 and pe < 25:
        valuation = 3.5
    elif pe >= 25 and pe < 40:
        valuation = 2.5
    elif pe >= 40:
        valuation = 1.5
    else:
        valuation = 3.0  # 无PE数据

    # 趋势因子（基于涨跌幅的连续性）
    if change_pct > 3:
        trend = 4.0
    elif change_pct > 1:
        trend = 3.5
    elif change_pct > 0:
        trend = 3.0
    elif change_pct > -1:
        trend = 2.5
    elif change_pct > -3:
        trend = 2.0
    else:
        trend = 1.5

    # 波动率因子（换手率高=波动大=风险高）
    if turnover > 5:
        volatility_risk = 2.0  # 高波动，高风险
    elif turnover > 2:
        volatility_risk = 3.0
    elif turnover > 1:
        volatility_risk = 3.5
    else:
        volatility_risk = 4.0  # 低波动，低风险

    # Agent评分 = 估值*0.4 + 趋势*0.35 + 风险*0.25
    agent_score = round(valuation * 0.4 + trend * 0.35 + volatility_risk * 0.25, 2)

    # === 综合评分 ===
    # 综合 = 量化*0.7 + Agent*0.2 + 情绪*0.1
    # 情绪微调: 基于换手率的简单情绪代理 (低换手→市场冷淡→偏负)
    sentiment = 3.0  # 中性基线
    if turnover >= 3:
        sentiment = 3.5  # 市场活跃
    elif turnover < 0.2:
        sentiment = 2.5  # 市场冷淡
    final_score = round(quant_score * 0.7 + agent_score * 0.2 + sentiment * 0.1, 2)

    # 推荐
    if final_score >= 3.8:
        recommendation = "buy"
    elif final_score >= 2.8:
        recommendation = "hold"
    else:
        recommendation = "sell"

    return {
        "quant_score": quant_score,
        "agent_score": agent_score,
        "final_score": final_score,
        "recommendation": recommendation,
        "momentum": momentum,
        "liquidity": liquidity,
        "volume_score": volume_score,
        "valuation": valuation,
        "trend": trend,
        "volatility_risk": volatility_risk,
        "score_type": "comprehensive",
    }


def _fix_nan_values(items: list):
    """修复列表中所有字典的 NaN/Inf 值"""
    for item in items:
        for k, v in item.items():
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                item[k] = None


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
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
        _fix_nan_values(items)

        # 综合评分
        for item in items:
            item["score"] = _score_item_comprehensive(item)

        # Industry distribution
        industry_counts = {}
        industry_changes = {}
        industry_scores = {}
        for item in items:
            ind = item.get("industry", "其他") or "其他"
            industry_counts[ind] = industry_counts.get(ind, 0) + 1
            change = _safe_float(item.get("change_pct"))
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

        # 推荐分布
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
            df = _load_etf_cache(n)
        else:
            df = _load_stock_cache(100)
            if not df.empty and "repeat_count" in df.columns:
                df = df[df["repeat_count"] >= min_repeat]

        if df.empty:
            raise HTTPException(404, "无缓存数据，请先在数据池页面刷新数据")

        items = df.to_dict(orient="records")
        _fix_nan_values(items)

        industry_data = {}
        for item in items:
            ind = item.get("industry", "其他") or "其他"
            if ind not in industry_data:
                industry_data[ind] = {"count": 0, "changes": [], "volumes": []}
            industry_data[ind]["count"] += 1
            industry_data[ind]["changes"].append(_safe_float(item.get("change_pct")))
            industry_data[ind]["volumes"].append(_safe_float(item.get("volume_amount")))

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
