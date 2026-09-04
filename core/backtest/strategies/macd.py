"""MACD trading strategy with configurable parameters.

Standard MACD:
  - MACD line = EMA(fast) - EMA(slow)
  - Signal line = EMA(MACD line, signal_period)
  - Buy when MACD crosses above signal (golden cross)
  - Sell when MACD crosses below signal (death cross)

Preset configurations:
  - Short-term:  fast=6,  slow=13, signal=5
  - Default:     fast=10, slow=20, signal=8
  - Long-term:   fast=24, slow=52, signal=18
"""

import pandas as pd


class MACDStrategy:
    """MACD strategy for backtesting."""

    def __init__(
        self,
        fast_period: int = 10,
        slow_period: int = 20,
        signal_period: int = 8,
    ):
        """
        Args:
            fast_period: Fast EMA period (default 10)
            slow_period: Slow EMA period (default 20)
            signal_period: Signal EMA period (default 8)
        """
        self.fast_period = max(2, fast_period)
        self.slow_period = max(self.fast_period + 1, slow_period)
        self.signal_period = max(2, signal_period)

    def generate_signals(self, hist_df: pd.DataFrame) -> pd.DataFrame:
        """Generate buy/sell signals from MACD indicator.

        Args:
            hist_df: DataFrame with columns [date, close] (sorted by date ascending)

        Returns:
            DataFrame with columns [date, signal, price]
        """
        df = hist_df.copy()
        df = df.sort_values("date").reset_index(drop=True)

        close = df["close"].astype(float)

        # Calculate MACD components
        ema_fast = close.ewm(span=self.fast_period, adjust=False).mean()
        ema_slow = close.ewm(span=self.slow_period, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=self.signal_period, adjust=False).mean()

        df["macd"] = macd_line
        df["signal_line"] = signal_line

        # Drop rows where indicators aren't yet stable
        warmup = self.slow_period + self.signal_period
        df = df.iloc[warmup:].reset_index(drop=True)

        df["signal"] = "hold"

        # Golden cross: MACD crosses above signal line
        golden = (df["macd"] > df["signal_line"]) & (df["macd"].shift(1) <= df["signal_line"].shift(1))
        # Death cross: MACD crosses below signal line
        death = (df["macd"] < df["signal_line"]) & (df["macd"].shift(1) >= df["signal_line"].shift(1))

        df.loc[golden, "signal"] = "buy"
        df.loc[death, "signal"] = "sell"

        return df[["date", "signal", "close"]].rename(columns={"close": "price"})
