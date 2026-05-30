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
