# Phase 3: Testing, Documentation, README Update

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add comprehensive tests for Phase 1 and Phase 2 features, update README.md and CLAUDE.md to reflect the new architecture and features.

**Architecture:** New test files covering pool API, scoring API, stock analysis API, history API, backtest strategies, and comparison engine. README updated with new project structure, API endpoints, frontend pages, and launch instructions.

**Tech Stack:** pytest, FastAPI TestClient

---

## Task 1: Add Scoring and History API Tests

**Files:**
- Create: `tests/test_scoring_api.py`
- Create: `tests/test_history_api.py`

- [ ] **Step 1: Create scoring API tests**

Create `K:/desktop/ETF-stock/aetf-agent/tests/test_scoring_api.py`:
```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestScoringAPI:
    def test_score_pool_etf(self):
        """Test ETF pool scoring endpoint"""
        response = client.get("/api/v1/scoring/pool?type=etf&n=10")
        assert response.status_code == 200
        data = response.json()
        assert "type" in data
        assert data["type"] == "etf"
        assert "total" in data
        assert "items" in data
        assert "industry_distribution" in data
        assert "industry_avg_change" in data
        assert "generated_at" in data

    def test_score_pool_stock(self):
        """Test stock pool scoring endpoint"""
        response = client.get("/api/v1/scoring/pool?type=stock")
        assert response.status_code == 200
        data = response.json()
        assert data["type"] == "stock"

    def test_score_pool_invalid_type(self):
        """Test scoring rejects invalid type"""
        response = client.get("/api/v1/scoring/pool?type=invalid")
        assert response.status_code == 400

    def test_industry_etf(self):
        """Test industry analysis for ETF"""
        response = client.get("/api/v1/scoring/industry?type=etf")
        assert response.status_code == 200
        data = response.json()
        assert "industries" in data
        assert isinstance(data["industries"], list)

    def test_industry_stock(self):
        """Test industry analysis for stocks"""
        response = client.get("/api/v1/scoring/industry?type=stock")
        assert response.status_code == 200
```

- [ ] **Step 2: Create history API tests**

Create `K:/desktop/ETF-stock/aetf-agent/tests/test_history_api.py`:
```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestHistoryAPI:
    def test_list_history_stock_analysis(self):
        """Test listing stock_analysis history"""
        response = client.get("/api/v1/history/stock_analysis")
        assert response.status_code == 200
        data = response.json()
        assert "module" in data
        assert data["module"] == "stock_analysis"
        assert "records" in data

    def test_list_history_etf_pool(self):
        """Test listing etf_pool history"""
        response = client.get("/api/v1/history/etf_pool")
        assert response.status_code == 200

    def test_list_history_invalid_module(self):
        """Test listing history for invalid module"""
        response = client.get("/api/v1/history/invalid_module")
        assert response.status_code == 400

    def test_list_history_with_limit(self):
        """Test history list with custom limit"""
        response = client.get("/api/v1/history/stock_analysis?limit=10")
        assert response.status_code == 200

    def test_get_nonexistent_record(self):
        """Test getting a record that doesn't exist"""
        response = client.get("/api/v1/history/stock_analysis/nonexistent.json")
        assert response.status_code == 404

    def test_delete_nonexistent_record(self):
        """Test deleting a record that doesn't exist"""
        response = client.delete("/api/v1/history/stock_analysis/nonexistent.json")
        assert response.status_code == 404
```

- [ ] **Step 3: Run tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m pytest tests/test_scoring_api.py tests/test_history_api.py -v -p no:capture
```

Expected: All tests pass.

- [ ] **Step 4: Commit**

```bash
git add tests/test_scoring_api.py tests/test_history_api.py
git commit -m "test: add scoring and history API tests"
```

---

## Task 2: Add Backtest Strategy and Comparison Tests

**Files:**
- Create: `tests/test_strategies.py`

- [ ] **Step 1: Create strategy tests**

Create `K:/desktop/ETF-stock/aetf-agent/tests/test_strategies.py`:
```python
import pytest
import pandas as pd
from core.backtest.strategies import BollingerStrategy, MACDStrategy, HoldStrategy


@pytest.fixture
def sample_data():
    """Create sample price data for testing."""
    dates = pd.date_range("2024-01-01", periods=100, freq="D")
    prices = [100 + i * 0.5 + (i % 10 - 5) for i in range(100)]
    return pd.DataFrame({"date": dates.strftime("%Y-%m-%d"), "close": prices})


