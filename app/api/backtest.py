"""回测接口

/backtest - 策略回测
"""

from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.backtest.engine.runner import BacktestEngine
from core.backtest.reports.generator import BacktestReportGenerator

router = APIRouter(prefix="/backtest", tags=["回测"])


@router.post("/single", summary="单只ETF回测")
async def backtest_single(
    code: str = Query(..., description="ETF代码"),
    initial_capital: Optional[float] = Query(None, description="初始资金"),
    start_date: Optional[str] = Query(None, description="起始日期 YYYYMMDD"),
    end_date: Optional[str] = Query(None, description="结束日期 YYYYMMDD"),
    format: str = Query("summary", description="输出格式 summary/markdown"),
):
    """单只 ETF 回测

    基于简单均线策略进行回测验证
    """
    try:
        engine = BacktestEngine()

        # 获取历史数据并生成简单信号
        from core.data.astock.provider import get_data_provider
        provider = get_data_provider()

        hist_df = provider.get_etf_hist(
            code, start_date=start_date, end_date=end_date
        )
        if hist_df.empty:
            raise HTTPException(status_code=404, detail=f"ETF {code} 历史数据为空")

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

        # MA5 上穿 MA20 → buy，下穿 → sell
        for i in range(1, len(signals)):
            if pd.notna(ma5.iloc[i]) and pd.notna(ma20.iloc[i]):
                if ma5.iloc[i] > ma20.iloc[i] and ma5.iloc[i-1] <= ma20.iloc[i-1]:
                    signals.iloc[i, signals.columns.get_loc("signal")] = "buy"
                elif ma5.iloc[i] < ma20.iloc[i] and ma5.iloc[i-1] >= ma20.iloc[i-1]:
                    signals.iloc[i, signals.columns.get_loc("signal")] = "sell"

        # 过滤掉前 20 天无信号的数据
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


@router.post("/compare", summary="多策略对比")
async def backtest_compare(
    code: str = Query(..., description="ETF/stock code"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    initial_capital: Optional[float] = Query(None, description="Initial capital"),
):
    """Multi-strategy comparison: MACD vs Bollinger vs Hold."""
    from core.backtest.compare import StrategyComparator
    from core.data.astock.provider import get_data_provider

    provider = get_data_provider()
    comparator = StrategyComparator()

    try:
        # Get historical data
        hist = provider.get_etf_hist(code)
        if hist is None or hist.empty:
            raise HTTPException(404, f"No historical data for {code}")

        # Filter by date range
        import pandas as pd
        hist["date"] = pd.to_datetime(hist["date"])
        if start_date:
            hist = hist[hist["date"] >= start_date]
        if end_date:
            hist = hist[hist["date"] <= end_date]
        hist = hist.sort_values("date").reset_index(drop=True)

        if len(hist) < 30:
            raise HTTPException(400, "Insufficient data (need >= 30 days)")

        # Run comparison
        result = comparator.compare(
            code=code,
            hist_df=hist,
            initial_capital=initial_capital,
        )

        # Serialize for JSON
        summary = result["summary"]
        curves = result["curves"]

        return {
            "code": code,
            "start_date": str(hist["date"].iloc[0].date()),
            "end_date": str(hist["date"].iloc[-1].date()),
            "data_points": len(hist),
            "strategies": summary,
            "curves": curves,
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
