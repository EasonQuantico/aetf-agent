# Phase 2: Scoring, Analysis, Backtest, History Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add scoring analysis for data pools, individual stock deep analysis with Buffett/Munger agents, Bollinger Band backtest strategy with multi-strategy comparison, and expand the history system.

**Architecture:** New API endpoints under `/api/v1/scoring`, `/api/v1/analysis/stock`, `/api/v1/backtest/compare`, `/api/v1/history`. New React pages for Analysis, Scoring, Backtest, History. Bollinger Band strategy as a new module alongside existing MACD. HistoryManager expanded with new module types.

**Tech Stack:** FastAPI, React 18, Ant Design 5, ECharts, pandas, numpy, openpyxl

**Design Spec:** `docs/superpowers/specs/2026-05-29-aetf-optimization-design.md` (sections 4-7)

**Phase 1 Status:** Complete. React frontend at `frontend/`, data pool API at `app/api/pool.py`, pool components at `frontend/src/components/`.

---

## File Structure

### New Files

| File | Responsibility |
|------|----------------|
| `app/api/scoring.py` | Scoring API routes (pool scoring, industry analysis) |
| `app/api/history.py` | History API routes (CRUD for records) |
| `core/backtest/strategies/bollinger.py` | Bollinger Band strategy |
| `core/backtest/strategies/macd.py` | Extracted MACD strategy (from existing runner) |
| `core/backtest/strategies/hold.py` | Buy-and-hold strategy |
| `core/backtest/compare.py` | Multi-strategy comparison engine |
| `frontend/src/pages/Analysis.tsx` | Individual stock analysis page |
| `frontend/src/pages/Scoring.tsx` | Scoring summary page |
| `frontend/src/pages/Backtest.tsx` | Backtest comparison page |
| `frontend/src/pages/History.tsx` | History records page |

### Modified Files

| File | Changes |
|------|---------|
| `app/api/analysis.py` | Add `POST /analysis/stock` endpoint |
| `app/api/backtest.py` | Add `POST /backtest/compare` endpoint |
| `app/main.py` | Register new scoring and history routers |
| `core/export/history_manager.py` | Add `stock_analysis`, `etf_pool`, `stock_pool` modules |
| `frontend/src/App.tsx` | Add routes for Analysis, Scoring, Backtest, History |
| `frontend/src/services/api.ts` | Add scoring, analysis, backtest, history API methods |

---

## Task 1: Create Bollinger Band Strategy

**Files:**
- Create: `core/backtest/strategies/__init__.py`
- Create: `core/backtest/strategies/bollinger.py`
- Create: `core/backtest/strategies/macd.py`
- Create: `core/backtest/strategies/hold.py`

- [ ] **Step 1: Create strategies directory**

```bash
mkdir -p K:/desktop/ETF-stock/aetf-agent/core/backtest/strategies
```

Create `K:/desktop/ETF-stock/aetf-agent/core/backtest/strategies/__init__.py`:
```python
from core.backtest.strategies.bollinger import BollingerStrategy
from core.backtest.strategies.macd import MACDStrategy
from core.backtest.strategies.hold import HoldStrategy

__all__ = ["BollingerStrategy", "MACDStrategy", "HoldStrategy"]
```

- [ ] **Step 2: Create Bollinger Band strategy**

Create `K:/desktop/ETF-stock/aetf-agent/core/backtest/strategies/bollinger.py`:
```python
"""Bollinger Band trading strategy.

Rules:
- Upper band = MA20 + 2 * std(20)
- Lower band = MA20 - 2 * std(20)
- Buy when price touches lower band
- Sell when price touches upper band
"""

import pandas as pd
import numpy as np


class BollingerStrategy:
    """Bollinger Band strategy for backtesting."""

    def __init__(self, window: int = 20, num_std: float = 2.0):
        self.window = window
        self.num_std = num_std

    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals from historical data.

        Args:
            hist_df: DataFrame with columns [date, close] (sorted by date ascending)

        Returns:
            DataFrame with columns [date, signal, price]
            signal: "buy", "sell", or "hold"
        """
        df = hist_df.copy()
        df = df.sort_values("date").reset_index(drop=True)

        # Calculate Bollinger Bands
        df["ma"] = df["close"].rolling(window=self.window).mean()
        df["std"] = df["close"].rolling(window=self.window).std()
        df["upper"] = df["ma"] + self.num_std * df["std"]
        df["lower"] = df["ma"] - self.num_std * df["std"]

        # Generate signals
        df["signal"] = "hold"
        df.loc[df["close"] <= df["lower"], "signal"] = "buy"
        df.loc[df["close"] >= df["upper"], "signal"] = "sell"

        # Drop NaN rows (first window-1 rows)
        df = df.dropna(subset=["ma"]).reset_index(drop=True)

        return df[["date", "signal", "price"]].rename(columns={"close": "price"})
```

