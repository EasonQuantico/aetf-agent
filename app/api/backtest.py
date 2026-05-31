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

        # 尝试获取ETF历史数据，失败则尝试个股
        hist_df = await asyncio.to_thread(
            provider.get_etf_hist, code, start_date=start_date, end_date=end_date
        )
        if hist_df.empty:
            hist_df = await asyncio.to_thread(
                provider.get_stock_hist, code, start_date=start_date, end_date=end_date
            )
        if hist_df.empty:
            raise HTTPException(status_code=404, detail=f"{code} 历史数据为空")

        # 生成均线交叉信号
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
    initial_capital: Optional[float] = Query(None, description="Initial capital"),
):
    """多策略对比: MACD vs Bollinger vs Hold + 沪深300基准"""
    from core.backtest.compare import StrategyComparator
    from core.data.astock.provider import get_data_provider

    provider = get_data_provider()
    comparator = StrategyComparator()

    try:
        # 获取历史数据（先尝试ETF，再尝试个股）
        hist = await asyncio.to_thread(provider.get_etf_hist, code)
        if hist is None or hist.empty:
            hist = await asyncio.to_thread(provider.get_stock_hist, code)
        if hist is None or hist.empty:
            raise HTTPException(404, f"No historical data for {code}")

        # 按日期过滤
        import pandas as pd
        hist["date"] = pd.to_datetime(hist["date"])
        if start_date:
            hist = hist[hist["date"] >= start_date]
        if end_date:
            hist = hist[hist["date"] <= end_date]
        hist = hist.sort_values("date").reset_index(drop=True)

        if len(hist) < 30:
            raise HTTPException(400, "Insufficient data (need >= 30 days)")

        # 运行策略对比
        result = await asyncio.to_thread(
            comparator.compare, code=code, hist_df=hist, initial_capital=initial_capital
        )

        # 获取沪深300基准数据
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
                csi300 = csi300.sort_values("date").reset_index(drop=True)
                # 计算归一化收益曲线
                if "close" in csi300.columns:
                    first_close = float(csi300["close"].iloc[0])
                    if first_close > 0:
                        csi300_curve = (csi300["close"].astype(float) / first_close).tolist()
        except Exception as e:
            logger.warning(f"沪深300数据获取失败: {e}")

        # 序列化结果
        summary = result["summary"]
        curves = result["curves"]

        # 添加交易详情
        trades_detail = {}
        for strategy_name, strategy_result in result.get("results", {}).items():
            trades = strategy_result.get("trades", [])
            trades_list = []
            for t in trades[:20]:  # 最多返回20笔交易
                # Trade对象有属性: code, direction, price, quantity, commission, timestamp
                trades_list.append({
                    "date": str(getattr(t, "timestamp", "")),
                    "type": getattr(t, "direction", ""),
                    "price": round(float(getattr(t, "price", 0)), 4),
                    "shares": int(getattr(t, "quantity", 0)),
                    "amount": round(float(getattr(t, "price", 0) * getattr(t, "quantity", 0)), 2),
                })
            trades_detail[strategy_name] = {
                "total_trades": len(trades),
                "trades": trades_list,
            }

        return {
            "code": code,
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
