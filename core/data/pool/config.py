"""Data pool configuration."""

from dataclasses import dataclass
from pathlib import Path


@dataclass
class PoolConfig:
    """Configuration for data pool operations."""

    # ETF pool settings
    etf_top_n: int = 100  # Top N ETFs to fetch (max 100)

    # Stock pool settings
    stock_min_repeat: int = 3  # Minimum repeat count for stock inclusion

    # Rate limiting (seconds between API calls)
    rate_limit_delay: float = 1.0  # Default 1 second between calls
    rate_limit_batch_delay: float = 5.0  # Delay between batches

    # Output settings
    export_dir: Path = Path("exports")

    # Cache settings
    cache_ttl_seconds: int = 86400  # 24 hours

    def validate(self) -> bool:
        """Validate configuration values."""
        if not 1 <= self.etf_top_n <= 100:
            raise ValueError(f"etf_top_n must be between 1 and 100, got {self.etf_top_n}")
        if self.stock_min_repeat < 3:
            raise ValueError(f"stock_min_repeat must be >= 3, got {self.stock_min_repeat}")
        if self.rate_limit_delay < 0:
            raise ValueError(f"rate_limit_delay must be >= 0, got {self.rate_limit_delay}")
        return True
