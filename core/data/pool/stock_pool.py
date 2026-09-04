"""Stock data pool with market classification, industry classification, and repeat filtering."""

import time
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict
from loguru import logger

from core.data.pool.config import PoolConfig
from core.data.pool.rate_limiter import RateLimiter
from core.data.etf_pool.classifier import classify_etf, INDUSTRIES, INDUSTRY_CATEGORIES


# 基于股票名称的行业分类
_NAME_INDUSTRY_MAP = {
    # 银行
    "银行": "银行", "工商": "银行", "建设": "银行", "农业": "银行", "中国银行": "银行",
    "招商银行": "银行", "兴业": "银行", "民生": "银行", "浦发": "银行", "光大": "银行",
    "交通银行": "银行", "邮储": "银行", "中信银行": "银行", "平安银行": "银行",
    # 保险
    "保险": "保险", "人寿": "保险", "平安": "保险", "太保": "保险", "新华保险": "保险",
    # 券商
    "证券": "券商", "中信证券": "券商", "国泰君安": "券商", "华泰": "券商", "海通": "券商",
    # 白酒/食品
    "茅台": "白酒", "五粮液": "白酒", "泸州": "白酒", "汾酒": "白酒", "洋河": "白酒",
    "伊利": "食品饮料", "蒙牛": "食品饮料", "海天": "食品饮料", "中炬高新": "食品饮料",
    # 医药
    "医药": "医药", "药业": "医药", "生物": "医药", "医疗": "医药", "制药": "医药",
    "恒瑞": "医药", "迈瑞": "医药", "药明": "医药", "片仔癀": "医药", "云南白药": "医药",
    # 新能源
    "宁德": "新能源", "比亚迪": "新能源", "隆基": "新能源", "阳光电源": "新能源",
    "通威": "新能源", "亿纬锂能": "新能源", "赣锋锂业": "新能源",
    # 汽车
    "汽车": "汽车", "长城": "汽车", "长安": "汽车", "广汽": "汽车", "上汽": "汽车",
    # 地产
    "地产": "房地产", "万科": "房地产", "保利": "房地产", "碧桂园": "房地产",
    # 科技/半导体
    "芯片": "半导体", "半导体": "半导体", "集成电路": "半导体", "中芯": "半导体",
    "科技": "科技", "软件": "软件", "信息": "信息技术",
    # 家电
    "格力": "家电", "美的": "家电", "海尔": "家电", "家电": "家电",
    # 石油石化
    "石油": "石油石化", "石化": "石油石化", "中石油": "石油石化", "中石化": "石油石化",
    # 钢铁
    "钢铁": "钢铁", "宝钢": "钢铁", "鞍钢": "钢铁",
    # 煤炭
    "煤炭": "煤炭", "煤业": "煤炭", "神华": "煤炭",
    # 电力
    "电力": "电力", "电网": "电力", "国电": "电力", "华能": "电力",
    # 通信
    "通信": "通信", "移动": "通信", "联通": "通信", "电信": "通信",
    # 航空
    "航空": "航空", "国航": "航空", "南航": "航空", "东航": "航空",
    # 房地产
    "置业": "房地产", "置地": "房地产", "房产": "房地产",
}


def _classify_industry_by_name(name: str) -> str:
    """根据股票名称推断行业"""
    if not name:
        return ""
    for keyword, industry in _NAME_INDUSTRY_MAP.items():
        if keyword in name:
            return industry
    return ""


# Market classification rules
def classify_market(code: str) -> str:
    """Classify stock market based on code.

    Args:
        code: Stock code

    Returns:
        Market type: "A" (A-share), "HK" (Hong Kong), "US" (US)
    """
    code = str(code).strip()

    # US: contains letters (e.g., AAPL, TSLA)
    if any(c.isalpha() for c in code):
        return "US"

    # Hong Kong: 5 digits (e.g., 00700)
    # Note: HK stocks use 5-digit codes, A-share uses 6-digit codes
    if len(code) == 5 and code[0] == "0":
        return "HK"

    # A-share (Science and Technology Innovation Board): starts with 688
    if code.startswith("688"):
        return "A"

    # A-share: 6 digits starting with 0, 3, 6
    if len(code) == 6 and code[0] in ("0", "3", "6"):
        return "A"

    # Default to A-share
    return "A"


def is_science_board(code: str) -> bool:
    """Check if stock is on Science and Technology Innovation Board (科创板).

    Args:
        code: Stock code

    Returns:
        True if stock is on Science and Technology Innovation Board
    """
    code = str(code).strip()
    return code.startswith("688")