- [ ] **Step 3: Create MACD strategy (extract from existing)**

Create `K:/desktop/ETF-stock/aetf-agent/core/backtest/strategies/macd.py`:
```python
"""MA5/MA20 crossover (MACD-like) trading strategy.

Rules:
- Buy when MA5 crosses above MA20 (golden cross)
- Sell when MA5 crosses below MA20 (death cross)
"""

import pandas as pd


class MACDStrategy:
    """MA crossover strategy for backtesting."""

    def __init__(self, short_window: int = 5, long_window: int = 20):
        self.short_window = short_window
        self.long_window = long_window

    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals from historical data.

        Args:
            hist_df: DataFrame with columns [date, close] (sorted by date ascending)

        Returns:
            DataFrame with columns [date, signal, price]
        """
        df = hist_df.copy()
        df = df.sort_values("date").reset_index(drop=True)

        df["ma_short"] = df["close"].rolling(window=self.short_window).mean()
        df["ma_long"] = df["close"].rolling(window=self.long_window).mean()

        df["signal"] = "hold"

        # Golden cross: short crosses above long
        golden = (df["ma_short"] > df["ma_long"]) & (df["ma_short"].shift(1) <= df["ma_long"].shift(1))
        # Death cross: short crosses below long
        death = (df["ma_short"] < df["ma_long"]) & (df["ma_short"].shift(1) >= df["ma_long"].shift(1))

        df.loc[golden, "signal"] = "buy"
        df.loc[death, "signal"] = "sell"

        df = df.dropna(subset=["ma_short"]).reset_index(drop=True)

        return df[["date", "signal", "price"]].rename(columns={"close": "price"})
```

- [ ] **Step 4: Create buy-and-hold strategy**

Create `K:/desktop/ETF-stock/aetf-agent/core/backtest/strategies/hold.py`:
```python
"""Buy-and-hold strategy (baseline).

Rules:
- Buy on the first day
- Sell on the last day
"""

import pandas as pd


class HoldStrategy:
    """Buy-and-hold strategy for backtesting."""

    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals from historical data.

        Args:
            hist_df: DataFrame with columns [date, close] (sorted by date ascending)

        Returns:
            DataFrame with columns [date, signal, price]
        """
        df = hist_df.copy()
        df = df.sort_values("date").reset_index(drop=True)

        df["signal"] = "hold"
        df.loc[df.index[0], "signal"] = "buy"
        df.loc[df.index[-1], "signal"] = "sell"

        return df[["date", "signal", "price"]].rename(columns={"close": "price"})
```

- [ ] **Step 5: Test strategies**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -c "
import pandas as pd
from core.backtest.strategies import BollingerStrategy, MACDStrategy, HoldStrategy

# Create sample data
dates = pd.date_range('2024-01-01', periods=100, freq='D')
prices = [100 + i * 0.5 + (i % 10 - 5) for i in range(100)]
df = pd.DataFrame({'date': dates.strftime('%Y-%m-%d'), 'close': prices})

# Test Bollinger
bs = BollingerStrategy()
sig = bs.generate_signals(df)
print(f'Bollinger: {len(sig)} signals, buys={len(sig[sig.signal==\"buy\"])}, sells={len(sig[sig.signal==\"sell\"])}')

# Test MACD
ms = MACDStrategy()
sig = ms.generate_signals(df)
print(f'MACD: {len(sig)} signals, buys={len(sig[sig.signal==\"buy\"])}, sells={len(sig[sig.signal==\"sell\"])}')

# Test Hold
hs = HoldStrategy()
sig = hs.generate_signals(df)
print(f'Hold: {len(sig)} signals, buys={len(sig[sig.signal==\"buy\"])}, sells={len(sig[sig.signal==\"sell\"])}')
"
```

Expected: Each strategy produces valid signal DataFrames.

- [ ] **Step 6: Commit**

```bash
git add core/backtest/strategies/
git commit -m "feat: add Bollinger Band, MACD, and Hold strategies for multi-strategy backtest"
```

---

## Task 2: Create Multi-Strategy Comparison Engine

**Files:**
- Create: `core/backtest/compare.py`

- [ ] **Step 1: Create comparison engine**

Create `K:/desktop/ETF-stock/aetf-agent/core/backtest/compare.py`:
```python
"""Multi-strategy comparison engine.

Runs multiple strategies on the same historical data and compares results.
"""

import pandas as pd
from typing import Optional
from loguru import logger

