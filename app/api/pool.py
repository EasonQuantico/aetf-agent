"""Data pool API endpoints.

/api/pool/etf       - Get ETF data pool
/api/pool/stock     - Get stock data pool
/api/pool/progress  - Get current fetch progress
/api/pool/export    - Export pool data to Excel
"""

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import FileResponse
from typing import Optional
import os
import asyncio
import threading
from datetime import datetime

from pathlib import Path
import pandas as pd

def _load_latest_daily_parquet(prefix: str):
    cache_dir = Path('database/daily_cache')
    if not cache_dir.exists():
        return None
    files = sorted(cache_dir.glob(f'{prefix}_*.parquet'), reverse=True)
    for path in files:
        try:
            df = pd.read_parquet(path)
            if not df.empty:
                return df
        except Exception:
            continue
    return None
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.pool.etf_pool import ETFPool
from core.data.pool.stock_pool import StockPool
from core.data.pool.exporter import ExcelExporter

router = APIRouter(prefix="/pool", tags=["数据池"])

# 共享实例 - 降低频率防止被封
_config = PoolConfig()
_rate_limiter = RateLimiter(calls_per_second=1.0, burst_size=2)
_etf_pool = ETFPool(_config, _rate_limiter)
_stock_pool = StockPool(_config, _rate_limiter)
_exporter = ExcelExporter(_config)

# 进度追踪
_progress = {
    "task": "idle",
    "current": 0,
    "total": 0,
    "message": "",
    "is_running": False,
}
_progress_lock = threading.Lock()


def _update_progress(task: str, current: int, total: int, message: str):
    """更新进度"""
    with _progress_lock:
        _progress["task"] = task
        _progress["current"] = current
        _progress["total"] = total
        _progress["message"] = message
        _progress["is_running"] = True


def _reset_progress():
    """重置进度"""
    with _progress_lock:
        _progress["task"] = "idle"
        _progress["current"] = 0
        _progress["total"] = 0
        _progress["message"] = ""
        _progress["is_running"] = False


@router.get("/progress", summary="获取数据获取进度")
async def get_progress():
    """获取当前数据获取任务的进度"""
    with _progress_lock:
        return dict(_progress)


@router.get("/etf", summary="获取 ETF 数据池")
async def get_etf_pool(
    n: int = Query(100, ge=1, le=500),
    force_refresh: bool = Query(False, description="强制刷新，清除缓存重新获取"),
):
    """获取 ETF 数据池"""
    try:
        _update_progress("etf_fetch", 0, n, f"正在获取前{n}只ETF数据...")

        def fetch():
            _update_progress("etf_fetch", 0, n, "正在从数据源获取ETF列表...")
            df = _etf_pool.fetch_top_etfs(n=n, force_refresh=force_refresh)
            _update_progress("etf_fetch", len(df), n, f"已获取 {len(df)} 只ETF")
            return df

        df = await asyncio.to_thread(fetch)
        _reset_progress()

        if len(df) > n:
            df = df.head(n)
        items = _safe_serialize(df)
        if not items:
            latest = _load_latest_daily_parquet('etf_pool')
            if latest is not None:
                items = _safe_serialize(latest)
        return {
            "items": items,
            "total": len(items),
            "generated_at": datetime.now().isoformat(),
        }
    except Exception as e:
        _reset_progress()
        logger.error(f"ETF pool endpoint failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stock", summary="获取个股数据池")
