"""Agent 分析接口

/agent/run - 运行 Agent 分析
/agent/stock - 个股深度分析
"""

import asyncio
from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from loguru import logger

from core.data.schema import ETFState
from core.data.astock.provider import get_data_provider
from core.data.preprocess.transformer import get_preprocessor
from core.workflows.graph import get_workflow
from core.explain.enhancer import BuffettSkillEnhancer, MungerSkillEnhancer

router = APIRouter(prefix="/agent", tags=["Agent分析"])


def _get_industry_by_code(code: str) -> str:
    """根据股票代码推断行业（简单映射）"""
    code = str(code).strip().zfill(6)
    # 常见行业代码映射
    industry_map = {
        # 银行
        "601398": "银行", "601939": "银行", "601288": "银行", "601328": "银行",
        "600036": "银行", "600016": "银行", "600000": "银行", "000001": "银行",
        "002142": "银行", "601166": "银行", "601818": "银行", "601988": "银行",
        # 白酒/食品
        "600519": "白酒", "000858": "白酒", "000568": "白酒", "600809": "白酒",
        "002304": "白酒", "603369": "白酒", "000799": "白酒",
        # 新能源
        "300750": "新能源", "002594": "新能源", "601012": "新能源", "600438": "新能源",
        # 医药
        "600276": "医药", "000538": "医药", "300015": "医药", "300122": "医药",
        # 保险
        "601318": "保险", "601628": "保险", "601601": "保险",
        # 券商
        "601211": "券商", "600030": "券商", "601688": "券商", "000776": "券商",
        # 地产
        "000002": "房地产", "001979": "房地产", "600048": "房地产",
        # 石油石化
        "601857": "石油石化", "600028": "石油石化",
        # 科技/半导体
        "002415": "科技", "603986": "半导体", "688981": "半导体",
        # 汽车
        "600104": "汽车", "000625": "汽车", "601238": "汽车",
        # 家电
        "000651": "家电", "000333": "家电", "600690": "家电",
    }
    return industry_map.get(code, "")


@router.post("/run", summary="运行Agent分析")
async def run_analysis(
    code: str = Query(..., description="ETF代码"),
    enrich: bool = Query(True, description="是否运行解释增强"),
):
    """运行完整 Agent 分析流程"""
    try:
        provider = get_data_provider()
        preprocessor = get_preprocessor()
        workflow = get_workflow()

        spot_df = provider.get_etf_spot()
        row = spot_df[spot_df["code"] == code]
        if row.empty:
            raise HTTPException(status_code=404, detail=f"ETF {code} 不存在")

        row_data = row.iloc[0]
        name = str(row_data.get("name", ""))

        state = preprocessor.build_etf_state_from_spot(code, name, row_data)
        state = preprocessor.enrich_etf_state(state)
        state = await workflow.run(state)

        result = {"etf_state": state.model_dump(), "enhancement": {}}

        if enrich:
            try:
                buffett_enhancer = BuffettSkillEnhancer()
                munger_enhancer = MungerSkillEnhancer()
                enhancement = {}
                enhancement["buffett"] = await buffett_enhancer.enhance(state)
                enhancement["munger"] = await munger_enhancer.enhance(state)
                result["enhancement"] = enhancement
            except Exception as e:
                logger.warning(f"解释增强失败: {e}")

        return result

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Agent 分析失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/batch", summary="批量Agent分析")
async def batch_analysis(
    codes: list[str] = Query(..., description="ETF代码列表"),
    enrich: bool = Query(False, description="是否运行解释增强（批量建议关闭）"),
):
    """批量运行 Agent 分析"""
    results = []
    workflow = get_workflow()
    provider = get_data_provider()
    preprocessor = get_preprocessor()

    spot_df = provider.get_etf_spot()

    for code in codes:
        try:
            row = spot_df[spot_df["code"] == code]
            if row.empty:
                results.append({"code": code, "error": "ETF 不存在"})
                continue

            row_data = row.iloc[0]
            name = str(row_data.get("name", ""))

            state = preprocessor.build_etf_state_from_spot(code, name, row_data)
            state = preprocessor.enrich_etf_state(state)
            state = await workflow.run(state)

            results.append({
                "code": code,
                "name": name,
                "score": state.score.model_dump(),
                "recommendation": state.score.recommendation.value if state.score.recommendation else None,
            })
        except Exception as e:
            results.append({"code": code, "error": str(e)})

    return {"total": len(results), "results": results}


