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

        return df[["date", "signal", "close"]].rename(columns={"close": "price"})
