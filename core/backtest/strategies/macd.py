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

        return df[["date", "signal", "close"]].rename(columns={"close": "price"})