from core.backtest.engine.runner import BacktestEngine
from core.backtest.strategies import BollingerStrategy, MACDStrategy, HoldStrategy


class StrategyComparator:
    """Compare multiple backtest strategies on the same data."""

    def __init__(self):
        self.engine = BacktestEngine()
        self.strategies = {
            "MACD": MACDStrategy(),
            "Bollinger": BollingerStrategy(),
            "Hold": HoldStrategy(),
        }

    def compare(
        self,
        code: str,
        hist_df: pd.DataFrame,
        initial_capital: Optional[float] = None,
    ) -> dict:
        """Run all strategies and compare results.

        Args:
            code: ETF/stock code
            hist_df: Historical data with columns [date, close]
            initial_capital: Starting capital (default from config)

        Returns:
            dict with keys:
            - results: dict[str, dict] — per-strategy backtest results
            - summary: list[dict] — comparison table rows
            - curves: dict[str, list[float]] — NAV curves per strategy
        """
        results = {}
        summary = []
        curves = {}

        for name, strategy in self.strategies.items():
            try:
                signals = strategy.generate_signals(hist_df)
                result = self.engine.run_single(
                    code=code,
                    signals=signals,
                    initial_capital=initial_capital,
                )

                if "error" in result:
                    logger.warning(f"Strategy {name} failed: {result['error']}")
                    continue

                results[name] = result

                # Extract summary metrics
                summary.append({
                    "strategy": name,
                    "annual_return": result.get("annual_return", 0),
                    "max_drawdown": result.get("max_drawdown", 0),
                    "sharpe_ratio": result.get("sharpe_ratio", 0),
                    "sortino_ratio": result.get("sortino_ratio", 0),
                    "calmar_ratio": result.get("calmar_ratio", 0),
                    "win_rate": result.get("win_rate", 0),
                    "total_trades": result.get("total_trades", 0),
                })

                # Extract NAV curve
                pv = result.get("portfolio_values")
                if pv is not None and isinstance(pv, pd.DataFrame):
                    curves[name] = pv["total"].tolist()

            except Exception as e:
                logger.error(f"Strategy {name} error: {e}")

        return {
            "code": code,
            "results": results,
            "summary": summary,
            "curves": curves,
        }
```

- [ ] **Step 2: Test comparison engine**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -c "
from core.backtest.compare import StrategyComparator
print('StrategyComparator imported successfully')
print('Strategies:', list(StrategyComparator().strategies.keys()))
"
```

Expected: `Strategies: ['MACD', 'Bollinger', 'Hold']`

- [ ] **Step 3: Commit**

```bash
git add core/backtest/compare.py
git commit -m "feat: add multi-strategy comparison engine"
```

---

## Task 3: Add Backtest Compare API Endpoint

**Files:**
- Modify: `app/api/backtest.py`

- [ ] **Step 1: Add compare endpoint**

Read `K:/desktop/ETF-stock/aetf-agent/app/api/backtest.py` first, then add:

```python
@router.post("/compare")
async def backtest_compare(
    code: str = Query(..., description="ETF/stock code"),
    start_date: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    initial_capital: Optional[float] = Query(None, description="Initial capital"),
):
    """Multi-strategy comparison: MACD vs Bollinger vs Hold vs CSI300."""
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
```

- [ ] **Step 2: Commit**

```bash
git add app/api/backtest.py
git commit -m "feat: add backtest compare endpoint for multi-strategy comparison"
```

---

## Task 4: Create Scoring API Endpoint

**Files:**
- Create: `app/api/scoring.py`
- Modify: `app/main.py`

- [ ] **Step 1: Create scoring router**

