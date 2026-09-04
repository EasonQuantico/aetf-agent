"""Multi-strategy comparison engine.

Runs multiple strategies on the same historical data and compares results.
"""

import pandas as pd
from typing import Optional
from loguru import logger

from core.backtest.engine.runner import BacktestEngine
from core.backtest.strategies import BollingerStrategy, MACDStrategy, HoldStrategy, GridStrategy


class StrategyComparator:
    """Compare multiple backtest strategies on the same data."""

    def __init__(self):
        self.engine = BacktestEngine()

    def compare(
        self,
        code: str,
        hist_df: pd.DataFrame,
        initial_capital: Optional[float] = None,
        reserve_cash_ratio: Optional[float] = None,
        buy_allocation_ratio: Optional[float] = None,
        # MACD parameters
        macd_fast: int = 10,
        macd_slow: int = 20,
        macd_signal: int = 8,
        # Bollinger parameters
        boll_window: int = 20,
        boll_std: float = 2.0,
        # Grid parameters
        grid_min_change_pct: float = 0.0,
    ) -> dict:
        """Run all strategies and compare results.

        Args:
            code: ETF/stock code
            hist_df: Historical data with columns [date, close]
            initial_capital: Starting capital (default from config)
            reserve_cash_ratio: Reserve cash ratio (protection red line)
            buy_allocation_ratio: Single buy allocation ratio (Grid strategy only)
            macd_fast: MACD fast EMA period
            macd_slow: MACD slow EMA period
            macd_signal: MACD signal EMA period
            boll_window: Bollinger band middle line period
            boll_std: Bollinger band standard deviation multiplier
            grid_min_change_pct: Grid strategy minimum price change threshold

        Returns:
            dict with keys:
            - code: str -- the code that was backtested
            - results: dict[str, dict] -- per-strategy backtest results
            - summary: list[dict] -- comparison table rows
            - curves: dict[str, list[float]] -- NAV curves per strategy
        """
        strategies = {
            "MACD": MACDStrategy(
                fast_period=macd_fast,
                slow_period=macd_slow,
                signal_period=macd_signal,
            ),
            "Bollinger": BollingerStrategy(
                window=boll_window,
                num_std=boll_std,
            ),
            "Grid": GridStrategy(
                min_change_pct=grid_min_change_pct,
            ),
            "Hold": HoldStrategy(),
        }

        results = {}
        summary = []
        curves = {}

        for name, strategy in strategies.items():
            try:
                signals = strategy.generate_signals(hist_df)

                if name == "Grid":
                    # 网格策略：使用用户配置的单次买入比例
                    strategy_buy_ratio = buy_allocation_ratio
                else:
                    # MACD/布林带策略：每次买入使用保护红线外的全部可用资金
                    # buy_ratio=1.0 表示用满可用额度（总资金 - 保护红线）
                    strategy_buy_ratio = 1.0

                result = self.engine.run_single(
                    code=code,
                    signals=signals,
                    initial_capital=initial_capital,
                    reserve_cash_ratio=reserve_cash_ratio,
                    buy_allocation_ratio=strategy_buy_ratio,
                )

                if "error" in result:
                    logger.warning(f"Strategy {name} failed: {result['error']}")
                    continue

                results[name] = result

                # Extract summary metrics
                total_commission = result.get("total_commission", 0)
                total_transfer_fee = result.get("total_transfer_fee", 0)
                total_slippage = result.get("total_slippage", 0)
                total_fees = round(total_commission + total_transfer_fee + total_slippage, 2)

                summary.append({
                    "strategy": name,
                    "annual_return": result.get("annual_return", 0),
                    "max_drawdown": result.get("max_drawdown", 0),
                    "sharpe_ratio": result.get("sharpe_ratio", 0),
                    "sortino_ratio": result.get("sortino_ratio", 0),
                    "calmar_ratio": result.get("calmar_ratio", 0),
                    "win_rate": result.get("win_rate", 0),
                    "total_trades": result.get("total_trades", 0),
                    "total_commission": total_commission,
                    "total_transfer_fee": total_transfer_fee,
                    "total_sh_transfer_fee": result.get("total_sh_transfer_fee", 0),
                    "total_slippage": total_slippage,
                    "total_fees": total_fees,
                })

                # Extract time-indexed NAV curve (归一化到起始值=1.0)
                pv = result.get("portfolio_values")
                if pv is not None and isinstance(pv, pd.DataFrame) and not pv.empty:
                    values = pv["portfolio_value"].tolist()
                    dates = [str(d) for d in pv.index.to_pydatetime().tolist()]
                    start_val = values[0] if values[0] > 0 else 1.0
                    curves[name] = [[dates[i], values[i] / start_val] for i in range(len(values))]

            except Exception as e:
                logger.error(f"Strategy {name} error: {e}")

        return {
            "code": code,
            "results": results,
            "summary": summary,
            "curves": curves,
        }
