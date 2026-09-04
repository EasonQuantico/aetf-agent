# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

AETF-Agent is an AI multi-agent driven A-share industry ETF research and strategy verification platform. It focuses on research assistance, factor analysis, signal aggregation, risk alerts, backtesting, and decision explanation—**not** automated trading or price prediction.

## Common Commands

### Setup
```bash
cd aetf-agent
pip install -r requirements.txt
cp .env.example .env  # Non-secret config only
```

> **API Keys are NOT stored in `.env`.**
> They are entered at runtime via the frontend **「模型设置」** page (`/settings`)
> and kept **only in server process memory** (never persisted to disk).
> See [docs/llm-credentials.md](docs/llm-credentials.md).

### Run Services
```bash
python run.py                     # Start all (API + frontend)
python run.py --api-only          # FastAPI backend only (port 8000)
python run.py --frontend-only     # Streamlit frontend only (port 8501)
python run.py --no-browser        # Don't auto-open browser
```

### Frontend (React)
```bash
cd frontend
npm install
npm run dev                       # Vite dev server (port 5173)
npm run build                     # Production build
```

### Tests
```bash
python tests/run_all_tests.py     # Full test suite (239 tests)
python tests/test_prefetch.py     # Prefetch module tests (13 tests)
python test_imports.py            # Import validation
python -m core.data.prefetch.validator  # Standalone data validation
```

### Data Prefetch
```bash
curl -X POST http://localhost:8000/api/v1/prefetch/run    # Manual trigger
curl http://localhost:8000/api/v1/prefetch/status          # Check status
```

## Architecture

### Layer Structure

```
app/                    → Application layer (FastAPI + Streamlit)
  api/                  → REST endpoints (scan, analysis, backtest, report, scoring, history)
  frontend/             → Streamlit dashboard (Editorial magazine style)
  config/               → Settings (LLM, Redis, DB, backtest params)
  main.py               → FastAPI entry + prefetch integration

core/                   → Business logic layer
  data/                 → Data layer
    schema.py           → ETFState unified data model (Pydantic)
    astock/provider.py  → Multi-source data provider with fallback chain
    prefetch/           → Pre-market data loading system
      store.py          → Memory + Parquet dual-layer storage
      fetcher.py        → Tier1/Tier2 batch data fetcher
      validator.py      → 10-point data integrity checks
      scheduler.py      → APScheduler cron (08:00 daily)
  agents/               → Agent orchestration
    rule_based/         → Pure rule agents (technical, risk, valuation)
    hybrid/             → Rule + LLM agents (Buffett, Munger, Graham, Lynch)
    llm/                → Pure LLM agents (news, sentiment)
    portfolio_manager.py → Signal aggregation + final recommendation
  quant/                → Quantitative core
    factors/            → Factor calculations (momentum, capital, trend, etc.)
    signals.py          → Signal generation
    portfolio.py        → Portfolio construction
    backtest/           → Backtesting engine
      strategies/       → Pluggable trading strategies
        bollinger.py    → Bollinger Band strategy (MA20 +/- 2*std)
        macd.py         → MA5/MA20 crossover strategy
        hold.py         → Buy-and-hold baseline
      compare.py        → Multi-strategy comparison engine (StrategyComparator)
  scoring/              → Scoring system (70% quant + 20% agent + 10% sentiment)
  workflows/graph.py    → LangGraph agent workflow

database/               → Storage (DuckDB, Parquet, SQLite)
exports/history/        → JSON persistence for history CRUD
frontend/               → React + Vite + TypeScript + Ant Design frontend
tests/                  → Test suite
```

### Key Data Flow

1. **Prefetch** (08:00 daily): `APScheduler → PrefetchFetcher → PrefetchStore (memory + Parquet)`
2. **Analysis**: `ETFState → Agents (parallel) → Portfolio Manager → Score → Recommendation`
3. **Backtest**: `Signal → Position → Portfolio → PnL → Metrics`

### Data Flow (Full System)

```
Data Provider → Data Pool (ETF/Stock) → Scoring API → Frontend
                     ↓
              ETF Holdings → Stock Pool → History
                     ↓
              Backtest Engine → Strategies → Compare API → Frontend
                     ↓
              Buffett/Munger Agents → Analysis API → Frontend
```

### ETFState Model

Central data structure (`core/data/schema.py`): all agents read from ETFState, write only to their designated fields.

Key sections: `basic_info`, `market_data`, `valuation_data`, `capital_flow`, `technical_indicators`, `news_data`, `risk_metrics`, `agent_signals`, `score`, `backtest_result`

### Multi-LLM Support

Configured via `LLM_PROVIDER` env var. Supported providers:
- OpenAI
- Anthropic
- DeepSeek
- Ollama (local)
- MIMO (Xiaomi, default)

Settings in `app/config/settings.py`.