Create `K:/desktop/ETF-stock/aetf-agent/app/api/scoring.py`:
```python
"""Scoring API endpoints for data pool analysis."""

from fastapi import APIRouter, Query, HTTPException
from datetime import datetime
from typing import Optional
import pandas as pd
from loguru import logger

router = APIRouter(prefix="/scoring", tags=["评分分析"])


@router.get("/pool")
async def score_pool(
    type: str = Query("etf", description="Pool type: etf or stock"),
    n: int = Query(100, description="Number of ETFs (for type=etf)"),
    min_repeat: int = Query(3, description="Min repeat count (for type=stock)"),
):
    """Score all items in a data pool."""
    try:
        from core.data.astock.provider import get_data_provider
        from core.data.pool.config import PoolConfig
        from core.data.pool.rate_limiter import RateLimiter
        from core.data.pool.etf_pool import ETFPool
        from core.data.pool.stock_pool import StockPool
        from core.scoring.quick_scorer import get_quick_scorer

        provider = get_data_provider()
        config = PoolConfig()
        limiter = RateLimiter(config)
        scorer = get_quick_scorer()

        if type == "etf":
            pool = ETFPool(config, limiter)
            df = pool.fetch_top_etfs(etf_codes=[], force_refresh=False)
            df = df.head(n)
            items = df.to_dict(orient="records")
        elif type == "stock":
            pool = StockPool(config, limiter)
            df = pool.extract_stocks_from_etfs(etf_codes=[], force_refresh=False)
            items = df.to_dict(orient="records")
        else:
            raise HTTPException(400, "type must be 'etf' or 'stock'")

        # Industry distribution
        industry_counts = {}
        industry_changes = {}
        for item in items:
            ind = item.get("industry", "未知")
            industry_counts[ind] = industry_counts.get(ind, 0) + 1
            change = item.get("change_pct", 0) or 0
            if ind not in industry_changes:
                industry_changes[ind] = []
            industry_changes[ind].append(change)

        industry_avg_change = {
            k: round(sum(v) / len(v), 4) for k, v in industry_changes.items()
        }

        return {
            "type": type,
            "total": len(items),
            "items": items,
            "industry_distribution": industry_counts,
            "industry_avg_change": industry_avg_change,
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
):
    """Get industry distribution and performance analysis."""
    try:
        from core.data.astock.provider import get_data_provider
        from core.data.pool.config import PoolConfig
        from core.data.pool.rate_limiter import RateLimiter
        from core.data.pool.etf_pool import ETFPool
        from core.data.pool.stock_pool import StockPool

        provider = get_data_provider()
        config = PoolConfig()
        limiter = RateLimiter(config)

        if type == "etf":
            pool = ETFPool(config, limiter)
            df = pool.fetch_top_etfs(etf_codes=[], force_refresh=False)
        else:
            pool = StockPool(config, limiter)
            df = pool.extract_stocks_from_etfs(etf_codes=[], force_refresh=False)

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
    except Exception as e:
        raise HTTPException(500, str(e))
```

- [ ] **Step 2: Register scoring router**

Add to `K:/desktop/ETF-stock/aetf-agent/app/main.py`:
```python
from app.api.scoring import router as scoring_router
app.include_router(scoring_router, prefix="/api/v1")
```

- [ ] **Step 3: Commit**

```bash
git add app/api/scoring.py app/main.py
git commit -m "feat: add scoring API endpoints for pool analysis"
```

---

## Task 5: Add Stock Deep Analysis API Endpoint

**Files:**
- Modify: `app/api/analysis.py`

- [ ] **Step 1: Add stock analysis endpoint**

Read `K:/desktop/ETF-stock/aetf-agent/app/api/analysis.py` first, then add:

```python
@router.post("/stock")
async def analyze_stock(
    code: str = Query(..., description="Stock code (e.g., 600519)"),
):
    """Deep analysis of individual stock using Buffett + Munger agents."""
    try:
        from core.data.astock.provider import get_data_provider
        from core.agents.hybrid.buffett_agent import BuffettAgent
        from core.agents.hybrid.munger_agent import MungerAgent
        from core.data.schema import ETFState, BasicInfo, MarketData, ValuationData

        provider = get_data_provider()

        # Get stock quote
        quote = provider.get_stock_quote(code)
        if not quote:
            raise HTTPException(404, f"Stock {code} not found")

        # Build ETFState for agents
        state = ETFState(
            basic_info=BasicInfo(
                code=code,
                name=quote.get("name", ""),
                industry=quote.get("industry", ""),
            ),
            market_data=MarketData(
                current_price=quote.get("current_price"),
                change_pct=quote.get("change_pct"),
                volume=quote.get("volume"),
                amount=quote.get("amount"),
            ),
            valuation_data=ValuationData(
                pe_ttm=quote.get("pe_ttm"),
                pb=quote.get("pb"),
            ),
        )

        # Run agents in parallel
        import asyncio
        buffett = BuffettAgent()
        munger = MungerAgent()

        buffett_signal, munger_signal = await asyncio.gather(
            buffett.analyze(state),
            munger.analyze(state),
        )

        # Compute combined recommendation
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
                "industry": quote.get("industry"),
            },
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
```

- [ ] **Step 2: Commit**

```bash
git add app/api/analysis.py
git commit -m "feat: add stock deep analysis endpoint with Buffett + Munger agents"
```

---

## Task 6: Expand HistoryManager

**Files:**
- Modify: `core/export/history_manager.py`
- Create: `app/api/history.py`
- Modify: `app/main.py`

- [ ] **Step 1: Add new modules to HistoryManager**

Read `K:/desktop/ETF-stock/aetf-agent/core/export/history_manager.py` first, then add new module types to the `MODULES` dict:

