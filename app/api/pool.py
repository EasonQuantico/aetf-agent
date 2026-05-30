"""Data pool API endpoints.

/api/pool/etf     - Get ETF data pool
/api/pool/stock   - Get stock data pool
/api/pool/export  - Export pool data to Excel
"""

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import FileResponse
from typing import Optional, List
import os
import asyncio
from datetime import datetime
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.pool.etf_pool import ETFPool
from core.data.pool.stock_pool import StockPool
from core.data.pool.exporter import ExcelExporter

router = APIRouter(prefix="/pool", tags=["数据池"])

# Shared instances
_config = PoolConfig()
_rate_limiter = RateLimiter(calls_per_second=2.0, burst_size=5)
_etf_pool = ETFPool(_config, _rate_limiter)
_stock_pool = StockPool(_config, _rate_limiter)
_exporter = ExcelExporter(_config)


@router.get("/etf", summary="获取 ETF 数据池")
async def get_etf_pool(
    n: int = Query(100, ge=1, le=500),
    force_refresh: bool = Query(False, description="强制刷新，清除缓存重新获取"),
):
    """获取 ETF 数据池"""
    try:
        # Run synchronous pool fetch in thread pool to avoid blocking event loop
        df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=force_refresh)
        # Ensure we return at most n items (cache may hold more)
        if len(df) > n:
            df = df.head(n)
        items = df.to_dict(orient="records")
        # Convert NaN/inf to None for JSON serialization
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None
                elif hasattr(v, 'item'):  # numpy scalar
                    item[k] = v.item() if not math.isnan(v.item()) else None
        return {
            "items": items,
            "total": len(items),
            "generated_at": datetime.now().isoformat(),
        }
    except Exception as e:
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
    try:
        if etf_codes:
            codes = [c.strip() for c in etf_codes.split(",") if c.strip()]
        else:
            # 从ETF数据池获取前N只ETF的代码
            etf_df = await asyncio.to_thread(_etf_pool.fetch_top_etfs, n=n, force_refresh=force_refresh)
            if etf_df.empty:
                raise HTTPException(status_code=500, detail="无法获取ETF数据池")
            codes = etf_df["code"].tolist()
            logger.info(f"Stock pool: using {len(codes)} ETFs from ETF pool")
        # Override config stock_min_repeat with the request parameter
        _stock_pool.config.stock_min_repeat = min_repeat
        # Run synchronous stock pool in thread pool to avoid blocking event loop
        df = await asyncio.to_thread(
            _stock_pool.extract_stocks_from_etfs, etf_codes=codes, force_refresh=force_refresh
        )
        items = df.to_dict(orient="records")
        # Convert NaN/inf to None for JSON serialization
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None
                elif hasattr(v, 'item'):  # numpy scalar
                    item[k] = v.item() if not math.isnan(v.item()) else None
        return {
            "items": items,
            "total": len(items),
            "etf_count": len(codes),
            "generated_at": datetime.now().isoformat(),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Stock pool endpoint failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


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