def _fetch_tencent_kline(code: str):
    """从腾讯API获取K线数据（备用来源）"""
    import requests
    import pandas as pd

    code = str(code).strip().zfill(6)
    # 判断市场前缀
    if code.startswith(('6', '5')):
        symbol = f"sh{code}"
    else:
        symbol = f"sz{code}"

    url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param={symbol},day,2025-01-01,2026-12-31,250,qfq"
    r = requests.get(url, timeout=15)
    data = r.json()

    if 'data' not in data or symbol not in data['data']:
        return pd.DataFrame()

    kline = data['data'][symbol].get('day', []) or data['data'][symbol].get('qfqday', [])
    if not kline:
        return pd.DataFrame()

    # 格式: [date, open, close, high, low, volume] (可能有额外列)
    # 只取前6列
    kline_clean = [row[:6] for row in kline if len(row) >= 6]
    df = pd.DataFrame(kline_clean, columns=['date', 'open', 'close', 'high', 'low', 'volume'])
    for col in ['open', 'close', 'high', 'low', 'volume']:
        df[col] = pd.to_numeric(df[col], errors='coerce')

    return df


def _calculate_technical_indicators(hist_df) -> dict:
    """从历史数据计算技术指标"""
    import pandas as pd
    import numpy as np

    if hist_df is None or hist_df.empty or len(hist_df) < 20:
        return {}

    close = hist_df["close"].astype(float)
    high = hist_df["high"].astype(float) if "high" in hist_df.columns else close
    low = hist_df["low"].astype(float) if "low" in hist_df.columns else close

    result = {}

    # MA均线
    result["ma5"] = round(float(close.rolling(5).mean().iloc[-1]), 4) if len(close) >= 5 else None
    result["ma10"] = round(float(close.rolling(10).mean().iloc[-1]), 4) if len(close) >= 10 else None
    result["ma20"] = round(float(close.rolling(20).mean().iloc[-1]), 4) if len(close) >= 20 else None
    result["ma60"] = round(float(close.rolling(60).mean().iloc[-1]), 4) if len(close) >= 60 else None

    # RSI(14)
    if len(close) >= 15:
        delta = close.diff()
        gain = delta.where(delta > 0, 0).rolling(14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(14).mean()
        rs = gain / loss.replace(0, np.nan)
        rsi = 100 - (100 / (1 + rs))
        result["rsi_14"] = round(float(rsi.iloc[-1]), 2) if not pd.isna(rsi.iloc[-1]) else None

    # MACD
    if len(close) >= 26:
        ema12 = close.ewm(span=12).mean()
        ema26 = close.ewm(span=26).mean()
        dif = ema12 - ema26
        dea = dif.ewm(span=9).mean()
        macd_hist = (dif - dea) * 2
        result["macd_hist"] = round(float(macd_hist.iloc[-1]), 4)
        if dif.iloc[-1] > dea.iloc[-1] and dif.iloc[-2] <= dea.iloc[-2]:
            result["macd"] = "bullish"
        elif dif.iloc[-1] < dea.iloc[-1] and dif.iloc[-2] >= dea.iloc[-2]:
            result["macd"] = "bearish"
        else:
            result["macd"] = "neutral"

    # 布林带
    if len(close) >= 20:
        ma20 = close.rolling(20).mean()
        std20 = close.rolling(20).std()
        result["boll_upper"] = round(float(ma20.iloc[-1] + 2 * std20.iloc[-1]), 4)
        result["boll_lower"] = round(float(ma20.iloc[-1] - 2 * std20.iloc[-1]), 4)

    # ATR(14)
    if len(close) >= 15 and "high" in hist_df.columns and "low" in hist_df.columns:
        tr = pd.concat([
            high - low,
            (high - close.shift()).abs(),
            (low - close.shift()).abs()
        ], axis=1).max(axis=1)
        result["atr"] = round(float(tr.rolling(14).mean().iloc[-1]), 4)

    return result


def _calculate_risk_metrics(hist_df, quote: dict) -> dict:
    """从历史数据计算风险指标"""
    import pandas as pd
    import numpy as np

    if hist_df is None or hist_df.empty or len(hist_df) < 20:
        return {}

    close = hist_df["close"].astype(float)
    returns = close.pct_change().dropna()

    result = {}

    # 波动率
    if len(returns) >= 30:
        result["volatility_30d"] = round(float(returns.tail(30).std() * np.sqrt(252) * 100), 4)
    if len(returns) >= 60:
        result["volatility_60d"] = round(float(returns.tail(60).std() * np.sqrt(252) * 100), 4)

    # 最大回撤
    if len(close) >= 60:
        cummax = close.cummax()
        drawdown = (close - cummax) / cummax
        result["max_drawdown_1y"] = round(float(drawdown.min() * 100), 4)

    # 流动性评分（基于换手率）
    turnover = quote.get("turn_over_rate") or quote.get("turnover_rate")
    if turnover is not None:
        turnover = float(turnover)
        if turnover > 5:
            result["liquidity_score"] = 5.0
        elif turnover > 2:
            result["liquidity_score"] = 4.0
        elif turnover > 1:
            result["liquidity_score"] = 3.0
        elif turnover > 0.5:
            result["liquidity_score"] = 2.0
        else:
            result["liquidity_score"] = 1.0

    # VaR(95%)
    if len(returns) >= 30:
        result["var_95"] = round(float(np.percentile(returns.tail(30), 5) * 100), 4)

    return result


@router.post("/stock", summary="个股深度分析")
async def analyze_stock(
    code: str = Query(..., description="Stock code (e.g., 600519)"),
):
    """Deep analysis of individual stock using Buffett + Munger agents."""
    try:
        from core.data.schema import (
            BasicInfo, MarketData, ValuationData,
            CapitalFlow, TechnicalIndicators, RiskMetrics
        )
        from core.agents.hybrid.buffett_agent import BuffettAgent
        from core.agents.hybrid.munger_agent import MungerAgent
        import pandas as pd

        provider = get_data_provider()

        # 1. 获取实时行情
        quote = await asyncio.to_thread(provider.get_stock_quote, code)
        if not quote:
            raise HTTPException(404, f"Stock {code} not found")

        # 1.5 获取行业信息（多源尝试）
        industry = quote.get("industry", "")
        if not industry:
            # 尝试从akshare获取
            try:
                import akshare as ak
                info = await asyncio.to_thread(
                    provider._call_with_timeout,
                    ak.stock_individual_info_em, symbol=code, _timeout=10
                )
                if info is not None and not info.empty:
                    for _, row in info.iterrows():
                        key = str(row.iloc[0]).strip()
                        if "行业" in key:
                            industry = str(row.iloc[1])
                            break
            except Exception:
                pass

            # 如果还是没有，使用行业代码映射
            if not industry:
                industry = _get_industry_by_code(code)

        quote["industry"] = industry

        # 2. 获取历史K线（用于计算技术指标和风险指标）
        hist_df = None
        try:
            hist_df = await asyncio.to_thread(
                provider.get_stock_hist, code,
                start_date=(pd.Timestamp.now() - pd.Timedelta(days=365)).strftime("%Y%m%d"),
                end_date=pd.Timestamp.now().strftime("%Y%m%d")
            )
        except Exception as e:
            logger.warning(f"akshare历史K线失败: {e}")

        # 如果akshare失败，尝试腾讯API
        if hist_df is None or hist_df.empty:
            try:
                hist_df = await asyncio.to_thread(_fetch_tencent_kline, code)
            except Exception as e:
                logger.warning(f"腾讯K线也失败: {e}")

        # 3. 获取资金流向
        fund_flow = None
        try:
            fund_flow = await asyncio.to_thread(provider.get_stock_fund_flow_summary, code)
        except Exception as e:
            logger.warning(f"获取资金流向失败: {e}")

        # 4. 计算技术指标
        tech_indicators = _calculate_technical_indicators(hist_df) if hist_df is not None and not hist_df.empty else {}

        # 5. 计算风险指标
        risk_metrics = _calculate_risk_metrics(hist_df, quote) if hist_df is not None and not hist_df.empty else {}

        # 6. 构建完整的 ETFState
        # 从行情数据中提取更多信息
        market_cap = quote.get("total_mv") or quote.get("market_cap")
        if market_cap:
            try:
                market_cap = float(market_cap) / 1e8 if float(market_cap) > 1e6 else float(market_cap)
            except (ValueError, TypeError):
                market_cap = None

        state = ETFState(
            basic_info=BasicInfo(
                code=code,
                name=quote.get("name", ""),
                industry=quote.get("industry", ""),
                market_cap=market_cap,
            ),
            market_data=MarketData(
                current_price=quote.get("current_price"),
                open=quote.get("open"),
                high=quote.get("high"),
                low=quote.get("low"),
                close=quote.get("close"),
                change_pct=quote.get("change_pct"),
                change_amt=quote.get("change_amt"),
                volume=quote.get("volume"),
                amount=quote.get("amount"),
                turn_over_rate=quote.get("turn_over_rate") or quote.get("turnover_rate"),
                volume_ratio=quote.get("volume_ratio"),
            ),
            valuation_data=ValuationData(
                pe_ttm=quote.get("pe_ttm"),
                pb=quote.get("pb"),
                ps=quote.get("ps"),
                total_mv=quote.get("total_mv"),
                circ_mv=quote.get("circ_mv"),
            ),
            capital_flow=CapitalFlow(
                main_net_inflow=fund_flow.get("main_net") if fund_flow else None,
                super_large_net=fund_flow.get("inflow") if fund_flow else None,
                large_net=fund_flow.get("outflow") if fund_flow else None,
            ),
            technical_indicators=TechnicalIndicators(
                ma5=tech_indicators.get("ma5"),
                ma10=tech_indicators.get("ma10"),
                ma20=tech_indicators.get("ma20"),
                ma60=tech_indicators.get("ma60"),
                rsi_14=tech_indicators.get("rsi_14"),
                macd=tech_indicators.get("macd"),
                macd_hist=tech_indicators.get("macd_hist"),
                atr=tech_indicators.get("atr"),
                boll_upper=tech_indicators.get("boll_upper"),
                boll_lower=tech_indicators.get("boll_lower"),
            ),
            risk_metrics=RiskMetrics(
                volatility_30d=risk_metrics.get("volatility_30d"),
                volatility_60d=risk_metrics.get("volatility_60d"),
                max_drawdown_1y=risk_metrics.get("max_drawdown_1y"),
                liquidity_score=risk_metrics.get("liquidity_score"),
                var_95=risk_metrics.get("var_95"),
            ),
        )

        # 7. 运行 Agent 分析
        buffett = BuffettAgent()
        munger = MungerAgent()

        buffett_signal, munger_signal = await asyncio.gather(
            buffett.analyze(state),
            munger.analyze(state),
        )

        # 8. 计算综合建议
        signals = [buffett_signal, munger_signal]
        avg_confidence = sum(s.confidence for s in signals) / len(signals)

        buy_count = sum(1 for s in signals if s.signal.value == "buy")
        sell_count = sum(1 for s in signals if s.signal.value == "sell")

        if buy_count > sell_count:
            recommendation = "buy"
        elif sell_count > buy_count:
            recommendation = "sell"
        else:
            recommendation = "hold"

        return {
            "code": code,
            "name": quote.get("name", ""),
            "quote": {
                "current_price": quote.get("current_price"),
                "change_pct": quote.get("change_pct"),
                "pe_ttm": quote.get("pe_ttm"),
                "pb": quote.get("pb"),
                "industry": quote.get("industry", ""),
                "market_cap": market_cap,
                "turnover_rate": quote.get("turn_over_rate") or quote.get("turnover_rate"),
            },
            "technical": tech_indicators,
            "risk": risk_metrics,
            "fund_flow": fund_flow,
            "buffett": {
                "signal": buffett_signal.signal.value,
                "confidence": buffett_signal.confidence,
                "reasoning": buffett_signal.reasoning,
            },
            "munger": {
                "signal": munger_signal.signal.value,
                "confidence": munger_signal.confidence,
                "reasoning": munger_signal.reasoning,
            },
            "recommendation": recommendation,
            "score": round(avg_confidence, 4),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Stock analysis error: {e}")
        raise HTTPException(500, str(e))