```python
# Add to MODULES dict:
"stock_analysis": {"name": "个股分析", "description": "个股深度分析报告"},
"etf_pool": {"name": "ETF数据池", "description": "每日ETF数据池"},
"stock_pool": {"name": "个股数据池", "description": "每日个股数据池"},
```

- [ ] **Step 2: Create history API router**

Create `K:/desktop/ETF-stock/aetf-agent/app/api/history.py`:
```python
"""History API endpoints."""

from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from loguru import logger

router = APIRouter(prefix="/history", tags=["历史记录"])


@router.get("/{module}")
async def list_history(
    module: str,
    limit: int = Query(50, ge=1, le=200),
):
    """List history records for a module."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        records = hm.list_records(limit=limit)
        return {"module": module, "records": records}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@router.get("/{module}/{filename}")
async def get_history_record(module: str, filename: str):
    """Get a single history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        record = hm.load(filename)
        if record is None:
            raise HTTPException(404, "Record not found")
        return record
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))


@router.post("/save")
async def save_history(
    module: str = Query(...),
    label: str = Query(""),
    data: dict = None,
):
    """Save a history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        filename = hm.save(data or {}, label=label)
        return {"filename": filename, "module": module}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(500, str(e))


@router.delete("/{module}/{filename}")
async def delete_history_record(module: str, filename: str):
    """Delete a history record."""
    try:
        from core.export.history_manager import HistoryManager
        hm = HistoryManager(module)
        success = hm.delete(filename)
        if not success:
            raise HTTPException(404, "Record not found")
        return {"deleted": True}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
```

- [ ] **Step 3: Register history router**

Add to `K:/desktop/ETF-stock/aetf-agent/app/main.py`:
```python
from app.api.history import router as history_router
app.include_router(history_router, prefix="/api/v1")
```

- [ ] **Step 4: Commit**

```bash
git add core/export/history_manager.py app/api/history.py app/main.py
git commit -m "feat: expand history system with stock_analysis, etf_pool, stock_pool modules"
```

---

## Task 7: Update Frontend API Client

**Files:**
- Modify: `frontend/src/services/api.ts`

- [ ] **Step 1: Add new API methods**

Read `K:/desktop/ETF-stock/aetf-agent/frontend/src/services/api.ts` first, then add:

```typescript
// Types
export interface ScoringResult {
  type: string;
  total: number;
  items: any[];
  industry_distribution: Record<string, number>;
  industry_avg_change: Record<string, number>;
  generated_at: string;
}

export interface IndustryData {
  industry: string;
  count: number;
  avg_change: number;
  total_volume: number;
}

export interface StockAnalysisResult {
  code: string;
  name: string;
  quote: {
    current_price: number;
    change_pct: number;
    pe_ttm: number;
    pb: number;
    industry: string;
  };
  buffett: {
    signal: string;
    confidence: number;
    reasoning: string;
  };
  munger: {
    signal: string;
    confidence: number;
    reasoning: string;
  };
  recommendation: string;
  score: number;
}

export interface BacktestCompareResult {
  code: string;
  start_date: string;
  end_date: string;
  data_points: number;
  strategies: {
    strategy: string;
    annual_return: number;
    max_drawdown: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    calmar_ratio: number;
    win_rate: number;
    total_trades: number;
  }[];
  curves: Record<string, number[]>;
}

export interface HistoryRecord {
  filename: string;
  saved_at: string;
  label: string;
  module_name: string;
  filepath: string;
}

// Scoring API
export const scoringApi = {
  getPool: (type: 'etf' | 'stock' = 'etf', n = 100, minRepeat = 3) =>
    api.get<ScoringResult>('/scoring/pool', { params: { type, n, min_repeat: minRepeat } }),

  getIndustry: (type: 'etf' | 'stock' = 'etf') =>
    api.get<{ type: string; industries: IndustryData[] }>('/scoring/industry', { params: { type } }),
};

// Analysis API
export const analysisApi = {
  analyzeStock: (code: string) =>
    api.post<StockAnalysisResult>('/analysis/stock', null, { params: { code } }),
};

// Backtest API
export const backtestApi = {
  compare: (code: string, startDate?: string, endDate?: string) =>
    api.post<BacktestCompareResult>('/backtest/compare', null, {
      params: { code, start_date: startDate, end_date: endDate },
    }),
};

// History API
export const historyApi = {
  list: (module: string, limit = 50) =>
    api.get<{ module: string; records: HistoryRecord[] }>(`/history/${module}`, { params: { limit } }),

  get: (module: string, filename: string) =>
    api.get(`/history/${module}/${filename}`),

  save: (module: string, label: string, data: any) =>
    api.post('/history/save', data, { params: { module, label } }),

  delete: (module: string, filename: string) =>
    api.delete(`/history/${module}/${filename}`),
};
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/services/api.ts
git commit -m "feat: add scoring, analysis, backtest, history API client methods"
```