async def get_stock_pool(
    etf_codes: Optional[str] = Query(None, description="ETF代码列表(逗号分隔)"),
    min_repeat: int = Query(3, ge=1, description="最小出现次数"),
    n: int = Query(100, ge=1, le=500, description="从ETF数据池取前N只ETF"),
    force_refresh: bool = Query(False, description="强制刷新，清除缓存重新获取"),
):
    """获取个股数据池 — 从ETF数据池的ETF中筛选重复个股"""
    original_min_repeat = _stock_pool.config.stock_min_repeat
    try:
        etf_meta = {}
        if etf_codes:
            codes = [c.strip() for c in etf_codes.split(",") if c.strip()]
        else:
            # 从ETF数据池获取前N只ETF
            _update_progress("stock_etf", 0, n, "正在获取ETF列表...")
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=force_refresh)
            if etf_df.empty:
                _reset_progress()
                raise HTTPException(status_code=500, detail="无法获取ETF数据池")
            codes = etf_df["code"].tolist()
            # 构建ETF元数据（包含行业信息）
            for _, row in etf_df.iterrows():
                etf_meta[row["code"]] = {
                    "code": row["code"],
                    "name": row.get("name", ""),
                    "industry": row.get("industry", ""),
                    "sub_industry": row.get("sub_industry", ""),
                }
            logger.info(f"Stock pool: using {len(codes)} ETFs from ETF pool")

        # 临时修改配置（避免并发问题）
        original_min_repeat = _stock_pool.config.stock_min_repeat
        _stock_pool.config.stock_min_repeat = min_repeat
        total_etfs = len(codes)

        # 设置进度回调
        def progress_callback(task, current, total, message):
            _update_progress(task, current, total, message)

        _stock_pool._progress_callback = progress_callback

        _update_progress("stock_fetch", 0, total_etfs,
                       f"正在从{total_etfs}只ETF中筛选个股（预计1-2分钟）...")

        try:
            df = await asyncio.wait_for(asyncio.to_thread(_stock_pool.extract_stocks_from_etfs, etf_codes=codes, etf_meta=etf_meta, force_refresh=force_refresh), timeout=180)
        except asyncio.TimeoutError:
            logger.warning('Stock pool extraction timed out, using cache')
            df = pd.DataFrame()
        except Exception as extract_err:
            logger.warning(f'Stock pool extraction failed: {extract_err}')
            df = pd.DataFrame()

        _stock_pool._progress_callback = None
        _reset_progress()
        _stock_pool.config.stock_min_repeat = original_min_repeat

        items = _safe_serialize(df)
        if not items:
            latest_cache = _load_latest_daily_parquet('stock_pool')
            if latest_cache is not None:
                logger.warning('Stock pool: using latest daily cache after failed extraction')
                # 回落缓存按本次请求的 min_repeat 重新过滤(缓存保存时的阈值可能不同)
                if min_repeat > 1 and not latest_cache.empty and 'repeat_count' in latest_cache.columns:
                    dropped = len(latest_cache)
                    latest_cache = latest_cache[latest_cache['repeat_count'] >= min_repeat]
                    logger.info(f'Stock pool: fallback cache re-filtered by min_repeat={min_repeat}, dropped {dropped - len(latest_cache)}/{dropped} stocks')
                items = _safe_serialize(latest_cache)

        return {
            "items": items,
            "total": len(items),
            "etf_count": len(codes),
            "generated_at": datetime.now().isoformat(),
        }
    except HTTPException:
        _stock_pool.config.stock_min_repeat = original_min_repeat
        _reset_progress()
        raise
    except Exception as e:
        _stock_pool.config.stock_min_repeat = original_min_repeat
        _reset_progress()
        logger.error(f"Stock pool refresh failed, falling back to cache: {e}")
        items = []
        try:
            items = _safe_serialize(_stock_pool.extract_stocks_from_etfs(etf_codes=codes, etf_meta=etf_meta, force_refresh=False))
        except Exception as fallback_err:
            logger.warning(f"Stock pool cache fallback failed: {fallback_err}")
        if not items:
            latest_cache = _load_latest_daily_parquet('stock_pool')
            if latest_cache is not None:
                items = _safe_serialize(latest_cache)
        return {
            "items": items,
            "total": len(items),
            "etf_count": len(codes),
            "generated_at": datetime.now().isoformat(),
            "warning": str(e),
        }


def _safe_serialize(df) -> list:
    """安全序列化DataFrame为JSON"""
    import math
    import numpy as np
    items = df.to_dict(orient="records") if not df.empty else []
    for item in items:
        for k, v in item.items():
            # 处理浮点数 NaN/Inf
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                item[k] = None
            # 处理 numpy 标量类型
            elif isinstance(v, (np.integer, np.floating, np.bool_)):
                try:
                    converted = v.item()
                    if isinstance(converted, float) and (math.isnan(converted) or math.isinf(converted)):
                        item[k] = None
                    else:
                        item[k] = converted
                except (ValueError, TypeError):
                    item[k] = str(v)
            # 处理 numpy 数组
            elif isinstance(v, np.ndarray):
                item[k] = v.tolist()
    return items


@router.get("/export/etf", summary="导出 ETF 数据池 Excel")
async def export_etf_pool(n: int = Query(100, ge=1, le=500)):
    """导出 ETF 数据池 Excel"""
    try:
        df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n)
        date_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"{date_str}ETF.xlsx"
        result = _exporter.export_etf_pool(df, filename)
        if result is None:
            raise HTTPException(status_code=500, detail="Export failed")
        return {"file_path": str(result), "filename": filename}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"ETF export endpoint failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/stock", summary="导出个股数据池 Excel")
async def export_stock_pool(
    etf_codes: Optional[str] = Query(None, description="ETF代码列表(逗号分隔)"),
    n: int = Query(100, ge=1, le=500, description="从ETF数据池取前N只ETF"),
):
    """导出个股数据池 Excel"""
    try:
        if etf_codes:
            codes = [c.strip() for c in etf_codes.split(",") if c.strip()]
        else:
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n)
            codes = etf_df["code"].tolist() if not etf_df.empty else []
        df = await asyncio.to_thread(_stock_pool.extract_stocks_from_etfs, etf_codes=codes)
        date_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"{date_str}Stocks.xlsx"
        result = _exporter.export_stock_pool(df, filename)
        if result is None:
            raise HTTPException(status_code=500, detail="Export failed")
        return {"file_path": str(result), "filename": filename}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Stock export endpoint failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/download/{filename}", summary="下载导出的 Excel 文件")
async def download_export(filename: str):
    """下载导出的 Excel 文件"""
    filepath = _config.export_dir / filename
    if not filepath.exists():
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(filepath, filename=filename)