class StockPool:
    """Stock data pool with market classification and repeat filtering."""

    def __init__(self, config: PoolConfig, rate_limiter: RateLimiter):
        """Initialize stock pool.

        Args:
            config: Pool configuration
            rate_limiter: Rate limiter instance
        """
        self.config = config
        self.rate_limiter = rate_limiter
        self._cache: Optional[pd.DataFrame] = None
        self._cache_time: float = 0
        self._provider = None  # Lazy-loaded data provider
        self._progress_callback = None  # 进度回调函数
        self._daily_cache_dir = Path("database/daily_cache")
        self._daily_cache_dir.mkdir(parents=True, exist_ok=True)

    def _get_daily_cache_path(self, etf_count: int) -> Path:
        """获取今日缓存文件路径"""
        today = datetime.now().strftime("%Y-%m-%d")
        return self._daily_cache_dir / f"stock_pool_{today}_{etf_count}etfs.parquet"

    def _load_latest_daily_cache_any(self) -> Optional[pd.DataFrame]:
        """Load the newest stock_pool daily cache regardless of etf_count."""
        try:
            files = sorted(self._daily_cache_dir.glob('stock_pool_*.parquet'), reverse=True)
            for path in files:
                try:
                    df = pd.read_parquet(path)
                    if not df.empty:
                        logger.info(f"Stock pool: 从最新缓存加载 {len(df)} 只个股 ({path.name})")
                        return df
                except Exception:
                    continue
        except Exception:
            pass
        return None
    def _load_daily_cache(self, etf_count: int) -> Optional[pd.DataFrame]:
        """从本地文件加载今日数据"""
        cache_path = self._get_daily_cache_path(etf_count)
        if cache_path.exists():
            try:
                df = pd.read_parquet(cache_path)
                logger.info(f"Stock pool: 从本地缓存加载 {len(df)} 只个股 ({cache_path.name})")
                return df
            except Exception as e:
                logger.warning(f"Stock pool: 加载本地缓存失败: {e}")
        return None

    def _save_daily_cache(self, df: pd.DataFrame, etf_count: int):
        """保存今日数据到本地文件"""
        cache_path = self._get_daily_cache_path(etf_count)
        try:
            df.to_parquet(cache_path, index=False)
            logger.info(f"Stock pool: 已保存到本地 {cache_path}")
        except Exception as e:
            logger.warning(f"Stock pool: 保存本地缓存失败: {e}")

    def _classify_stock_market(self, code: str) -> str:
        """Classify stock market with Chinese labels.

        Rules:
            - 5-digit numeric → 港股
            - Contains letters → 美股
            - 688 prefix → 科创板
            - Other 6-digit → A股 (default)

        Args:
            code: Stock code

        Returns:
            Market type string in Chinese: "港股", "美股", "科创板", "A股"
        """
        code = str(code).strip()

        # US: contains letters (e.g., AAPL, TSLA)
        if any(c.isalpha() for c in code):
            return "美股"

        # Hong Kong: 5 digits (e.g., 00700)
        if len(code) == 5 and code.isdigit():
            return "港股"

        # Science and Technology Innovation Board (科创板): 688 prefix
        if code.startswith("688"):
            return "科创板"

        # Default: A-share (6-digit)
        return "A股"

    def _get_stock_industry(self, code: str, etf_meta: Dict) -> tuple:
        """Get stock industry from ETF source or provider fallback.

        Args:
            code: Stock code
            etf_meta: Dictionary mapping ETF code to its metadata

        Returns:
            Tuple of (industry, sub_industry)
        """
        # Try to get industry from the stock's source ETF
        # This is handled in extract_stocks_from_etfs via etf_list
        # Here we provide a provider-based fallback
        try:
            provider = self._get_provider()
            if provider is None:
                return ("未分类", "未分类")

            # Try stock_individual_info_em for industry info
            import akshare as ak
            result = provider._call_with_timeout(
                ak.stock_individual_info_em, symbol=code, _timeout=10
            )
            if result is not None and not result.empty:
                info = {}
                for _, row in result.iterrows():
                    key = str(row.iloc[0]).strip()
                    val = row.iloc[1]
                    if "行业" in key:
                        info["industry"] = str(val)
                    elif "板块" in key:
                        info["sub_industry"] = str(val)
                if info.get("industry"):
                    return (info["industry"], info.get("sub_industry", "未分类"))
        except Exception:
            pass

        return ("未分类", "未分类")

    def _get_provider(self):
        """Lazy-load data provider."""
        if self._provider is None:
            from core.data.astock.provider import get_data_provider
            self._provider = get_data_provider()
        return self._provider

    def _apply_min_repeat_filter(self, df: pd.DataFrame, source: str) -> pd.DataFrame:
        """缓存数据按当前请求的 min_repeat 重新过滤.

        缓存保存时使用的是保存时刻的 min_repeat, 与本次请求可能不同:
        - 请求值更高 → 缓存含不符合项, 必须过滤 (否则泄漏低重复个股)
        - 请求值更低 → 缓存已丢失低重复项无法恢复, 原样返回
        """
        try:
            min_repeat = int(self.config.stock_min_repeat)
        except Exception:
            return df
        if min_repeat <= 1 or df.empty:
            return df
        # 新鲜拉取路径内部列为 count; 缓存(内存/parquet)保存的是重命名后的 repeat_count
        if "count" in df.columns:
            count_col = "count"
        elif "repeat_count" in df.columns:
            count_col = "repeat_count"
        else:
            return df
        filtered = df[df[count_col] >= min_repeat]
        dropped = len(df) - len(filtered)
        if dropped > 0:
            logger.info(
                f"Stock pool: cache({source}) re-filtered by min_repeat="
                f"{min_repeat}, dropped {dropped}/{len(df)} stocks"
            )
        return filtered.reset_index(drop=True)

    def extract_stocks_from_etfs(self, etf_codes: List[str], etf_meta: Dict = None, force_refresh: bool = False) -> pd.DataFrame:
        """Extract stocks from ETF holdings, filter by repeat count.

        Args:
            etf_codes: List of ETF codes to analyze
            etf_meta: Dictionary mapping ETF code to its metadata (industry, sub_industry)
            force_refresh: Force refresh even if cache is valid

        Returns:
            DataFrame with stocks that appear >= min_repeat times
        """
        # Check memory cache
        if not force_refresh and self._is_cache_valid():
            logger.info(f"Stock pool: returning cached data ({len(self._cache)} stocks)")
            return self._apply_min_repeat_filter(self._cache, "memory")

        # Check daily file cache
        if not force_refresh:
            etf_count = len(etf_codes)
            daily_cache = self._load_daily_cache(etf_count)
            if daily_cache is not None and not daily_cache.empty:
                self._cache = daily_cache
                self._cache_time = time.time()
                return self._apply_min_repeat_filter(daily_cache, "daily-file")

        # Import provider here to avoid circular imports
        from core.data.astock.provider import get_data_provider

        provider = get_data_provider()

        # Build ETF metadata if not provided
        if etf_meta is None:
            etf_meta = {}
            for etf_code in etf_codes:
                # Try to get from builtin pool first
                from core.data.astock.provider import _BUILTIN_ETF_POOL
                for etf in _BUILTIN_ETF_POOL:
                    if etf.get("code") == etf_code:
                        etf_meta[etf_code] = etf
                        break
                if etf_code not in etf_meta:
                    # Classify by name if available
                    etf_meta[etf_code] = {"code": etf_code, "industry": "未分类", "sub_industry": "未分类"}

        # Collect all holdings
        all_holdings = []
        total_etfs = len(etf_codes)

        # 快速失败护栏（2026-09-04 测试发现: 代理/网络故障时逐只耗尽超时,
        # 30+ 只 ETF 可挂起十几分钟, 无任何总量控制）
        # 1) 全局时间预算: 超过即停止拉取, 返回已获取的部分数据
        # 2) 连续失败熔断: 连续 N 次拉取失败判定网络不可用, 立即中止
        started = time.time()
        budget_seconds = 120.0
        consecutive_failures = 0
        max_consecutive_failures = 5

        for i, etf_code in enumerate(etf_codes):
            # 全局预算检查
            elapsed = time.time() - started
            if elapsed > budget_seconds:
                logger.warning(
                    f"Stock pool: fetch budget exhausted ({elapsed:.0f}s > "
                    f"{budget_seconds:.0f}s), stop at ETF {i + 1}/{total_etfs}, "
                    f"collected {len(all_holdings)} holdings"
                )
                break

            # 进度回调
            if self._progress_callback:
                self._progress_callback("stock_holdings", i + 1, total_etfs,
                                      f"获取ETF持仓: {i+1}/{total_etfs} ({etf_code})")

            # Rate limit
            if not self.rate_limiter.acquire():
                logger.warning(f"Stock pool: rate limiter timeout at ETF {i}")
                continue

            try:
                holdings = provider.get_etf_holdings(etf_code)
                if not holdings.empty:
                    holdings["etf_code"] = etf_code
                    all_holdings.append(holdings)
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
            except Exception as e:
                consecutive_failures += 1
                logger.debug(f"Stock pool: failed to get holdings for {etf_code}: {e}")

            # 连续失败熔断: 判定数据源不可用, 不再逐只耗尽超时
            if consecutive_failures >= max_consecutive_failures:
                logger.warning(
                    f"Stock pool: {consecutive_failures} consecutive failures, "
                    f"data source appears unreachable, abort remaining "
                    f"{total_etfs - i - 1} ETFs"
                )
                break

        if not all_holdings:
            fallback = self._load_latest_daily_cache_any()
            if fallback is not None:
                logger.warning("Stock pool: no holdings collected, using latest cached stock pool")
                return self._apply_min_repeat_filter(fallback, "latest-cache")
            logger.error("Stock pool: no holdings data collected")
            return pd.DataFrame()

        # Combine all holdings
        df = pd.concat(all_holdings, ignore_index=True)

        # Count stock occurrences
        stock_counts = df.groupby("stock_code").agg(
            stock_name=("stock_name", "first"),
            count=("stock_code", "size"),
            etf_list=("etf_code", lambda x: ",".join(sorted(set(x)))),
        ).reset_index()

        # Add weight sum if available
        if "weight" in df.columns:
            weight_sums = df.groupby("stock_code")["weight"].sum().reset_index()
            weight_sums.columns = ["stock_code", "weight_sum"]
            stock_counts = stock_counts.merge(weight_sums, on="stock_code", how="left")

        # Filter by minimum repeat count
        stock_counts = stock_counts[stock_counts["count"] >= self.config.stock_min_repeat]

        # Add market classification (Chinese labels)
        stock_counts["market"] = stock_counts["stock_code"].apply(self._classify_stock_market)
        stock_counts["is_science_board"] = stock_counts["stock_code"].apply(is_science_board)

        # Add industry classification (from source ETFs, with provider fallback)
        stock_counts["industry"] = ""
        stock_counts["sub_industry"] = ""
        for idx, row in stock_counts.iterrows():
            etf_list = str(row.get("etf_list", ""))
            industry_found = False
            if etf_list:
                # Use the first ETF's industry as the stock's industry
                first_etf = etf_list.split(",")[0].strip()
                if first_etf in etf_meta:
                    meta = etf_meta[first_etf]
                    ind = meta.get("industry", "")
                    sub_ind = meta.get("sub_industry", "")
                    if ind:
                        stock_counts.at[idx, "industry"] = ind
                        stock_counts.at[idx, "sub_industry"] = sub_ind
                        industry_found = True
            # Fallback: try provider lookup if no industry from ETF
            if not industry_found:
                # 先尝试从股票名称推断行业
                stock_name = str(row.get("stock_name", ""))
                ind_from_name = _classify_industry_by_name(stock_name)
                if ind_from_name:
                    stock_counts.at[idx, "industry"] = ind_from_name
                    stock_counts.at[idx, "sub_industry"] = ""
                else:
                    try:
                        ind, sub_ind = self._get_stock_industry(row["stock_code"], etf_meta)
                        stock_counts.at[idx, "industry"] = ind
                        stock_counts.at[idx, "sub_industry"] = sub_ind
                    except Exception:
                        stock_counts.at[idx, "industry"] = "其他"
                        stock_counts.at[idx, "sub_industry"] = ""

        # Sort by count descending
        stock_counts = stock_counts.sort_values("count", ascending=False).reset_index(drop=True)

        # Fetch stock quotes for detailed data
        logger.info(f"Stock pool: fetching quotes for {len(stock_counts)} stocks...")
        stock_counts = self._fetch_stock_quotes(stock_counts, provider)

        # Add fetch timestamp
        stock_counts["fetch_time"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Rename columns to match API contract
        stock_counts = stock_counts.rename(columns={
            "stock_code": "code",
            "stock_name": "name",
            "count": "repeat_count",
            "amount": "volume_amount",
        })

        # Update cache
        self._cache = stock_counts
        self._cache_time = time.time()

        # 保存到本地每日缓存
        self._save_daily_cache(stock_counts, len(etf_codes))

        logger.info(f"Stock pool: extracted {len(stock_counts)} stocks with >= {self.config.stock_min_repeat} repeats")
        return stock_counts

    def _fetch_stock_quotes(self, df: pd.DataFrame, provider) -> pd.DataFrame:
        """Fetch stock quotes for detailed data.

        Args:
            df: DataFrame with stock_code column
            provider: Data provider instance

        Returns:
            DataFrame with additional quote columns:
            - current_price, change_pct, volume, amount (existing)
            - close, turnover_rate (new)
        """
        # Initialize new columns
        df["current_price"] = None
        df["change_pct"] = None
        df["volume"] = None
        df["amount"] = None
        df["close"] = None
        df["turnover_rate"] = None

        total = len(df)
        current = 0
        for idx, row in df.iterrows():
            stock_code = row["stock_code"]
            current += 1

            # 进度回调
            if self._progress_callback:
                self._progress_callback("stock_quotes", current, total,
                                      f"获取行情: {current}/{total} ({stock_code})")

            # Rate limit
            if not self.rate_limiter.acquire():
                logger.warning(f"Stock pool: rate limiter timeout at stock {idx}")
                continue

            try:
                # Get stock quote
                quote = provider.get_stock_quote(stock_code)
                if quote and isinstance(quote, dict):
                    df.at[idx, "current_price"] = quote.get("current_price")
                    df.at[idx, "change_pct"] = quote.get("change_pct")
                    df.at[idx, "volume"] = quote.get("volume")
                    df.at[idx, "amount"] = quote.get("amount")
                    df.at[idx, "close"] = quote.get("close")
                    df.at[idx, "turnover_rate"] = quote.get("turn_over_rate")
            except Exception as e:
                logger.debug(f"Stock pool: failed to get quote for {stock_code}: {e}")

        # Convert to numeric
        for col in ["current_price", "change_pct", "volume", "amount", "close", "turnover_rate"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        return df

    def _fetch_stock_quotes_with_progress(self, df: pd.DataFrame, provider, progress_callback=None) -> pd.DataFrame:
        """Fetch stock quotes with progress callback.

        Args:
            df: DataFrame with stock_code column
            provider: Data provider instance
            progress_callback: Optional callback(task, current, total, message) for progress updates

        Returns:
            DataFrame with additional quote columns
        """
        # Initialize new columns
        df["current_price"] = None
        df["change_pct"] = None
        df["volume"] = None
        df["amount"] = None
        df["close"] = None
        df["turnover_rate"] = None

        total = len(df)
        current = 0

        # 快速失败护栏: 与 extract_stocks_from_etfs 相同的总量控制
        # (行情属"逐股增强"性质, 预算到点后返回部分增强结果即可)
        started = time.time()
        budget_seconds = 150.0
        consecutive_failures = 0
        max_consecutive_failures = 8

        for idx, row in df.iterrows():
            stock_code = row["stock_code"]
            current += 1

            # 全局预算检查
            if time.time() - started > budget_seconds:
                logger.warning(
                    f"Stock pool: quote budget exhausted "
                    f"({time.time() - started:.0f}s > {budget_seconds:.0f}s), "
                    f"stop at stock {current}/{total}"
                )
                break

            if progress_callback:
                progress_callback("stock_quotes", current, total,
                                f"获取行情: {current}/{total} ({stock_code})")

            # Rate limit
            if not self.rate_limiter.acquire():
                logger.warning(f"Stock pool: rate limiter timeout at stock {idx}")
                continue

            try:
                quote = provider.get_stock_quote(stock_code)
                if quote and isinstance(quote, dict):
                    df.at[idx, "current_price"] = quote.get("current_price")
                    df.at[idx, "change_pct"] = quote.get("change_pct")
                    df.at[idx, "volume"] = quote.get("volume")
                    df.at[idx, "amount"] = quote.get("amount")
                    df.at[idx, "close"] = quote.get("close")
                    df.at[idx, "turnover_rate"] = quote.get("turn_over_rate")
                    consecutive_failures = 0
                else:
                    consecutive_failures += 1
            except Exception as e:
                consecutive_failures += 1
                logger.debug(f"Stock pool: failed to get quote for {stock_code}: {e}")

            # 连续失败熔断
            if consecutive_failures >= max_consecutive_failures:
                logger.warning(
                    f"Stock pool: {consecutive_failures} consecutive quote "
                    f"failures, data source unreachable, abort remaining "
                    f"{total - current} stocks"
                )
                break

        # Convert to numeric
        for col in ["current_price", "change_pct", "volume", "amount", "close", "turnover_rate"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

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