---

## Task 8: Create Analysis Page

**Files:**
- Create: `frontend/src/pages/Analysis.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Create Analysis page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/Analysis.tsx`:
```tsx
import { useState } from 'react';
import { Card, Input, Button, Row, Col, Tag, Spin, Descriptions, message } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { analysisApi, type StockAnalysisResult } from '../services/api';

const signalColor = (signal: string) => {
  if (signal === 'buy') return 'red';
  if (signal === 'sell') return 'green';
  return 'default';
};

export default function Analysis() {
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<StockAnalysisResult | null>(null);

  const handleAnalyze = async () => {
    if (!code.trim()) {
      message.warning('请输入股票代码');
      return;
    }
    setLoading(true);
    try {
      const res = await analysisApi.analyzeStock(code.trim());
      setResult(res.data);
    } catch {
      message.error('分析失败，请检查代码是否正确');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Input.Search
          placeholder="输入股票代码，如 600519"
          value={code}
          onChange={e => setCode(e.target.value)}
          onSearch={handleAnalyze}
          enterButton={<Button type="primary" icon={<SearchOutlined />}>分析</Button>}
          loading={loading}
          size="large"
        />
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          <Card title={`${result.name} (${result.code})`} style={{ marginBottom: 16 }}>
            <Descriptions column={3}>
              <Descriptions.Item label="当前价格">{result.quote.current_price?.toFixed(2)}</Descriptions.Item>
              <Descriptions.Item label="涨跌幅">
                <span style={{ color: (result.quote.change_pct ?? 0) >= 0 ? '#C62828' : '#2E7D32' }}>
                  {result.quote.change_pct?.toFixed(2)}%
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="行业">{result.quote.industry}</Descriptions.Item>
              <Descriptions.Item label="PE(TTM)">{result.quote.pe_ttm?.toFixed(2) ?? '--'}</Descriptions.Item>
              <Descriptions.Item label="PB">{result.quote.pb?.toFixed(2) ?? '--'}</Descriptions.Item>
              <Descriptions.Item label="综合评分">
                <Tag color={result.recommendation === 'buy' ? 'red' : result.recommendation === 'sell' ? 'green' : 'blue'}>
                  {result.recommendation.toUpperCase()} ({(result.score * 100).toFixed(0)}%)
                </Tag>
              </Descriptions.Item>
            </Descriptions>
          </Card>

          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="Buffett 分析" style={{ marginBottom: 16 }}>
                <p><strong>信号:</strong> <Tag color={signalColor(result.buffett.signal)}>{result.buffett.signal.toUpperCase()}</Tag></p>
                <p><strong>置信度:</strong> {(result.buffett.confidence * 100).toFixed(0)}%</p>
                <p style={{ whiteSpace: 'pre-wrap' }}>{result.buffett.reasoning}</p>
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="Munger 分析" style={{ marginBottom: 16 }}>
                <p><strong>信号:</strong> <Tag color={signalColor(result.munger.signal)}>{result.munger.signal.toUpperCase()}</Tag></p>
                <p><strong>置信度:</strong> {(result.munger.confidence * 100).toFixed(0)}%</p>
                <p style={{ whiteSpace: 'pre-wrap' }}>{result.munger.reasoning}</p>
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Add route to App.tsx**

Add `import Analysis from './pages/Analysis'` and `<Route path="/analysis" element={<Analysis />} />` to `K:/desktop/ETF-stock/aetf-agent/frontend/src/App.tsx`.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Analysis.tsx frontend/src/App.tsx
git commit -m "feat: add stock deep analysis page"
```

---

## Task 9: Create Scoring Page

