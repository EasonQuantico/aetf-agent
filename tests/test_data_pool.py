"""Tests for data pool module."""

import pytest
import pandas as pd
from pathlib import Path
from unittest.mock import Mock, patch

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.pool.etf_pool import ETFPool, is_t0_etf, is_t0_etf_by_name
from core.data.pool.stock_pool import StockPool, classify_market, is_science_board
from core.data.pool.exporter import ExcelExporter


class TestPoolConfig:
    """Test PoolConfig validation."""

    def test_default_config(self):
        config = PoolConfig()
        assert config.etf_top_n == 100
        assert config.stock_min_repeat == 3
        assert config.rate_limit_delay == 1.0

    def test_validate_etf_top_n(self):
        config = PoolConfig(etf_top_n=101)
        with pytest.raises(ValueError, match="etf_top_n must be between"):
            config.validate()

    def test_validate_stock_min_repeat(self):
        config = PoolConfig(stock_min_repeat=2)
        with pytest.raises(ValueError, match="stock_min_repeat must be >= 3"):
            config.validate()

    def test_valid_config(self):
        config = PoolConfig(etf_top_n=50, stock_min_repeat=5)
        assert config.validate() is True


class TestRateLimiter:
    """Test RateLimiter."""

    def test_acquire_success(self):
        limiter = RateLimiter(calls_per_second=10, burst_size=5)
        assert limiter.acquire(timeout=1) is True

    def test_get_stats(self):
        limiter = RateLimiter(calls_per_second=10, burst_size=5)
        stats = limiter.get_stats()
        assert "tokens_available" in stats
        assert "calls_last_minute" in stats


class TestT0Identification:
    """Test T+0 ETF identification."""

    def test_is_t0_etf_cross_border(self):
        assert is_t0_etf("513100") is True  # 纳指ETF
        assert is_t0_etf("159920") is True  # 恒生ETF

    def test_is_t0_etf_money_market(self):
        assert is_t0_etf("511990") is True  # 华宝添益
        assert is_t0_etf("511880") is True  # 银华日利

    def test_is_t0_etf_regular(self):
        assert is_t0_etf("510300") is False  # 沪深300ETF
        assert is_t0_etf("512480") is False  # 半导体ETF

    def test_is_t0_etf_by_name(self):
        assert is_t0_etf_by_name("纳指ETF") is True
        assert is_t0_etf_by_name("恒生科技ETF") is True
        assert is_t0_etf_by_name("货币ETF") is True
        assert is_t0_etf_by_name("半导体ETF") is False


class TestMarketClassification:
    """Test market classification."""

    def test_classify_a_share(self):
        assert classify_market("600036") == "A"
        assert classify_market("000001") == "A"
        assert classify_market("300001") == "A"

    def test_classify_hk(self):
        assert classify_market("00700") == "HK"
        assert classify_market("01810") == "HK"

    def test_classify_us(self):
        assert classify_market("AAPL") == "US"
        assert classify_market("TSLA") == "US"

    def test_is_science_board(self):
        assert is_science_board("688981") is True
        assert is_science_board("600036") is False


class TestExcelExporter:
    """Test Excel exporter."""

    def test_export_etf_pool(self, tmp_path):
        config = PoolConfig(export_dir=tmp_path)
        exporter = ExcelExporter(config)

        df = pd.DataFrame({
            "code": ["510300", "513100"],
            "name": ["沪深300ETF", "纳指ETF"],
            "change_pct": [1.5, 2.3],
            "current_price": [4.9, 1.2],
            "is_t0": [False, True],
        })

        filepath = exporter.export_etf_pool(df, "test_etf.xlsx")
        assert filepath is not None
        assert filepath.exists()

    def test_export_stock_pool(self, tmp_path):
        config = PoolConfig(export_dir=tmp_path)
        exporter = ExcelExporter(config)

        df = pd.DataFrame({
            "stock_code": ["600036", "01810", "AAPL"],
            "stock_name": ["招商银行", "小米集团", "Apple"],
            "market": ["A", "HK", "US"],
            "count": [5, 3, 4],
            "is_science_board": [False, False, False],
        })

        filepath = exporter.export_stock_pool(df, "test_stock.xlsx")
        assert filepath is not None
        assert filepath.exists()

    def test_export_empty_dataframe(self, tmp_path):
        config = PoolConfig(export_dir=tmp_path)
        exporter = ExcelExporter(config)

        df = pd.DataFrame()
        filepath = exporter.export_etf_pool(df)
        assert filepath is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
