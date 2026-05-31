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
            - code: str — the code that was backtested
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

                # Extract NAV curve (归一化到起始值=1.0)
                pv = result.get("portfolio_values")
                if pv is not None and isinstance(pv, pd.DataFrame):
                    values = pv["portfolio_value"].tolist()
                    if values and values[0] > 0:
                        # 归一化：所有值除以起始值
                        start_val = values[0]
                        curves[name] = [v / start_val for v in values]
                    else:
                        curves[name] = values

            except Exception as e:
                logger.error(f"Strategy {name} error: {e}")

        return {
            "code": code,
            "results": results,
            "summary": summary,
            "curves": curves,
        }
