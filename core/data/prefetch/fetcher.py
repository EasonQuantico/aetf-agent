"""盘前全量数据批量拉取器

在每个交易日早上一次性拉取全量数据，写入 PrefetchStore。
"""

import time
import random
import concurrent.futures
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
from loguru import logger

from core.data.prefetch.store import PrefetchStore


# 内置 ETF 池（从 provider 模块复用）
def _get_builtin_etf_pool():
    """延迟导入内置 ETF 池"""
    from core.data.astock.provider import _BUILTIN_ETF_POOL
    return _BUILTIN_ETF_POOL


# 主要指数代码
_INDEX_SYMBOLS = ["000300", "000905", "399006"]
_INDEX_NAMES = {"000300": "沪深300", "000905": "中证500", "399006": "创业板指"}


class PrefetchFetcher:
    """盘前全量数据拉取器

    按 Tier 1（批量）-> Tier 2（逐只）顺序拉取，
    串行执行 Tier 1 避免反爬，Tier 2 用有限并发。
    """

    def __init__(self, store: PrefetchStore):
        self.store = store
        self._failed: list[str] = []

    # ── 公共接口 ───────────────────────────────────────────

    def fetch_all(self) -> dict:
        """执行全量预加载，返回结果摘要"""
        today = datetime.now().strftime("%Y-%m-%d")
        start = time.time()

        # 重复执行保护
        if self.store.is_already_fetched_today():
            logger.info(f"盘前预加载: {today} 已成功执行，跳过")
            return {"status": "skipped", "reason": "already_fetched_today"}

        # 检查交易日
        if not self._is_trading_day():
            logger.info(f"盘前预加载: {today} 非交易日，跳过")
            self.store.set_fetch_meta(today, "skipped_non_trading_day")
            return {"status": "skipped", "reason": "non_trading_day"}

        logger.info(f"盘前预加载: 开始 {today}")
        self.store.set_fetch_meta(today, "running")
        self._failed = []

        # Tier 1: 全量批量数据
        self._fetch_batch_data()

        # Tier 2: 内置 ETF 池历史 K 线
        self._fetch_etf_histories()

        # Tier 2: 主要指数历史
        self._fetch_index_histories()

        elapsed = round(time.time() - start, 1)

        # 运行验证
        from core.data.prefetch.validator import PrefetchValidator
        validator = PrefetchValidator(self.store)
        report = validator.validate_all()

        status = "success" if report.overall_passed else "partial_failure"
        self.store.set_fetch_meta(today, status)

        result = {
            "status": status,
            "fetch_date": today,
            "elapsed_seconds": elapsed,
            "data_keys": self.store.get_all_keys(),
            "failed": self._failed,
            "validation": {
                "passed": report.overall_passed,
                "total_checks": report.total_checks,
                "passed_checks": report.passed_checks,
                "failed_checks": report.failed_checks,
            },
        }
        logger.info(
            f"盘前预加载完成: {status}, 耗时 {elapsed}s, "
            f"验证 {report.passed_checks}/{report.total_checks}, "
            f"失败项: {len(self._failed)}"
        )
        return result

    # ── Tier 1: 全量批量数据 ──────────────────────────────

    def _fetch_batch_data(self) -> None:
        """Tier 1: 批量数据，串行执行避免反爬"""
        import akshare as ak

        # 1. ETF 行情快照
        self._safe_fetch(
            "etf_spot",
            lambda: ak.fund_etf_category_sina(symbol="ETF基金"),
            source="sina",
        )
        self._random_sleep()

        # 2. 个股全量行情（东方财富直连）
        self._fetch_stock_quotes_direct()
        self._random_sleep()

        # 3. 个股资金流向
        self._safe_fetch(
            "stock_fund_flow",
            lambda: ak.stock_fund_flow_individual(),
            source="eastmoney",
        )
        self._random_sleep()

        # 4. 北向资金
        self._safe_fetch(
            "northbound_flow",
            lambda: ak.stock_hsgt_north_net_flow_in_em(),
            source="eastmoney",
        )
        self._random_sleep()

        # 5. 板块资金流向
        self._safe_fetch(
            "sector_fund_flow",
            lambda: ak.stock_sector_fund_flow_rank(indicator="今日"),
            source="eastmoney",
        )
        self._random_sleep()

        # 6. 行业板块
        self._safe_fetch(
            "industry_sectors",
            lambda: ak.stock_board_industry_name_em(),
            source="eastmoney",
        )
        self._random_sleep()

        # 7. 概念板块
        self._safe_fetch(
            "concept_sectors",
            lambda: ak.stock_board_concept_name_em(),
            source="eastmoney",
        )
        self._random_sleep()

        # 8. 财联社新闻
        self._safe_fetch(
            "cailian_news",
            lambda: ak.stock_info_global_cls(),
            source="cls",
        )

    def _fetch_stock_quotes_direct(self) -> None:
        """通过东方财富直连 API 获取全量 A 股行情（绕过 akshare）"""
        try:
            from core.data.astock.provider import get_data_provider
            provider = get_data_provider()
            df = provider._fetch_em_spot_direct(set())
            if df is not None and not df.empty:
                self.store.put("stock_quotes", df, source="eastmoney_direct")
                return
        except Exception as e:
            logger.warning(f"东方财富直连行情获取失败: {e}")

        # 降级: akshare
        self._safe_fetch(
            "stock_quotes",
            lambda: __import__("akshare").stock_zh_a_spot_em(),
            source="eastmoney_akshare",
        )

    # ── Tier 2: ETF 历史 K 线 ──────────────────────────────

    def _fetch_etf_histories(self) -> None:
        """Tier 2: 为内置 ETF 池逐只拉取近 1 年 K 线"""
        import akshare as ak

        builtin_pool = _get_builtin_etf_pool()
        codes = list({etf["code"] for etf in builtin_pool})  # 去重
        logger.info(f"盘前预加载 Tier2: 开始拉取 {len(codes)} 只 ETF 历史 K 线")

        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

        success = 0
        failed_codes = []

        # 用线程池并发拉取，控制并发度
        def _fetch_one(code: str) -> tuple[str, Optional[pd.DataFrame]]:
            try:
                df = ak.fund_etf_hist_em(
                    symbol=code, period="daily",
                    start_date=start_date, end_date=end_date, adjust="qfq",
                )
                if df is not None and not df.empty:
                    # 标准化列名
                    col_map = {
                        "日期": "date", "开盘": "open", "收盘": "close",
                        "最高": "high", "最低": "low", "成交量": "volume",
                        "成交额": "amount", "振幅": "amplitude",
                        "涨跌幅": "change_pct", "涨跌额": "change_amt",
                        "换手率": "turn_over_rate",
                    }
                    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
                    return code, df
            except Exception as e:
                logger.debug(f"ETF K 线获取失败 {code}: {e}")
            return code, None

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            futures = {pool.submit(_fetch_one, c): c for c in codes}
            for future in concurrent.futures.as_completed(futures):
                code, df = future.result()
                if df is not None and not df.empty:
                    self.store.put(f"etf_hist_{code}", df, source="eastmoney")
                    success += 1
                else:
                    failed_codes.append(code)
                # 避免反爬
                time.sleep(random.uniform(0.3, 0.8))

        logger.info(f"盘前预加载 Tier2 ETF K 线: 成功 {success}/{len(codes)}, 失败 {len(failed_codes)}")
        if failed_codes:
            self._failed.extend([f"etf_hist_{c}" for c in failed_codes])

    # ── Tier 2: 指数历史 ──────────────────────────────────

    def _fetch_index_histories(self) -> None:
        """Tier 2: 拉取主要指数近 1 年历史"""
        import akshare as ak

        end_date = datetime.now().strftime("%Y%m%d")
        start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")

        for symbol in _INDEX_SYMBOLS:
            try:
                df = ak.index_zh_a_hist(
                    symbol=symbol, period="daily",
                    start_date=start_date, end_date=end_date,
                )
                if df is not None and not df.empty:
                    col_map = {
                        "日期": "date", "开盘": "open", "收盘": "close",
                        "最高": "high", "最低": "low", "成交量": "volume",
                        "成交额": "amount", "振幅": "amplitude",
                        "涨跌幅": "change_pct", "涨跌额": "change_amt",
                        "换手率": "turn_over_rate",
                    }
                    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
                    self.store.put(f"index_hist_{symbol}", df, source="eastmoney")
                    logger.info(f"指数 {_INDEX_NAMES.get(symbol, symbol)} K 线: {len(df)} 条")
                else:
                    logger.warning(f"指数 {symbol} K 线为空")
                    self._failed.append(f"index_hist_{symbol}")
            except Exception as e:
                logger.warning(f"指数 {symbol} K 线获取失败: {e}")
                self._failed.append(f"index_hist_{symbol}")
            self._random_sleep()

    # ── 交易日判断 ─────────────────────────────────────────

    def _is_trading_day(self) -> bool:
        """检查今天是否为交易日（排除周末 + 节假日）"""
        today = datetime.now()
        # 周末直接跳过
        if today.weekday() >= 5:
            return False

        # 使用 akshare 交易日历判断
        try:
            import akshare as ak
            df = ak.tool_trade_date_hist_sina()
            if df is not None and not df.empty:
                date_col = df.columns[0]
                trade_dates = set(
                    pd.to_datetime(df[date_col]).dt.strftime("%Y-%m-%d")
                )
                today_str = today.strftime("%Y-%m-%d")
                return today_str in trade_dates
        except Exception as e:
            logger.warning(f"获取交易日历失败，默认按工作日处理: {e}")

        # 降级: 工作日默认为交易日
        return True

    # ── 工具方法 ───────────────────────────────────────────

    def _safe_fetch(self, key: str, fetch_fn, source: str = "") -> None:
        """安全执行一次数据拉取，失败不中断"""
        try:
            result = fetch_fn()
            if result is not None and not result.empty:
                self.store.put(key, result, source=source)
                logger.info(f"盘前预加载 {key}: {len(result)} 条")
            else:
                logger.warning(f"盘前预加载 {key}: 返回空数据")
                self._failed.append(key)
        except Exception as e:
            logger.warning(f"盘前预加载 {key} 失败: {e}")
            self._failed.append(key)

    def _random_sleep(self) -> None:
        """随机延迟 1~3 秒，避免反爬"""
        time.sleep(random.uniform(1.0, 3.0))