class TestBollingerStrategy:
    def test_generate_signals_returns_dataframe(self, sample_data):
        """Test that generate_signals returns a DataFrame"""
        strategy = BollingerStrategy()
        result = strategy.generate_signals(sample_data)
        assert isinstance(result, pd.DataFrame)

    def test_generate_signals_has_required_columns(self, sample_data):
        """Test output has required columns"""
        strategy = BollingerStrategy()
        result = strategy.generate_signals(sample_data)
        assert "date" in result.columns
        assert "signal" in result.columns
        assert "price" in result.columns

    def test_generate_signals_valid_values(self, sample_data):
        """Test signal values are valid"""
        strategy = BollingerStrategy()
        result = strategy.generate_signals(sample_data)
        valid_signals = {"buy", "sell", "hold"}
        assert all(s in valid_signals for s in result["signal"])

    def test_generate_signals_no_nans(self, sample_data):
        """Test output has no NaN values"""
        strategy = BollingerStrategy()
        result = strategy.generate_signals(sample_data)
        assert not result.isnull().any().any()

    def test_custom_params(self, sample_data):
        """Test with custom window and std parameters"""
        strategy = BollingerStrategy(window=10, num_std=1.5)
        result = strategy.generate_signals(sample_data)
        assert len(result) > 0


class TestMACDStrategy:
    def test_generate_signals_returns_dataframe(self, sample_data):
        strategy = MACDStrategy()
        result = strategy.generate_signals(sample_data)
        assert isinstance(result, pd.DataFrame)

    def test_generate_signals_has_required_columns(self, sample_data):
        strategy = MACDStrategy()
        result = strategy.generate_signals(sample_data)
        assert "date" in result.columns
        assert "signal" in result.columns
        assert "price" in result.columns

    def test_generate_signals_valid_values(self, sample_data):
        strategy = MACDStrategy()
        result = strategy.generate_signals(sample_data)
        valid_signals = {"buy", "sell", "hold"}
        assert all(s in valid_signals for s in result["signal"])


class TestHoldStrategy:
    def test_generate_signals_returns_dataframe(self, sample_data):
        strategy = HoldStrategy()
        result = strategy.generate_signals(sample_data)
        assert isinstance(result, pd.DataFrame)

    def test_generate_signals_has_one_buy_and_one_sell(self, sample_data):
        strategy = HoldStrategy()
        result = strategy.generate_signals(sample_data)
        buys = len(result[result["signal"] == "buy"])
        sells = len(result[result["signal"] == "sell"])
        assert buys == 1
        assert sells == 1

    def test_buy_on_first_day(self, sample_data):
        strategy = HoldStrategy()
        result = strategy.generate_signals(sample_data)
        assert result.iloc[0]["signal"] == "buy"

    def test_sell_on_last_day(self, sample_data):
        strategy = HoldStrategy()
        result = strategy.generate_signals(sample_data)
        assert result.iloc[-1]["signal"] == "sell"
```

- [ ] **Step 2: Run tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m pytest tests/test_strategies.py -v -p no:capture
```

Expected: All tests pass.

- [ ] **Step 3: Commit**

```bash
git add tests/test_strategies.py
git commit -m "test: add backtest strategy tests for Bollinger, MACD, and Hold"
```

---

## Task 3: Update README.md

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Read current README**

Read `K:/desktop/ETF-stock/aetf-agent/README.md` to understand the current structure.

- [ ] **Step 2: Update README sections**

Update the README to reflect the new architecture. Add or update these sections:

**Project Architecture (updated):**
```
aetf-agent/
├── app/                      # Application layer
│   ├── api/
│   │   ├── pool.py           # Data pool API (ETF + Stock)
│   │   ├── scoring.py        # Scoring analysis API
│   │   ├── analysis.py       # Agent analysis API (+ stock deep analysis)
│   │   ├── backtest.py       # Backtest API (+ multi-strategy comparison)
│   │   ├── history.py        # History records API
│   │   ├── scan.py           # ETF screening API
│   │   └── report.py         # Report generation API
│   └── main.py               # FastAPI entry point
├── core/                     # Core business logic
│   ├── backtest/
│   │   ├── strategies/       # Trading strategies (Bollinger, MACD, Hold)
│   │   │   ├── bollinger.py
│   │   │   ├── macd.py
│   │   │   └── hold.py
│   │   ├── compare.py        # Multi-strategy comparison engine
│   │   ├── engine/           # Backtest engine
│   │   └── metrics/          # Performance metrics
│   ├── data/
│   │   ├── pool/             # Data pool (ETF + Stock)
│   │   └── astock/           # Data provider
│   ├── agents/               # Analysis agents
│   │   ├── hybrid/           # Buffett, Munger, Graham, Lynch
│   │   └── rule_based/       # Technical, Valuation, Risk
│   ├── scoring/              # Scoring system
│   └── export/               # History & report export
├── frontend/                 # React frontend
│   ├── src/
│   │   ├── pages/            # Home, Pool, Analysis, Scoring, Backtest, History
│   │   ├── components/       # PoolTable, IndustryPie, ChangeHist
│   │   └── services/         # API client
│   └── package.json
└── tests/                    # Test suite
```

