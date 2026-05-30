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

        return df[["date", "signal", "close"]].rename(columns={"close": "price"})
