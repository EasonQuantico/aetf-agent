"""Data pool API endpoints.

/api/pool/etf       - Get ETF data pool
/api/pool/stock     - Get stock data pool
/api/pool/progress  - Get current fetch progress
/api/pool/export    - Export pool data to Excel
"""

from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import FileResponse
from typing import Optional, List
import os
import asyncio
import threading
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
_rate_limiter = RateLimiter(calls_per_second=1.5, burst_size=3)  # 降低频率防止被封
_etf_pool = ETFPool(_config, _rate_limiter)
_stock_pool = StockPool(_config, _rate_limiter)
_exporter = ExcelExporter(_config)

# 进度追踪
_progress = {
    "task": "",           # 当前任务: etf_fetch / stock_fetch / idle
    "current": 0,         # 当前完成数
    "total": 0,           # 总数
    "message": "",        # 进度消息
    "is_running": False,  # 是否正在运行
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


def _get_progress():
    """获取当前进度"""
    with _progress_lock:
        return dict(_progress)


@router.get("/progress", summary="获取数据获取进度")
async def get_progress():
    """获取当前数据获取任务的进度"""
    return _get_progress()


@router.get("/etf", summary="获取 ETF 数据池")
async def get_etf_pool(
    n: int = Query(100, ge=1, le=500),
    force_refresh: bool = Query(False, description="强制刷新，清除缓存重新获取"),
):
    """获取 ETF 数据池"""
    try:
        _update_progress("etf_fetch", 0, n, "正在获取ETF数据...")

        def fetch_with_progress():
            _update_progress("etf_fetch", 0, n, "正在从数据源获取ETF列表...")
            df = _etf_pool.fetch_top_etfs(n=n, force_refresh=force_refresh)
            _update_progress("etf_fetch", len(df), n, f"已获取 {len(df)} 只ETF")
            return df

        df = await asyncio.to_thread(fetch_with_progress)
        _reset_progress()

        if len(df) > n:
            df = df.head(n)
        items = df.to_dict(orient="records")
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None
                elif hasattr(v, 'item'):
                    item[k] = v.item() if not math.isnan(v.item()) else None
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
    try:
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
            logger.info(f"Stock pool: using {len(codes)} ETFs from ETF pool")

        _stock_pool.config.stock_min_repeat = min_repeat
        total_etfs = len(codes)

        # 带进度的个股数据池构建
        def fetch_with_progress():
            _update_progress("stock_holdings", 0, total_etfs, f"正在获取 {total_etfs} 只ETF的持仓数据...")

            # 使用带回调的版本
            all_holdings = []
            for i, etf_code in enumerate(codes):
                _update_progress("stock_holdings", i + 1, total_etfs,
                               f"正在获取ETF持仓: {i+1}/{total_etfs} ({etf_code})")
                try:
                    from core.data.astock.provider import get_data_provider
                    provider = get_data_provider()
                    holdings = provider.get_etf_holdings(etf_code)
                    if holdings is not None and not holdings.empty:
                        holdings["etf_code"] = etf_code
                        all_holdings.append(holdings)
                except Exception as e:
                    logger.debug(f"获取ETF {etf_code} 持仓失败: {e}")

            if not all_holdings:
                _reset_progress()
                return __import__('pandas').DataFrame()

            import pandas as pd
            df = pd.concat(all_holdings, ignore_index=True)

            # 统计个股出现次数
            stock_counts = df.groupby("stock_code").agg(
                stock_name=("stock_name", "first"),
                count=("stock_code", "size"),
                etf_list=("etf_code", lambda x: ",".join(sorted(set(x)))),
            ).reset_index()

            if "weight" in df.columns:
                weight_sums = df.groupby("stock_code")["weight"].sum().reset_index()
                weight_sums.columns = ["stock_code", "weight_sum"]
                stock_counts = stock_counts.merge(weight_sums, on="stock_code", how="left")

            # 过滤
            stock_counts = stock_counts[stock_counts["count"] >= _stock_pool.config.stock_min_repeat]

            if stock_counts.empty:
                _reset_progress()
                return pd.DataFrame()

            # 添加市场分类
            stock_counts["market"] = stock_counts["stock_code"].apply(_stock_pool._classify_stock_market)
            stock_counts["is_science_board"] = stock_counts["stock_code"].apply(lambda x: str(x).startswith("688"))

            # 获取行情数据
            total_stocks = len(stock_counts)
            _update_progress("stock_quotes", 0, total_stocks, f"正在获取 {total_stocks} 只个股行情...")

            stock_counts = _stock_pool._fetch_stock_quotes_with_progress(stock_counts, provider, _update_progress)

            stock_counts["fetch_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            stock_counts = stock_counts.rename(columns={
                "stock_code": "code",
                "stock_name": "name",
                "count": "repeat_count",
                "amount": "volume_amount",
            })

            _update_progress("stock_done", total_stocks, total_stocks,
                           f"完成: 共 {total_stocks} 只个股")
            return stock_counts

        df = await asyncio.to_thread(fetch_with_progress)
        _reset_progress()

        items = df.to_dict(orient="records") if not df.empty else []
        import math
        for item in items:
            for k, v in item.items():
                if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                    item[k] = None
                elif hasattr(v, 'item'):
                    item[k] = v.item() if not math.isnan(v.item()) else None
        return {
            "items": items,
            "total": len(items),
            "etf_count": len(codes),
            "generated_at": datetime.now().isoformat(),
        }
    except HTTPException:
        _reset_progress()
        raise
    except Exception as e:
        _reset_progress()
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
