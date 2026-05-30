#!/usr/bin/env python3
"""Data pool integration script.

Usage:
    python run_data_pool.py                    # Run with default settings
    python run_data_pool.py --etf-top-n 50     # Custom ETF top N
    python run_data_pool.py --stock-min-repeat 5  # Custom stock repeat count
"""

import argparse
import sys
from pathlib import Path
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.pool.etf_pool import ETFPool
from core.data.pool.stock_pool import StockPool
from core.data.pool.exporter import ExcelExporter


def main():
    parser = argparse.ArgumentParser(description="Data pool for ETF and Stock analysis")
    parser.add_argument("--etf-top-n", type=int, default=100, help="Top N ETFs (1-100)")
    parser.add_argument("--stock-min-repeat", type=int, default=3, help="Minimum stock repeat count (>=3)")
    parser.add_argument("--rate-limit", type=float, default=1.0, help="Rate limit delay (seconds)")
    parser.add_argument("--export-dir", type=str, default="exports", help="Export directory")
    parser.add_argument("--force-refresh", action="store_true", help="Force refresh cache")
    args = parser.parse_args()

    # Configure logging
    logger.remove()
    logger.add(sys.stderr, level="INFO")
    logger.add("logs/data_pool_{time}.log", rotation="1 day", retention="7 days")

    # Create configuration
    config = PoolConfig(
        etf_top_n=args.etf_top_n,
        stock_min_repeat=args.stock_min_repeat,
        rate_limit_delay=args.rate_limit,
        export_dir=Path(args.export_dir),
    )

    try:
        config.validate()
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        sys.exit(1)

    # Create components
    rate_limiter = RateLimiter(calls_per_second=1.0 / config.rate_limit_delay)
    etf_pool = ETFPool(config, rate_limiter)
    stock_pool = StockPool(config, rate_limiter)
    exporter = ExcelExporter(config)

    # Step 1: Fetch top ETFs
    logger.info(f"Step 1: Fetching top {config.etf_top_n} ETFs...")
    etf_df = etf_pool.fetch_top_etfs(force_refresh=args.force_refresh)

    if etf_df.empty:
        logger.error("Failed to fetch ETF data")
        sys.exit(1)

    logger.info(f"ETF pool: {len(etf_df)} ETFs fetched")
    logger.info(f"  T+0 ETFs: {etf_df['is_t0'].sum()}")
    logger.info(f"  Cache info: {etf_pool.get_cache_info()}")

    # Step 2: Export ETF pool
    logger.info("Step 2: Exporting ETF pool to Excel...")
    etf_file = exporter.export_etf_pool(etf_df)
    if etf_file:
        logger.info(f"ETF pool exported to: {etf_file}")

    # Step 3: Extract stocks from ETF holdings
    logger.info("Step 3: Extracting stocks from ETF holdings...")
    etf_codes = etf_df["code"].tolist()

    # Build ETF metadata for industry classification
    etf_meta = {}
    for _, row in etf_df.iterrows():
        code = str(row.get("code", ""))
        etf_meta[code] = {
            "code": code,
            "name": str(row.get("name", "")),
            "industry": str(row.get("industry", "未分类")),
            "sub_industry": str(row.get("sub_industry", "未分类")),
        }

    stock_df = stock_pool.extract_stocks_from_etfs(etf_codes, etf_meta=etf_meta, force_refresh=args.force_refresh)

    if stock_df.empty:
        logger.warning("No stocks extracted (may need network access)")
    else:
        logger.info(f"Stock pool: {len(stock_df)} stocks extracted")
        logger.info(f"  Market distribution:")
        for market, count in stock_df["market"].value_counts().items():
            logger.info(f"    {market}: {count}")
        logger.info(f"  Cache info: {stock_pool.get_cache_info()}")

        # Step 4: Export stock pool
        logger.info("Step 4: Exporting stock pool to Excel...")
        stock_file = exporter.export_stock_pool(stock_df)
        if stock_file:
            logger.info(f"Stock pool exported to: {stock_file}")

    logger.info("Data pool completed successfully!")


if __name__ == "__main__":
    main()
