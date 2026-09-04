"""ETF data pool with ranking, T+0 identification, and industry classification."""

import time
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Optional
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.etf_pool.classifier import classify_etf, INDUSTRIES, INDUSTRY_CATEGORIES


# T+0 ETF identification rules
# Cross-border ETFs (QDII) and money market ETFs support T+0 trading
_T0_CODES = {
    # Cross-border ETFs tracking foreign indices
    "159920",  # 恒生ETF
    "513050",  # 中概互联网ETF
    "513100",  # 纳指ETF
    "513180",  # 恒生科技ETF
    "513300",  # 标普500ETF
    "513500",  # 标普500ETF
    "513520",  # 日经ETF
    "513600",  # 恒生国企ETF
    "513800",  # 日经225ETF
    "513880",  # 日经ETF
    "513900",  # 恒生ETF
    "513000",  # 恒生ETF
    "513010",  # 恒生ETF
    "513030",  # 恒生ETF
    "513060",  # 恒生ETF
    "513080",  # 恒生ETF
    "513090",  # 恒生ETF
    "513120",  # 纳指ETF
    "513140",  # 纳指ETF
    "513160",  # 纳指ETF
    "513200",  # 恒生ETF
    "513220",  # 恒生ETF
    "513240",  # 恒生ETF
    "513260",  # 恒生ETF
    "513280",  # 恒生ETF
    "513320",  # 标普500ETF
    "513340",  # 标普500ETF
    "513360",  # 标普500ETF
    "513380",  # 标普500ETF
    "513540",  # 日经ETF
    "513560",  # 日经ETF
    "513580",  # 日经ETF
    "513620",  # 恒生国企ETF
    "513640",  # 恒生国企ETF
    "513660",  # 恒生国企ETF
    "513680",  # 恒生国企ETF
    "513700",  # 恒生国企ETF
    "513720",  # 恒生国企ETF
    "513740",  # 恒生国企ETF
    "513760",  # 恒生国企ETF
    "513780",  # 恒生国企ETF
    "513820",  # 日经225ETF
    "513840",  # 日经225ETF
    "513860",  # 日经225ETF
    "513920",  # 恒生ETF
    "513940",  # 恒生ETF
    "513960",  # 恒生ETF
    "513980",  # 恒生ETF
    # Money market ETFs (also T+0)
    "511990",  # 华宝添益
    "511880",  # 银华日利
    "511660",  # 建信添益
    "511680",  # 安信保证金
    "511700",  # 场内货币
    "511800",  # 易方达货币
    "511810",  # 南方理财
    "511820",  # 华泰货币
    "511830",  # 华安货币
    "511840",  # 博时货币
    "511850",  # 广发货币
    "511860",  # 工银货币
    "511870",  # 中银货币
    "511890",  # 交银货币
    "511900",  # 兴业货币
    "511910",  # 民生货币
    "511920",  # 光大货币
    "511930",  # 华夏货币
    "511940",  # 招商货币
    "511950",  # 嘉实货币
    "511960",  # 大成货币
    "511970",  # 国泰货币
    "511980",  # 鹏华货币
}


def _classify_etf_market(code: str) -> str:
    """Classify ETF market based on code.

    Rules:
    - 5-digit numeric → 港股
    - Contains letters → 美股
    - 688 prefix → 科创板
    - Default → A股

    Args:
        code: ETF/stock code string

    Returns:
        Market name: '港股', '美股', '科创板', or 'A股'
    """
    code = str(code).strip()
    # 5-digit numeric → 港股
    if code.isdigit() and len(code) == 5:
        return "港股"
    # Contains letters → 美股
    if any(c.isalpha() for c in code):
        return "美股"
    # 688 prefix → 科创板
    if code.startswith("688"):
        return "科创板"
    # Default → A股
    return "A股"


def _is_t0_etf(name: str, code: str) -> bool:
    """Check if an ETF supports T+0 trading by name and code.

    T+0 ETFs include:
    - Cross-border ETFs (QDII) tracking foreign indices
    - Money market ETFs
    - Commodity ETFs (gold, oil, etc.)

    Checks name for keywords: 货币, 跨境, 商品, 黄金, 原油
    Also checks the hardcoded _T0_CODES set.

    Args:
        name: ETF name (e.g., "纳指ETF")
        code: ETF code (e.g., "513100")

    Returns:
        True if ETF supports T+0 trading
    """
    name = str(name)
    code = str(code).strip()

    # Check hardcoded code set
    if code in _T0_CODES:
        return True

    # Check name for T+0 keywords
    t0_keywords = [
        "货币", "跨境", "商品", "黄金", "原油",
        "纳指", "标普", "恒生", "日经", "德国", "法国",
        "英国", "美国", "QDII", "添益", "日利",
        "保证金", "交易货币",
    ]
    return any(kw in name for kw in t0_keywords)