**Files:**
- Create: `frontend/src/pages/Scoring.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Create Scoring page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/Scoring.tsx`:
```tsx
import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Spin, Tabs, Statistic, message } from 'antd';
import ReactECharts from 'echarts-for-react';
import { scoringApi, type ScoringResult, type IndustryData } from '../services/api';

export default function Scoring() {
  const [poolType, setPoolType] = useState<'etf' | 'stock'>('etf');
  const [loading, setLoading] = useState(false);
  const [poolData, setPoolData] = useState<ScoringResult | null>(null);
  const [industryData, setIndustryData] = useState<IndustryData[]>([]);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [poolRes, indRes] = await Promise.all([
        scoringApi.getPool(poolType),
        scoringApi.getIndustry(poolType),
      ]);
      setPoolData(poolRes.data);
      setIndustryData(indRes.data.industries);
    } catch {
      message.error('获取评分数据失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [poolType]);

  const industryPieOption = useMemo(() => ({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      data: industryData.map(d => ({ name: d.industry, value: d.count })),
    }],
  }), [industryData]);

  const industryBarOption = useMemo(() => ({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: industryData.map(d => d.industry), axisLabel: { rotate: 45 } },
    yAxis: { type: 'value', name: '平均涨跌幅(%)' },
    series: [{
      type: 'bar',
      data: industryData.map(d => ({
        value: d.avg_change,
        itemStyle: { color: d.avg_change >= 0 ? '#C62828' : '#2E7D32' },
      })),
    }],
  }), [industryData]);

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Select value={poolType} onChange={setPoolType} style={{ width: 200 }}>
          <Select.Option value="etf">ETF 数据池</Select.Option>
          <Select.Option value="stock">个股数据池</Select.Option>
        </Select>
      </Card>

      {poolData && (
        <>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={6}><Card><Statistic title="总数" value={poolData.total} /></Card></Col>
            <Col span={6}><Card><Statistic title="行业数" value={Object.keys(poolData.industry_distribution).length} /></Card></Col>
            <Col span={6}><Card><Statistic title="上涨行业" value={Object.values(poolData.industry_avg_change).filter(v => v > 0).length} valueStyle={{ color: '#C62828' }} /></Card></Col>
            <Col span={6}><Card><Statistic title="下跌行业" value={Object.values(poolData.industry_avg_change).filter(v => v < 0).length} valueStyle={{ color: '#2E7D32' }} /></Card></Col>
          </Row>

          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="行业分布"><ReactECharts option={industryPieOption} style={{ height: 300 }} /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="行业平均涨跌幅"><ReactECharts option={industryBarOption} style={{ height: 300 }} /></Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Add route to App.tsx**

Add `import Scoring from './pages/Scoring'` and `<Route path="/scoring" element={<Scoring />} />`.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Scoring.tsx frontend/src/App.tsx
git commit -m "feat: add scoring summary page with industry analysis"
```

---

## Task 10: Create Backtest Comparison Page

**Files:**
- Create: `frontend/src/pages/Backtest.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Create Backtest page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/Backtest.tsx`:
```tsx
import { useState } from 'react';
import { Card, Input, DatePicker, Button, Table, Row, Col, Spin, message } from 'antd';
import ReactECharts from 'echarts-for-react';
import { backtestApi, type BacktestCompareResult } from '../services/api';
import dayjs from 'dayjs';

export default function Backtest() {
  const [code, setCode] = useState('');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestCompareResult | null>(null);

  const handleCompare = async () => {
    if (!code.trim()) {
      message.warning('请输入ETF代码');
      return;
    }
    setLoading(true);
    try {
      const res = await backtestApi.compare(code.trim(), startDate || undefined, endDate || undefined);
      setResult(res.data);
    } catch {
      message.error('回测失败');
    } finally {
      setLoading(false);
    }
  };

  const curveOption = result ? {
    tooltip: { trigger: 'axis' },
    legend: { data: Object.keys(result.curves) },
    xAxis: { type: 'category', data: result.curves[Object.keys(result.curves)[0]]?.map((_, i) => i) || [] },
    yAxis: { type: 'value', name: '净值' },
    series: Object.entries(result.curves).map(([name, values]) => ({
      name,
      type: 'line',
      data: values,
      smooth: true,
    })),
  } : null;

  const columns = [
    { title: '策略', dataIndex: 'strategy', key: 'strategy' },
    { title: '年化收益', dataIndex: 'annual_return', key: 'annual_return', render: (v: number) => `${(v * 100).toFixed(2)}%` },
    { title: '最大回撤', dataIndex: 'max_drawdown', key: 'max_drawdown', render: (v: number) => `${(v * 100).toFixed(2)}%` },
    { title: '夏普比率', dataIndex: 'sharpe_ratio', key: 'sharpe_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '索提诺', dataIndex: 'sortino_ratio', key: 'sortino_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '卡玛比率', dataIndex: 'calmar_ratio', key: 'calmar_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '胜率', dataIndex: 'win_rate', key: 'win_rate', render: (v: number) => `${(v * 100).toFixed(1)}%` },
    { title: '交易次数', dataIndex: 'total_trades', key: 'total_trades' },
  ];

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col><Input placeholder="ETF代码" value={code} onChange={e => setCode(e.target.value)} style={{ width: 150 }} /></Col>
          <Col><DatePicker placeholder="开始日期" onChange={d => setStartDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><DatePicker placeholder="结束日期" onChange={d => setEndDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><Button type="primary" onClick={handleCompare} loading={loading}>回测对比</Button></Col>
        </Row>
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          <Card title={`${result.code} 回测对比 (${result.start_date} ~ ${result.end_date})`} style={{ marginBottom: 16 }}>
            <Table columns={columns} dataSource={result.strategies} rowKey="strategy" pagination={false} />
          </Card>

          {curveOption && (
            <Card title="收益曲线对比">
              <ReactECharts option={curveOption} style={{ height: 400 }} />
            </Card>
          )}
        </>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Add route to App.tsx**

Add `import Backtest from './pages/Backtest'` and `<Route path="/backtest" element={<Backtest />} />`.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/Backtest.tsx frontend/src/App.tsx
git commit -m "feat: add backtest comparison page with multi-strategy visualization"
```