**Credential resolution** (`app/config/credentials.py`) — keys are resolved
at call time, never cached in the config object:

    runtime input  >  environment variable (disabled by default)

The `.env` file has been **permanently removed** from the credential chain —
even if a stale key remains there it is ignored. This is the direct fix for a
past incident where a key written to `.env` was printed verbatim by a test
report and pushed to a public repository.

To enable env-var credentials (CI / headless), set `AETF_ALLOW_ENV_CREDENTIALS=true`.

Key files:
- `app/config/credentials.py` — in-memory credential store + masking helpers
- `core/agents/llm/connection_checker.py` — lightweight connectivity probe
- `app/api/llm.py` — `/api/v1/llm/*` endpoints (status / set / clear / check)
- `core/agents/llm/llm_client.py` — client with credential-fingerprint rebuild

**Rule: never write a raw key to `.env`, logs, test reports, or exports.**
Use `mask_key()` / `sanitize_error()` from `app.config.credentials`.

**Pre-commit guard** — `git config core.hooksPath .githooks` is set. The hook
runs `scripts/scan_secrets.py --staged` and blocks commits containing
suspected credentials. Do not use `--no-verify` unless you have verified the
finding is a false positive.

### Data Provider Fallback Chain

`AStockDataProvider` implements multi-source degradation:
```
Cache check → PrefetchStore → Parquet disk → Real-time sources (Tencent → Sina → Eastmoney → Xueqiu...)
```

### Scoring Formula

```
Final = Quant Factor (70%) + Agent Opinion (20%) + News Sentiment (10%)
```

Quant factors: momentum (15%), valuation (20%), capital flow (15%), trend (10%), volatility (10%)

### ETF Classification

8 industry categories × 36 sub-sectors:
- Tech: semiconductor, AI, telecom, software, robotics
- Pharma: chemical, TCM, medical devices, services
- Manufacturing: machinery, equipment, shipping
- Consumer: staples, discretionary
- New Energy: battery, solar, storage, EV, wind, nuclear
- Cyclicals: metals, steel, coal, chemicals, construction
- Finance: banking, securities, insurance, real estate
- Military: aerospace, aviation, shipbuilding, ordnance

### Backtest Strategies

Pluggable strategy interface in `core/backtest/strategies/`:

```python
class Strategy:
    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Returns DataFrame with columns: [date, signal, price]
        signal: "buy", "sell", or "hold"
        """
```

Available strategies:
- **Bollinger** (`bollinger.py`): MA20 +/- 2*std bands, buy at lower band, sell at upper
- **MACD** (`macd.py`): MA5/MA20 crossover signals
- **Hold** (`hold.py`): Buy-and-hold baseline for comparison

Use `StrategyComparator` in `core/backtest/compare.py` to run multiple strategies and compare performance.

### API Endpoints

All endpoints use prefix `/api/v1/`.

| Endpoint | Module | Description |
|----------|--------|-------------|
| `/api/v1/scoring/*` | `app/api/scoring.py` | Scoring analysis (QuickScorer batch + deep analysis) |
| `/api/v1/history/*` | `app/api/history.py` | History CRUD (JSON persistence per module) |
| `/api/v1/backtest/*` | `app/api/backtest.py` | Backtest execution and results |
| `/api/v1/prefetch/*` | `app/api/prefetch.py` | Data prefetch triggers |

### Frontend

React 18 + Vite + TypeScript + Ant Design 5 frontend in `frontend/`.

- Primary UI for all analysis, backtest, and scoring results
- Streamlit remains as legacy dashboard (`app/frontend/`)
- API calls via `frontend/src/services/` layer

## Key Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Frontend framework | React 18 + Vite + TypeScript + Ant Design 5 | Modern, type-safe, rich component library |
| Legacy frontend | Streamlit | Retained for quick prototyping |
| API prefix | `/api/v1/` | Versioned API for backward compatibility |
| Scoring mode | QuickScorer (no LLM) for batch, full workflow for deep analysis | Speed vs depth tradeoff |
| Strategy interface | `generate_signals(hist_df) -> DataFrame[date, signal, price]` | Simple, pluggable, testable |
| History storage | JSON files in `exports/history/` per module | Lightweight, no DB dependency |
| Data pool export | Daily Excel with color coding (red=up, green=down) | Human-readable, finance convention |

## Development Notes

- Python 3.10+ required
- Node.js 18+ required for React frontend
- `.env` file for secrets (not committed)
- Prefetch data stored in `database/prefetch/` (gitignored)
- Streamlit frontend uses Editorial magazine-style CSS with Noto Serif SC font
- React frontend uses Ant Design 5 components with Chinese locale
- History data persisted as JSON in `exports/history/` (one file per module)
- Test runner generates `tests/test_report.md` with pass/fail summary
- API docs at `http://localhost:8000/docs` (Swagger UI)
- Chinese language used in UI and documentation
- Data pool exports daily Excel files with color coding: red for gains, green for losses
