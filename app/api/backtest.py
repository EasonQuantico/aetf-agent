"""回测接口

/backtest - 策略回测
"""

import asyncio
from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.backtest.engine.runner import BacktestEngine
from core.backtest.reports.generator import BacktestReportGenerator

router = APIRouter(prefix="/backtest", tags=["回测"])


@router.post("/single", summary="单只ETF/个股回测")
async def backtest_single(
    code: str = Query(..., description="ETF/股票代码"),
    initial_capital: Optional[float] = Query(None, description="初始资金"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYYMMDD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYYMMDD"),
    format: str = Query("summary", description="输出格式 summary/markdown"),
):
    """单只 ETF/个股 回测，基于简单均线策略"""
    try:
        engine = BacktestEngine()
        from core.data.astock.provider import get_data_provider
        provider = get_data_provider()

        hist_df = await asyncio.to_thread(
            provider.get_etf_hist, code, start_date=start_date, end_date=end_date
        )
        if hist_df.empty:
            hist_df = await asyncio.to_thread(
                provider.get_stock_hist, code, start_date=start_date, end_date=end_date
            )
        if hist_df.empty:
            raise HTTPException(status_code=404, detail=f"{code} 历史数据为空")

        import pandas as pd
        close = hist_df["close"].astype(float)
        ma5 = close.rolling(5).mean()
        ma20 = close.rolling(20).mean()

        signals = pd.DataFrame({
            "date": hist_df["date"],
            "price": close,
            "close": close,
            "signal": "hold",
        })

        for i in range(1, len(signals)):
            if pd.notna(ma5.iloc[i]) and pd.notna(ma20.iloc[i]):
                if ma5.iloc[i] > ma20.iloc[i] and ma5.iloc[i-1] <= ma20.iloc[i-1]:
                    signals.iloc[i, signals.columns.get_loc("signal")] = "buy"
                elif ma5.iloc[i] < ma20.iloc[i] and ma5.iloc[i-1] >= ma20.iloc[i-1]:
                    signals.iloc[i, signals.columns.get_loc("signal")] = "sell"

        signals = signals.iloc[20:]

        result = engine.run_single(
            code=code,
            signals=signals,
            initial_capital=initial_capital,
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        if format == "markdown":
            report = BacktestReportGenerator.generate_markdown_report(result, f"回测报告 - {code}")
            return {"format": "markdown", "report": report}
        else:
            summary = BacktestReportGenerator.generate_summary(result)
            return summary

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"回测失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/compare", summary="多策略对比")
async def backtest_compare(
    code: str = Query(..., description="ETF/stock code"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    initial_capital: float = Query(1000000, description="Initial capital"),
    reserve_cash_ratio: float = Query(0.10, description="Reserve cash ratio 0-0.95"),
    buy_allocation_ratio: float = Query(1.0, description="Grid strategy: single buy allocation ratio 0.01-1.0"),
    macd_fast: int = Query(10, description="MACD fast EMA period"),
    macd_slow: int = Query(20, description="MACD slow EMA period"),
    macd_signal: int = Query(8, description="MACD signal EMA period"),
    boll_window: int = Query(20, description="Bollinger middle band period (10-50)"),
    boll_std: float = Query(2.0, description="Bollinger std multiplier (1-3)"),
    grid_min_change_pct: float = Query(0.0, description="Grid min price change threshold 0-0.20"),
):
    """多策略对比: MACD vs Bollinger vs Grid vs Hold + 沪深300基准"""
    from core.backtest.compare import StrategyComparator
    from core.data.astock.provider import get_data_provider

    provider = get_data_provider()
    comparator = StrategyComparator()

    try:
        hist = await asyncio.to_thread(provider.get_etf_hist, code)
        if hist is None or hist.empty:
            hist = await asyncio.to_thread(provider.get_stock_hist, code)
        if hist is None or hist.empty:
            raise HTTPException(404, f"No historical data for {code}")

        import pandas as pd
        hist["date"] = pd.to_datetime(hist["date"])
        if start_date:
            hist = hist[hist["date"] >= start_date]
        if end_date:
            hist = hist[hist["date"] <= end_date]
        hist = hist.sort_values("date").reset_index(drop=True)

        if not start_date or not end_date:
            default_start = hist["date"].iloc[-1] - pd.Timedelta(days=365)
            hist = hist[hist["date"] >= default_start].reset_index(drop=True)
        if len(hist) < 30:
            raise HTTPException(400, "Insufficient data (need >= 30 days)")

        result = await asyncio.to_thread(
            comparator.compare,
            code=code,
            hist_df=hist,
            initial_capital=initial_capital,
            reserve_cash_ratio=reserve_cash_ratio,
            buy_allocation_ratio=buy_allocation_ratio,
            macd_fast=macd_fast,
            macd_slow=macd_slow,
            macd_signal=macd_signal,
            boll_window=boll_window,
            boll_std=boll_std,
            grid_min_change_pct=grid_min_change_pct,
        )

        csi300_curve = []
        try:
            csi300 = await asyncio.to_thread(
                provider.get_index_hist,
                symbol="000300",
                start_date=hist["date"].iloc[0].strftime("%Y%m%d"),
                end_date=hist["date"].iloc[-1].strftime("%Y%m%d"),
            )
            if csi300 is not None and not csi300.empty:
                csi300["date"] = pd.to_datetime(csi300["date"])
                hist_dates = set(hist["date"].dt.date)
                csi300 = csi300[csi300["date"].dt.date.isin(hist_dates)].copy()
                csi300 = csi300.sort_values("date").reset_index(drop=True)
                if "close" in csi300.columns and not csi300.empty:
                    first_close = float(csi300["close"].iloc[0])
                    if first_close > 0:
                        normalized = (csi300["close"].astype(float) / first_close).tolist()
                        csi300_curve = [[csi300["date"].iloc[i].isoformat(), normalized[i]] for i in range(len(normalized))]

        except Exception as e:
            logger.warning(f"沪深300数据获取失败: {e}")

        code_name = ""
        try:
            code_str = str(code).strip()
            if code_str.isdigit() and len(code_str) == 6:
                if code_str.startswith(("5", "6")):
                    etf_df = provider.get_etf_spot()
                    if etf_df is not None and not etf_df.empty and "code" in etf_df.columns:
                        match = etf_df[etf_df["code"] == code_str]
                        if not match.empty:
                            code_name = str(match.iloc[0].get("name", ""))
                if not code_name:
                    quote = await asyncio.to_thread(provider.get_stock_quote, code_str)
                    if isinstance(quote, dict):
                        code_name = str(quote.get("name", ""))
        except Exception:
            code_name = ""

        summary = result["summary"]
        curves = result["curves"]

        trades_detail = {}
        for strategy_name, strategy_result in result.get("results", {}).items():
            trades = strategy_result.get("trades", [])
            trades_list = []
            for t in trades:
                trades_list.append({
                    "date": str(getattr(t, "timestamp", "")),
                    "type": getattr(t, "direction", ""),
                    "price": round(float(getattr(t, "price", 0)), 4),
                    "shares": int(getattr(t, "quantity", 0)),
                    "amount": round(float(getattr(t, "price", 0) * getattr(t, "quantity", 0)), 2),
                    "commission": round(float(getattr(t, "commission", 0)), 2),
                    "transfer_fee": round(float(getattr(t, "transfer_fee", 0)), 2),
                    "slippage": round(float(getattr(t, "slippage", 0)), 2),
                })
            trades_detail[strategy_name] = {
                "total_trades": len(trades),
                "trades": trades_list,
            }

        return {
            "code": code,
            "code_name": code_name,
            "start_date": str(hist["date"].iloc[0].date()),
            "end_date": str(hist["date"].iloc[-1].date()),
            "data_points": len(hist),
            "strategies": summary,
            "curves": curves,
            "csi300_curve": csi300_curve,
            "trades_detail": trades_detail,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Backtest compare error: {e}")
        raise HTTPException(500, str(e))


@router.post("/portfolio", summary="组合回测")
async def backtest_portfolio(
    codes: list[str] = Query(..., description="ETF代码列表"),
    initial_capital: Optional[float] = Query(None, description="初始资金"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYYMMDD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYYMMDD"),
):
    """组合回测"""
    try:
        engine = BacktestEngine()
        result = engine.run_portfolio(
            codes=codes,
            start_date=start_date,
            end_date=end_date,
            initial_capital=initial_capital,
        )

        if "error" in result:
            raise HTTPException(status_code=400, detail=result["error"])

        return BacktestReportGenerator.generate_summary(result)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"组合回测失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