**API Endpoints (updated):**
```
GET  /api/v1/pool/etf              # ETF data pool
GET  /api/v1/pool/stock            # Stock data pool
GET  /api/v1/pool/export/etf       # Export ETF pool Excel
GET  /api/v1/pool/export/stock     # Export stock pool Excel
GET  /api/v1/scoring/pool          # Score data pool
GET  /api/v1/scoring/industry      # Industry analysis
POST /api/v1/agent/stock           # Stock deep analysis (Buffett + Munger)
POST /api/v1/backtest/compare      # Multi-strategy backtest comparison
GET  /api/v1/history/{module}      # List history records
GET  /api/v1/history/{module}/{id} # Get history record
POST /api/v1/history/save          # Save history record
DELETE /api/v1/history/{module}/{id} # Delete history record
```

**Frontend Pages (new section):**
```
/          → Home (system status)
/pool      → Data Pool (ETF + Stock tabs)
/analysis  → Stock Analysis (Buffett + Munger)
/scoring   → Scoring Summary (industry charts)
/backtest  → Backtest Comparison (multi-strategy)
/history   → History Records
```

**Launch Instructions (updated):**
```bash
# Install dependencies
pip install -r requirements.txt
cd frontend && npm install && cd ..

# Start with React frontend
python run.py --frontend-react --api-only --no-browser

# Or start with Streamlit frontend (legacy)
python run.py --frontend-only --no-browser
```

- [ ] **Step 3: Commit**

```bash
git add README.md
git commit -m "docs: update README with new architecture, API endpoints, and frontend pages"
```

---

## Task 4: Update CLAUDE.md

**Files:**
- Modify: `CLAUDE.md`

- [ ] **Step 1: Read current CLAUDE.md**

Read `K:/desktop/ETF-stock/aetf-agent/CLAUDE.md` to understand the current content.

- [ ] **Step 2: Update CLAUDE.md**

Add or update these sections:

**New Modules:**
- `core/backtest/strategies/` — Pluggable trading strategies (Bollinger, MACD, Hold)
- `core/backtest/compare.py` — Multi-strategy comparison engine
- `app/api/scoring.py` — Scoring analysis endpoints
- `app/api/history.py` — History CRUD endpoints
- `frontend/` — React + Vite + TypeScript + Ant Design frontend

**Data Flow (updated):**
```
Data Provider → Data Pool → Scoring API → Frontend
                ↓
         ETF Holdings → Stock Pool → History
                ↓
         Backtest Engine → Strategies → Compare API → Frontend
                ↓
         Buffett/Munger Agents → Analysis API → Frontend
```

**Key Decisions:**
- Frontend: React 18 + Vite + TypeScript + Ant Design 5
- API prefix: `/api/v1/`
- Scoring: QuickScorer (no LLM) for batch, full workflow for deep analysis
- Backtest: Pluggable strategies via `generate_signals()` interface
- History: JSON persistence per module in `exports/history/`

- [ ] **Step 3: Commit**

```bash
git add CLAUDE.md
git commit -m "docs: update CLAUDE.md with new modules and architecture"
```

---

## Task 5: Final Verification

- [ ] **Step 1: Run all tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m pytest tests/ -v -p no:capture
```

Expected: All tests pass.

- [ ] **Step 2: TypeScript compilation**

```bash
cd K:/desktop/ETF-stock/aetf-agent/frontend && npx tsc --noEmit
```

Expected: 0 errors.

- [ ] **Step 3: Verify git log**

```bash
cd K:/desktop/ETF-stock/aetf-agent && git log --oneline -30
```

Expected: All commits from Phase 1, 2, and 3 present.

- [ ] **Step 4: Final commit**

```bash
git add -A
git commit -m "feat: complete Phase 3 - testing and documentation"
```

---

## Summary

Phase 3 delivers:
- Scoring API tests
- History API tests
- Backtest strategy tests (Bollinger, MACD, Hold)
- Updated README.md with new architecture
- Updated CLAUDE.md with new modules

All three phases complete the full 9-requirement optimization.