---

## Task 11: Create History Page

**Files:**
- Create: `frontend/src/pages/History.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: Create History page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/History.tsx`:
```tsx
import { useState, useEffect } from 'react';
import { Card, Table, Tabs, Button, Popconfirm, Tag, message, Empty } from 'antd';
import { DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { historyApi, type HistoryRecord } from '../services/api';

const modules = [
  { key: 'stock_analysis', label: '个股分析' },
  { key: 'etf_pool', label: 'ETF数据池' },
  { key: 'stock_pool', label: '个股数据池' },
  { key: 'hot_stocks', label: '热门选股' },
  { key: 'backtest', label: '回测报告' },
];

export default function History() {
  const [activeModule, setActiveModule] = useState('stock_analysis');
  const [records, setRecords] = useState<HistoryRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchRecords = async () => {
    setLoading(true);
    try {
      const res = await historyApi.list(activeModule);
      setRecords(res.data.records);
    } catch {
      message.error('获取历史记录失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchRecords(); }, [activeModule]);

  const handleDelete = async (filename: string) => {
    try {
      await historyApi.delete(activeModule, filename);
      message.success('已删除');
      fetchRecords();
    } catch {
      message.error('删除失败');
    }
  };

  const columns = [
    { title: '文件名', dataIndex: 'filename', key: 'filename' },
    { title: '标签', dataIndex: 'label', key: 'label', render: (v: string) => v || '--' },
    { title: '保存时间', dataIndex: 'saved_at', key: 'saved_at' },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: HistoryRecord) => (
        <Popconfirm title="确定删除？" onConfirm={() => handleDelete(record.filename)}>
          <Button icon={<DeleteOutlined />} size="small" danger />
        </Popconfirm>
      ),
    },
  ];

  return (
    <div>
      <Card>
        <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
          <Tabs activeKey={activeModule} onChange={setActiveModule} items={modules.map(m => ({ key: m.key, label: m.label }))} />
          <Button icon={<ReloadOutlined />} onClick={fetchRecords}>刷新</Button>
        </div>
        <Table
          columns={columns}
          dataSource={records}
          rowKey="filename"
          loading={loading}
          locale={{ emptyText: <Empty description="暂无历史记录" /> }}
        />
      </Card>
    </div>
  );
}
```

- [ ] **Step 2: Add route to App.tsx**

Add `import History from './pages/History'` and `<Route path="/history" element={<History />} />`.

- [ ] **Step 3: Commit**

```bash
git add frontend/src/pages/History.tsx frontend/src/App.tsx
git commit -m "feat: add history page with record management"
```

---

## Task 12: Final Integration Test

- [ ] **Step 1: TypeScript compilation**

```bash
cd K:/desktop/ETF-stock/aetf-agent/frontend && npx tsc --noEmit
```

Expected: 0 errors.

- [ ] **Step 2: Backend tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent && python -m pytest tests/ -v -p no:capture --timeout=60
```

Expected: All tests pass.

- [ ] **Step 3: Verify all pages**

Start the full stack and verify all 6 pages load:
1. Home (`/`) — system status cards
2. Pool (`/pool`) — ETF/stock tabs
3. Analysis (`/analysis`) — stock input + Buffett/Munger results
4. Scoring (`/scoring`) — industry charts
5. Backtest (`/backtest`) — multi-strategy comparison
6. History (`/history`) — record management

- [ ] **Step 4: Final commit**

```bash
git add -A
git commit -m "feat: complete Phase 2 - scoring, analysis, backtest, history"
```

---

## Summary

Phase 2 delivers:
- Scoring analysis for both data pools (industry distribution, agent scoring)
- Individual stock deep analysis (Buffett + Munger agents, BUY/HOLD/SELL)
- Bollinger Band strategy + multi-strategy comparison (MACD/Bollinger/Hold)
- History system expansion (stock_analysis, etf_pool, stock_pool modules)
- 4 new React pages (Analysis, Scoring, Backtest, History)
- 4 new API endpoints

Next: Phase 3 (README update, testing documentation).
