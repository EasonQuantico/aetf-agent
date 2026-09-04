"""Grid trading strategy.

Rules:
- Divide the price range into N equal grid levels
- Buy when price crosses below a grid level (accumulate)
- Sell when price crosses above a grid level (take profit)
- min_change_pct filters out small oscillations near grid boundaries
"""

import pandas as pd
import numpy as np


class GridStrategy:
    """Grid trading strategy for backtesting.

    The grid is set up around a center price (the first closing price),
    with grid spacing determined by the price range and number of grids.
    """

    def __init__(
        self,
        num_grids: int = 10,
        grid_range_pct: float = 0.20,
        min_change_pct: float = 0.0,
    ):
        """
        Args:
            num_grids: Number of grid levels (default 10)
            grid_range_pct: Price range as percentage from center (default 20%)
                e.g., 0.20 means grid covers center +/- 20%
            min_change_pct: Minimum price change ratio from last trade to
                trigger a new signal (default 0 = disabled). Filters out
                small oscillations near grid boundaries.
                e.g., 0.03 means 3% change required.
        """
        self.num_grids = max(2, num_grids)
        self.grid_range_pct = max(0.05, min(0.50, grid_range_pct))
        self.min_change_pct = max(0.0, min(0.20, min_change_pct))

    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals based on grid levels.

        Args:
            hist_df: DataFrame with columns [date, close] (sorted by date ascending)

        Returns:
            DataFrame with columns [date, signal, price]
        """
        df = hist_df.copy()
        df = df.sort_values("date").reset_index(drop=True)

        close = df["close"].astype(float)

        # Center price: first closing price
        center = close.iloc[0]

        # Grid boundaries
        lower = center * (1 - self.grid_range_pct)
        upper = center * (1 + self.grid_range_pct)

        # Create grid levels
        grid_levels = np.linspace(lower, upper, self.num_grids + 1)

        df["signal"] = "hold"

        prev_level_idx = None
        last_trade_price = None  # Track last trade price for threshold

        for i in range(len(df)):
            price = close.iloc[i]

            # Find current grid level index
            level_idx = int(np.digitize(price, grid_levels))
            level_idx = max(0, min(self.num_grids, level_idx))

            if prev_level_idx is not None:
                signal = None
                if level_idx < prev_level_idx:
                    signal = "buy"
                elif level_idx > prev_level_idx:
                    signal = "sell"

                if signal is not None:
                    # Apply min_change_pct threshold filter
                    if self.min_change_pct > 0 and last_trade_price is not None:
                        change = abs(price - last_trade_price) / last_trade_price
                        if change < self.min_change_pct:
                            signal = None  # Skip - not enough change

                    if signal is not None:
                        df.iloc[i, df.columns.get_loc("signal")] = signal
                        last_trade_price = price

            prev_level_idx = level_idx

        return df[["date", "signal", "close"]].rename(columns={"close": "price"})