def is_t0_etf(code: str) -> bool:
    """Check if an ETF supports T+0 trading.

    T+0 ETFs include:
    - Cross-border ETFs (QDII) tracking foreign indices
    - Money market ETFs

    Args:
        code: ETF code (e.g., "513100")

    Returns:
        True if ETF supports T+0 trading
    """
    code = str(code).strip()
    return code in _T0_CODES


def is_t0_etf_by_name(name: str) -> bool:
    """Check if an ETF supports T+0 trading by name.

    Args:
        name: ETF name (e.g., "纳指ETF")

    Returns:
        True if ETF supports T+0 trading
    """
    t0_keywords = [
        "纳指", "标普", "恒生", "日经", "德国", "法国",
        "英国", "美国", "跨境", "QDII", "货币", "添益",
        "日利", "保证金", "交易货币",
    ]
    return any(kw in name for kw in t0_keywords)


class ETFPool:
    """ETF data pool with ranking and T+0 identification."""

    def __init__(self, config: PoolConfig, rate_limiter: RateLimiter):
        """Initialize ETF pool.

        Args:
            config: Pool configuration
            rate_limiter: Rate limiter instance
        """
        self.config = config
        self.rate_limiter = rate_limiter
        self._cache: Optional[pd.DataFrame] = None
        self._cache_time: float = 0
        self._daily_cache_dir = Path("database/daily_cache")
        self._daily_cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_daily_cache_path(self) -> Path:
        """获取今日缓存文件路径"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self._daily_cache_dir / f"etf_pool_{today}.parquet"

    def _load_daily_cache(self) -> Optional[pd.DataFrame]:
        """从本地文件加载今日数据"""
        cache_path = self._get_daily_cache_path()
        if cache_path.exists():
            try:
                df = pd.read_parquet(cache_path)
                logger.info(f"ETF pool: 从本地缓存加载 {len(df)} 只ETF ({cache_path.name})")
                return df
            except Exception as e:
                logger.warning(f"ETF pool: 加载本地缓存失败: {e}")
        return None

    def _save_daily_cache(self, df: pd.DataFrame):
        """保存今日数据到本地文件"""
        cache_path = self._get_daily_cache_path()
        try:
            df.to_parquet(cache_path, index=False)
            logger.info(f"ETF pool: 已保存到本地 {cache_path}")
        except Exception as e:
            logger.warning(f"ETF pool: 保存本地缓存失败: {e}")
    def _load_latest_daily_cache(self) -> Optional[pd.DataFrame]:
        """加载最新的每日缓存（当今日缓存不存在时回退）"""
        try:
            files = sorted(self._daily_cache_dir.glob('etf_pool_*.parquet'), reverse=True)
            for path in files:
                try:
                    df = pd.read_parquet(path)
                    if not df.empty:
                        logger.info(f"ETF pool: 从最新缓存加载 {len(df)} 只ETF ({path.name})")
                        return df
                except Exception:
                    continue
        except Exception:
            pass
        return None

    def fetch_top_etfs(self, n: int = 0, force_refresh: bool = False) -> pd.DataFrame:
        """Fetch top N ETFs by daily change percentage.

        Args:
            n: Number of top ETFs to return (default: use config.etf_top_n)
            force_refresh: Force refresh even if cache is valid

        Returns:
            DataFrame with top N ETFs, sorted by change_pct descending.
            Columns: code, name, close, change_pct, volume_amount,
                     turnover_rate, industry, market, is_t0
        """
        # Check memory cache
        if not force_refresh and self._is_cache_valid():
            logger.info(f"ETF pool: returning cached data ({len(self._cache)} ETFs)")
            return self._cache

        # Check daily file cache (今日数据已保存则直接加载)
        if not force_refresh:
            daily_cache = self._load_daily_cache()
            if daily_cache is not None and not daily_cache.empty:
                self._cache = daily_cache
                self._cache_time = time.time()
                return daily_cache

            latest_cache = self._load_latest_daily_cache()
            if latest_cache is not None and not latest_cache.empty:
                self._cache = latest_cache
                self._cache_time = time.time()
                return latest_cache

        # Import provider here to avoid circular imports
        from core.data.astock.provider import get_data_provider

        provider = get_data_provider()

        # Rate limit
        if not self.rate_limiter.acquire():
            logger.error("ETF pool: rate limiter timeout")
            return pd.DataFrame()

        # Fetch all ETF spot data
        logger.info("ETF pool: fetching all ETF spot data...")
        df = provider.get_etf_spot()

        # Prefetch store fallback
        if df.empty:
            try:
                from core.data.prefetch.store import get_prefetch_store
                _store = get_prefetch_store()
                _cached = _store.get('etf_spot')
                if _cached is not None and not _cached.empty:
                    df = _cached
                    logger.info(f"ETF pool: loaded {len(df)} rows from prefetch store")
            except Exception as _e:
                logger.warning(f"ETF pool: prefetch store fallback failed: {_e}")

        if df.empty:
            logger.error("ETF pool: failed to fetch ETF data")
            return pd.DataFrame()

        # Normalize cached Chinese column names if present
        _cn_map={
            "代码":"code","名称":"name","最新价":"current_price",
            "涨跌额":"change_amt","涨跌幅":"change_pct",
            "成交量":"volume","成交额":"amount",
            "开盘价":"open","今开":"open","最高价":"high","最高":"high",
            "最低价":"low","最低":"low","昨收":"close",
            "买入":"buy_price","卖出":"sell_price",
            "换手率":"turn_over_rate"
        };
        _rename={};
        for _cn,_en in _cn_map.items():
            if _cn in df.columns and _en not in df.columns:
                _rename[_cn]=_en;
        if _rename:
            df=df.rename(columns=_rename);

        # Ensure required columns exist
        required_cols = ["code", "name", "change_pct"]
        for col in required_cols:
            if col not in df.columns:
                logger.error(f"ETF pool: missing column {col}")
                return pd.DataFrame()

        # Clean and convert change_pct to numeric
        df["change_pct"] = pd.to_numeric(df["change_pct"], errors="coerce").fillna(0)

        # Ensure 'close' column exists (map from current_price if needed)
        if "close" not in df.columns:
            if "current_price" in df.columns:
                df["close"] = pd.to_numeric(df["current_price"], errors="coerce")
            else:
                df["close"] = None

        # Ensure 'volume_amount' column exists (map from amount/volume)
        if "volume_amount" not in df.columns:
            if "amount" in df.columns:
                df["volume_amount"] = pd.to_numeric(df["amount"], errors="coerce")
            elif "volume" in df.columns:
                df["volume_amount"] = pd.to_numeric(df["volume"], errors="coerce")
            else:
                df["volume_amount"] = None

        # Ensure 'turnover_rate' column exists
        if "turnover_rate" not in df.columns:
            if "turn_over_rate" in df.columns:
                df["turnover_rate"] = pd.to_numeric(df["turn_over_rate"], errors="coerce")
            else:
                df["turnover_rate"] = None

        # Sort by change_pct descending and take top N
        top_n = n if n > 0 else self.config.etf_top_n
        df = df.sort_values("change_pct", ascending=False).head(top_n)

        # Add market classification
        df["market"] = df["code"].apply(_classify_etf_market)

        # Add T+0 flag (using combined name + code check)
        df["is_t0"] = df.apply(
            lambda row: _is_t0_etf(row.get("name", ""), row["code"]),
            axis=1
        )

        # Add industry classification
        df["industry"] = ""
        df["sub_industry"] = ""
        for idx, row in df.iterrows():
            name = str(row.get("name", ""))
            code = str(row.get("code", ""))
            industry, sub_industry = classify_etf(name, code)
            df.at[idx, "industry"] = industry
            df.at[idx, "sub_industry"] = sub_industry

        # Add fetch timestamp
        df["fetch_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Reset index
        df = df.reset_index(drop=True)

        # Update cache
        self._cache = df
        self._cache_time = time.time()

        # 保存到本地每日缓存
        self._save_daily_cache(df)

        logger.info(f"ETF pool: fetched {len(df)} top ETFs")
        return df

    def _is_cache_valid(self) -> bool:
        """Check if cache is still valid."""
        if self._cache is None:
            return False
        return (time.time() - self._cache_time) < self.config.cache_ttl_seconds

    def get_cache_info(self) -> dict:
        """Get cache information."""
        return {
            "cached": self._cache is not None,
            "cache_size": len(self._cache) if self._cache is not None else 0,
            "cache_age_seconds": time.time() - self._cache_time if self._cache_time > 0 else 0,
            "cache_ttl": self.config.cache_ttl_seconds,
        }
