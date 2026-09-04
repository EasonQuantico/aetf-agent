"""a-stock-data 数据源封装

统一封装 akshare 作为免费 A 股数据源。
优先使用新浪数据源（直连稳定），东财降级备选。
内置 ETF 池兜底，确保即使网络不通也能展示基本数据。
"""

import os
import socket
import pandas as pd
import numpy as np
from typing import Optional, List
from datetime import datetime, timedelta
from loguru import logger
import concurrent.futures

# ========== 修复: 强制 IPv4 ==========
# 东方财富 CDN 的 IPv6 端点返回空响应（RemoteDisconnected），
# Python 默认优先 IPv6 连接，需要强制 IPv4 解决此问题。
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_only_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    """强制只返回 IPv4 地址，避免东方财富 IPv6 端点返回空响应"""
    return _orig_getaddrinfo(host, port, socket.AF_INET, type, proto, flags)
socket.getaddrinfo = _ipv4_only_getaddrinfo

# 同时修补 urllib3 的 allowed_gai_family
try:
    import urllib3.util.connection as _uc
    _uc.allowed_gai_family = lambda: socket.AF_INET
except Exception:
    pass

# 清除代理环境变量，避免代理阻断国内数据源
for _proxy_key in [
    "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY",
    "all_proxy", "ALL_PROXY",
]:
    os.environ.pop(_proxy_key, None)
os.environ["NO_PROXY"] = "*"

# 额外：设置 requests 不走代理（影响 akshare 底层请求）
os.environ["CURL_SSL_BACKEND"] = ""  # 避免curl代理问题
try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except Exception:
    pass

try:
    import akshare as ak
except ImportError:
    ak = None
    logger.warning("akshare 未安装，请执行: pip install akshare")


# ========== 内置 ETF 池兜底数据 ==========
_BUILTIN_ETF_POOL = [
    # 电子科技
    {"code": "512480", "name": "半导体ETF", "industry": "电子科技", "sub_industry": "芯片/半导体"},
    {"code": "512760", "name": "芯片ETF", "industry": "电子科技", "sub_industry": "芯片/半导体"},
    {"code": "515070", "name": "人工智能ETF", "industry": "电子科技", "sub_industry": "人工智能"},
    {"code": "515880", "name": "通信ETF", "industry": "电子科技", "sub_industry": "电子通信"},
    {"code": "515230", "name": "软件ETF", "industry": "电子科技", "sub_industry": "科技综合"},
    {"code": "562500", "name": "机器人ETF", "industry": "电子科技", "sub_industry": "机器人"},
    {"code": "159915", "name": "创业板ETF", "industry": "电子科技", "sub_industry": "科技综合"},
    {"code": "588000", "name": "科创50ETF", "industry": "电子科技", "sub_industry": "芯片/半导体"},
    # 医药医疗
    {"code": "512010", "name": "医药ETF", "industry": "医药医疗", "sub_industry": "化学制药"},
    {"code": "515050", "name": "中药ETF", "industry": "医药医疗", "sub_industry": "生物医学"},
    {"code": "562580", "name": "医疗器械ETF", "industry": "医药医疗", "sub_industry": "医疗器械"},
    {"code": "516250", "name": "创新药ETF", "industry": "医药医疗", "sub_industry": "化学制药"},
    # 高端制造
    {"code": "516800", "name": "工业母机ETF", "industry": "高端制造", "sub_industry": "工业机械"},
    {"code": "159825", "name": "高端装备ETF", "industry": "高端制造", "sub_industry": "装备制造"},
    {"code": "512100", "name": "中证1000ETF", "industry": "高端制造", "sub_industry": "制造综合"},
    # 消费领域
    {"code": "515170", "name": "食品饮料ETF", "industry": "消费领域", "sub_industry": "必选消费"},
    {"code": "159928", "name": "消费ETF", "industry": "消费领域", "sub_industry": "必选消费"},
    {"code": "159996", "name": "家电ETF", "industry": "消费领域", "sub_industry": "可选消费"},
    # 能源板块
    {"code": "516160", "name": "新能源车ETF", "industry": "能源板块", "sub_industry": "新能源汽车"},
    {"code": "515790", "name": "光伏ETF", "industry": "能源板块", "sub_industry": "新能源"},
    {"code": "562860", "name": "储能ETF", "industry": "能源板块", "sub_industry": "电池储能"},
    {"code": "516850", "name": "电池ETF", "industry": "能源板块", "sub_industry": "电池储能"},
    # 周期板块
    {"code": "512400", "name": "有色金属ETF", "industry": "周期板块", "sub_industry": "有色金属"},
    {"code": "515220", "name": "钢铁ETF", "industry": "周期板块", "sub_industry": "工业化工"},
    {"code": "510500", "name": "中证500ETF", "industry": "周期板块", "sub_industry": "周期综合"},
    # 金融板块
    {"code": "515180", "name": "银行ETF", "industry": "金融板块", "sub_industry": "银行"},
    {"code": "512800", "name": "证券ETF", "industry": "金融板块", "sub_industry": "证券"},
    {"code": "512070", "name": "非银ETF", "industry": "金融板块", "sub_industry": "保险"},
    {"code": "510300", "name": "沪深300ETF", "industry": "金融板块", "sub_industry": "金融综合"},
    # 军工领域
    {"code": "512660", "name": "军工ETF", "industry": "军工领域", "sub_industry": "航空航天"},
    # 扩展池: 更多行业覆盖
    {"code": "512800", "name": "银行ETF", "industry": "金融板块", "sub_industry": "银行"},
    {"code": "512000", "name": "券商ETF", "industry": "金融板块", "sub_industry": "证券"},
    {"code": "512200", "name": "房地产ETF", "industry": "金融板块", "sub_industry": "金融地产"},
    {"code": "515180", "name": "红利ETF", "industry": "金融板块", "sub_industry": "金融综合"},
    {"code": "512580", "name": "环保ETF", "industry": "高端制造", "sub_industry": "装备制造"},
    {"code": "159869", "name": "新能源ETF", "industry": "能源板块", "sub_industry": "新能源"},
    {"code": "516110", "name": "汽车ETF", "industry": "消费领域", "sub_industry": "可选消费"},
    {"code": "159766", "name": "旅游ETF", "industry": "消费领域", "sub_industry": "可选消费"},
    {"code": "515650", "name": "食品饮料ETF", "industry": "消费领域", "sub_industry": "必选消费"},
    {"code": "516950", "name": "基建ETF", "industry": "周期板块", "sub_industry": "建筑材料"},
    {"code": "516150", "name": "稀土ETF", "industry": "周期板块", "sub_industry": "有色金属"},
    {"code": "512400", "name": "有色金属ETF", "industry": "周期板块", "sub_industry": "有色金属"},
    {"code": "512170", "name": "医疗ETF", "industry": "医药医疗", "sub_industry": "医学综合"},
    {"code": "159992", "name": "创新药ETF", "industry": "医药医疗", "sub_industry": "化学制药"},
    {"code": "515030", "name": "新能源车ETF", "industry": "能源板块", "sub_industry": "新能源汽车"},
    {"code": "512690", "name": "酒ETF", "industry": "消费领域", "sub_industry": "必选消费"},
    {"code": "588080", "name": "科创板ETF", "industry": "电子科技", "sub_industry": "科技综合"},
    {"code": "513100", "name": "纳指ETF", "industry": "电子科技", "sub_industry": "科技综合"},
    {"code": "513500", "name": "标普500ETF", "industry": "金融板块", "sub_industry": "金融综合"},
    {"code": "513010", "name": "恒生ETF", "industry": "金融板块", "sub_industry": "金融综合"},
    {"code": "159920", "name": "恒生ETF", "industry": "金融板块", "sub_industry": "金融综合"},
    {"code": "515210", "name": "钢铁ETF", "industry": "周期板块", "sub_industry": "工业化工"},
    {"code": "159865", "name": "养殖ETF", "industry": "周期板块", "sub_industry": "农产品"},
    {"code": "159981", "name": "能源化工ETF", "industry": "周期板块", "sub_industry": "工业化工"},
    {"code": "512680", "name": "国防军工ETF", "industry": "军工领域", "sub_industry": "兵器"},
]



# ETF池去重: 按code保留首次出现
_seen_etf = set()
_deduped_etf = []
for _etf in _BUILTIN_ETF_POOL:
    if _etf["code"] not in _seen_etf:
        _seen_etf.add(_etf["code"])
        _deduped_etf.append(_etf)
_BUILTIN_ETF_POOL = _deduped_etf

def _clean_code(code: str) -> str:
    """清理代码：去除市场前缀（sz/sh），只保留6位数字"""
    if not code:
        return ""
    code = str(code).strip()
    # 去掉 sz/sh 前缀
    if code.startswith(("sz", "sh", "SZ", "SH")):
        code = code[2:]
    return code.zfill(6)


class AStockDataProvider:
    """a-stock-data 统一数据源封装

    数据源优先级：
    1. 新浪财经（稳定直连） → 主数据源
    2. 东方财富（数据丰富） → 降级备选
    3. 内置 ETF 池 → 最终兜底
    """




    # Class-level attributes
    _BUILTIN_ETF_POOL = []  # Populated after class definition
    _fund_flow_cache = None
    _fund_flow_cache_time = 0
    def __init__(self):
        if ak is None:
            raise ImportError("akshare 未安装，请执行: pip install akshare")
        
        # 初始化数据健康监控器
        try:
            from core.data.health_monitor import get_health_monitor
            self._health_monitor = get_health_monitor()
        except Exception as e:
            logger.warning(f"数据健康监控器初始化失败: {e}")
            self._health_monitor = None

    def _get_sorted_sources(self, default_sources: List[str]) -> List[str]:
        """根据数据源健康状态排序，优先使用成功率高的数据源
        
        Args:
            default_sources: 默认数据源列表（按原始优先级）
            
        Returns:
            排序后的数据源列表，成功率高的在前，但预加载缓存始终优先
        """
        if not self._health_monitor:
            return default_sources
        
        # 分离预加载缓存和其他数据源
        cache_sources = [s for s in default_sources if s == "prefetch_cache"]
        other_sources = [s for s in default_sources if s != "prefetch_cache"]
        
        # 获取每个数据源的成功率
        source_scores = []
        for source in other_sources:
            stats = self._health_monitor.get_source_stats(source)
            if stats and stats.total_requests > 0:
                # 使用成功率作为分数，但给予新数据源一定优势（避免冷启动问题）
                success_rate = stats.success_rate
                # 如果请求次数少于5次，给予默认分数0.5（避免小样本偏差）
                if stats.total_requests < 5:
                    success_rate = max(success_rate, 0.5)
                source_scores.append((source, success_rate))
            else:
                # 没有历史数据，给予默认分数0.5
                source_scores.append((source, 0.5))
        
        # 按成功率降序排序
        source_scores.sort(key=lambda x: x[1], reverse=True)
        sorted_sources = [s for s, _ in source_scores]
        
        # 预加载缓存始终优先
        return cache_sources + sorted_sources

    # ==================== 行情层 ====================

    # 共享线程池（避免每次调用创建/销毁线程）
    _executor = concurrent.futures.ThreadPoolExecutor(max_workers=4, thread_name_prefix="akshare")

    @classmethod
    def _call_with_timeout(cls, fn, *args, _timeout=25, **kwargs):
        """带超时的同步调用（共享线程池，兼容 Windows/Linux）
        
        _timeout: 超时秒数（下划线前缀避免与 fn 参数冲突）
        """
        future = cls._executor.submit(fn, *args, **kwargs)
        try:
            return future.result(timeout=_timeout)
        except concurrent.futures.TimeoutError:
            logger.warning(f"{getattr(fn, '__name__', str(fn))} 超时({_timeout}s)")
            return None

    def _call_with_timeout_and_monitor(self, fn, source_name: str, *args, _timeout=25, **kwargs):
        """带超时的同步调用，并记录监控数据
        
        _timeout: 超时秒数（下划线前缀避免与 fn 参数冲突）
        source_name: 数据源名称，用于监控记录
        """
        import time
        start_time = time.time()
        
        try:
            result = self._call_with_timeout(fn, *args, _timeout=_timeout, **kwargs)
            response_time = time.time() - start_time
            
            if result is None:
                # 超时或返回None
                if self._health_monitor:
                    self._health_monitor.record_request(
                        source=source_name,
                        success=False,
                        response_time=response_time,
                        error="超时或返回空结果"
                    )
                return None
            
            # 成功获取数据
            if self._health_monitor:
                self._health_monitor.record_request(
                    source=source_name,
                    success=True,
                    response_time=response_time
                )
            return result
            
        except Exception as e:
            response_time = time.time() - start_time
            if self._health_monitor:
                self._health_monitor.record_request(
                    source=source_name,
                    success=False,
                    response_time=response_time,
                    error=str(e)
                )
            raise

    def _get_prefetch_store(self):
        """延迟获取预加载存储实例"""
        try:
            from core.data.prefetch.store import get_prefetch_store
            store = get_prefetch_store()
            if store.get_all_keys():
                return store
        except Exception:
            pass
        return None

    def get_etf_spot(self) -> pd.DataFrame:
        """获取 ETF 实时行情快照

        优先级：基于数据源健康状态动态排序，预加载缓存始终优先
        """
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("etf_spot")
            if cached is not None and not cached.empty:
                logger.debug("ETF行情: 从预加载缓存返回")
                if self._health_monitor:
                    self._health_monitor.record_request(
                        source="prefetch_cache",
                        success=True,
                        response_time=0.0
                    )
                return cached

        # 定义数据源配置：源名称 -> (函数, 参数, 列名映射)
        source_configs = {
            "sina_etf_spot": {
                "func": ak.fund_etf_category_sina,
                "kwargs": {"symbol": "ETF基金"},
                "timeout": 25,
                "col_map": {
                    "代码": "code", "名称": "name", "最新价": "current_price",
                    "涨跌额": "change_amt", "涨跌幅": "change_pct",
                    "成交量": "volume", "成交额": "amount",
                    "开盘价": "open", "今开": "open",
                    "最高价": "high", "最高": "high",
                    "最低价": "low", "最低": "low",
                    "昨收": "close", "买入": "buy_price", "卖出": "sell_price",
                },
            },
            "eastmoney_etf_spot": {
                "func": ak.fund_etf_spot_em,
                "kwargs": {},
                "timeout": 25,
                "col_map": {
                    "代码": "code", "名称": "name", "最新价": "current_price",
                    "涨跌额": "change_amt", "涨跌幅": "change_pct",
                    "成交量": "volume", "成交额": "amount",
                    "开盘价": "open", "最高价": "high", "最低价": "low",
                    "昨收": "close", "换手率": "turn_over_rate",
                },
            },
        }

        # 获取排序后的数据源（排除缓存）
        default_sources = ["sina_etf_spot", "eastmoney_etf_spot"]
        sorted_sources = self._get_sorted_sources(default_sources)

        # 遍历排序后的数据源
        for source_name in sorted_sources:
            config = source_configs.get(source_name)
            if not config:
                continue
            
            try:
                result = self._call_with_timeout_and_monitor(
                    config["func"], source_name, _timeout=config["timeout"], **config["kwargs"]
                )
                if result is None:
                    raise TimeoutError(f"{source_name} 数据源获取超时")
                df = result
                if not df.empty:
                    # 列名映射（兼容多种列名格式）
                    col_map = config["col_map"]
                    # 只映射存在的列（避免重复映射冲突）
                    rename_map = {k: v for k, v in col_map.items() if k in df.columns}
                    # 避免一个目标列名被多个源列覆盖
                    used_targets = set()
                    final_map = {}
                    for k, v in rename_map.items():
                        if v not in used_targets:
                            final_map[k] = v
                            used_targets.add(v)
                    df = df.rename(columns=final_map)
                    # 清理代码（去掉 sz/sh 前缀）
                    df["code"] = df["code"].apply(_clean_code)
                    logger.info(f"{source_name} ETF 行情获取成功: {len(df)} 只")
                    return df
            except Exception as e:
                logger.warning(f"{source_name} ETF 行情获取失败: {e}")
                continue

        # 所有数据源均失败，返回空DataFrame并记录警告
        logger.error("ETF 行情数据获取失败：所有数据源均不可用，网络可能存在问题")
        return pd.DataFrame()

    def _get_builtin_etf_spot(self) -> pd.DataFrame:
        """内置 ETF 池兜底数据（已废弃，保留方法签名兼容性）
        
        注意：此方法已废弃，不再返回模拟数据。
        当所有数据源失败时，调用方应直接处理空DataFrame。
        """
        logger.warning("_get_builtin_etf_spot 已废弃，不再返回模拟数据")
        return pd.DataFrame()

    def get_etf_hist(
        self,
        code: str,
        period: str = "daily",
        start_date: str = "",
        end_date: str = "",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取 ETF 历史K线

        优先级：基于数据源健康状态动态排序，预加载缓存始终优先
        """
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get(f"etf_hist_{_clean_code(code)}")
            if cached is not None and not cached.empty:
                logger.debug(f"ETF K线: 从预加载缓存返回 {code}")
                if self._health_monitor:
                    self._health_monitor.record_request(
                        source="prefetch_cache",
                        success=True,
                        response_time=0.0
                    )
                return cached

        code = _clean_code(code)

        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")

        # 定义数据源配置
        def try_eastmoney():
            """尝试东财K线"""
            result = self._call_with_timeout_and_monitor(
                ak.fund_etf_hist_em, "eastmoney_etf_hist",
                symbol=code, period=period,
                start_date=start_date, end_date=end_date,
                adjust=adjust, _timeout=20,
            )
            if result is None:
                raise TimeoutError("东财K线获取超时")
            df = result
            if not df.empty:
                col_map = {
                    "日期": "date", "开盘": "open", "收盘": "close",
                    "最高": "high", "最低": "low", "成交量": "volume",
                    "成交额": "amount", "振幅": "amplitude",
                    "涨跌幅": "change_pct", "涨跌额": "change_amt",
                    "换手率": "turn_over_rate",
                }
                df = df.rename(columns=col_map)
                return df
            raise ValueError("东财K线数据为空")

        def try_sina():
            """尝试新浪K线"""
            # 新浪用 sh/sz 前缀
            symbol = f"sh{code}" if code.startswith(("5", "6")) else f"sz{code}"
            import time
            start_time = time.time()
            try:
                df = ak.fund_etf_hist_sina(symbol=symbol)
                response_time = time.time() - start_time
                if not df.empty:
                    col_map = {
                        "date": "date", "open": "open", "high": "high",
                        "low": "low", "close": "close", "volume": "volume",
                    }
                    df = df.rename(columns=col_map)
                    if self._health_monitor:
                        self._health_monitor.record_request(
                            source="sina_etf_hist",
                            success=True,
                            response_time=response_time
                        )
                    return df
                else:
                    if self._health_monitor:
                        self._health_monitor.record_request(
                            source="sina_etf_hist",
                            success=False,
                            response_time=response_time,
                            error="数据为空"
                        )
                    raise ValueError("新浪K线数据为空")
            except Exception as e:
                response_time = time.time() - start_time
                if self._health_monitor:
                    self._health_monitor.record_request(
                        source="sina_etf_hist",
                        success=False,
                        response_time=response_time,
                        error=str(e)
                    )
                raise

        # 数据源映射
        source_configs = {
            "eastmoney_etf_hist": try_eastmoney,
            "sina_etf_hist": try_sina,
        }

        # 获取排序后的数据源
        default_sources = ["eastmoney_etf_hist", "sina_etf_hist"]
        sorted_sources = self._get_sorted_sources(default_sources)

        # 遍历排序后的数据源
        for source_name in sorted_sources:
            try_func = source_configs.get(source_name)
            if not try_func:
                continue
            try:
                df = try_func()
                if df is not None and not df.empty:
                    logger.info(f"{source_name} ETF K线获取成功 {code}: {len(df)} 条")
                    return df
            except Exception as e:
                logger.debug(f"{source_name} K线获取失败 {code}: {e}")
                continue

        # 所有数据源均失败，返回空DataFrame并记录警告
        logger.error(f"ETF {code} 历史K线数据获取失败：所有数据源均不可用")
        return pd.DataFrame()

    def get_stock_hist(
        self,
        code: str,
        period: str = "daily",
        start_date: str = "",
        end_date: str = "",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取个股历史K线

        使用东财数据源获取A股历史K线数据，腾讯API获取美股/港股K线
        """
        code_raw = str(code).strip()

        # 美股代码（纯字母，如 AAPL, NVDA）
        if code_raw.isalpha():
            return self._get_us_stock_hist(code_raw.upper(), start_date, end_date)

        code = _clean_code(code)

        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")

        # 尝试: 东财 K 线
        try:
            result = self._call_with_timeout_and_monitor(
                ak.stock_zh_a_hist, "eastmoney_stock_hist",
                symbol=code, period=period,
                start_date=start_date, end_date=end_date,
                adjust=adjust, _timeout=20,
            )
            if result is not None and not result.empty:
                col_map = {
                    "日期": "date", "开盘": "open", "收盘": "close",
                    "最高": "high", "最低": "low", "成交量": "volume",
                    "成交额": "amount", "振幅": "amplitude",
                    "涨跌幅": "change_pct", "涨跌额": "change_amt",
                    "换手率": "turn_over_rate",
                }
                df = result.rename(columns=col_map)
                logger.info(f"个股 {code} 历史K线获取成功: {len(df)} 条")
                return df
        except Exception as e:
            logger.debug(f"东财个股K线获取失败 {code}: {e}")

        logger.error(f"个股 {code} 历史K线数据获取失败")
        return pd.DataFrame()

    def _generate_mock_hist(self, code: str, start_date: str, end_date: str) -> pd.DataFrame:
        """生成模拟历史K线数据（已废弃，保留方法签名兼容性）
        
        注意：此方法已废弃，不再返回模拟数据。
        当所有数据源失败时，调用方应直接处理空DataFrame。
        """
        logger.warning(f"_generate_mock_hist 已废弃，不再为 {code} 生成模拟数据")
        return pd.DataFrame()

    def get_stock_quote(self, code: str) -> dict:
        """获取个股/ETF/港股 实时报价

        支持：
        - A 股（6位代码，如 600036、688981）
        - ETF（6位代码，如 510300、159915）
        - 港股（5位代码，如 01810、00700）
        - 股票名称（如"招商银行"、"中芯国际"）
        """
        # 快速验证代码格式
        code_raw = str(code).strip()
        if not code_raw:
            return {}

        # 去掉市场前缀
        clean = code_raw
        if clean.startswith(("sz", "sh", "SZ", "SH")):
            clean = clean[2:]
        clean = clean.strip()

        # 如果输入是名称，尝试搜索
        if not clean.isdigit():
            # 检查是否是美股代码（纯字母，如 AAPL, NVDA, TSLA）
            if clean.isalpha() and len(clean) <= 5:
                return self._get_us_stock_quote(clean.upper())
            logger.info(f"输入不是数字代码，尝试通过名称搜索: {clean}")
            searched_code = self._search_stock_by_name(clean)
            if searched_code:
                clean = searched_code
            else:
                logger.warning(f"名称搜索失败: {clean}")
                return {}

        # 验证代码格式
        if len(clean) < 5 or len(clean) > 6:
            logger.warning(f"无效的股票代码格式: {clean}")
            return {}

        # 港股（5位数字）
        if len(clean) == 5 and clean.isdigit():
            return self._get_hk_quote(clean)

        # A股/ETF（6位数字）
        code = clean.zfill(6)

        # 快速检查：A股代码必须以0/3/6开头
        if not code.startswith(('0', '3', '6')):
            logger.warning(f"无效的A股代码: {code}")
            return {}
        # 预加载缓存优先（从全量行情中过滤单只）
        _store = self._get_prefetch_store()
        if _store is not None:
            for _pk in ("stock_quotes", "etf_spot"):
                _cached = _store.get(_pk)
                if _cached is not None and not _cached.empty:
                    _code_col = None
                    for _c in ("code", "代码", "基金代码"):
                        if _c in _cached.columns:
                            _code_col = _c
                            break
                    if _code_col:
                        _clean = str(code).strip()
                        if _clean.startswith(("sz", "sh", "SZ", "SH")):
                            _clean = _clean[2:]
                        _clean = _clean.zfill(6)
                        _match = _cached[_cached[_code_col].astype(str).str.strip().str.zfill(6) == _clean]
                        if not _match.empty:
                            r = _match.iloc[0]
                            logger.debug(f"个股行情: 从预加载缓存返回 {_clean}")
                            return self._build_quote_dict(r)

        # === A股/ETF 路径 ===
        # 方案1: 腾讯API（稳定直连，优先使用）
        try:
            result = self._fetch_tencent_quote(code)
            if result:
                return result
        except Exception as e:
            logger.warning(f"腾讯API获取失败 {code}: {e}")

        # 方案2: 新浪数据源（akshare stock_zh_a_spot，可能被封）
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_zh_a_spot, "sina_stock_quote", _timeout=15)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                row = df[df[code_col] == code]
                if not row.empty:
                    r = row.iloc[0]
                    logger.info(f"新浪数据源获取成功 {code}")
                    return self._build_quote_dict(r)
        except Exception as e:
            logger.warning(f"新浪数据源获取失败 {code}: {e}")

        # 方案3: 东财直连 API（批量获取后过滤）
        try:
            df = self._fetch_em_spot_direct({code.zfill(6)})
            if df is not None and not df.empty:
                df["代码"] = df["代码"].astype(str).str.strip()
                row = df[df["代码"] == code]
                if not row.empty:
                    r = row.iloc[0]
                    return self._build_quote_dict(r)
        except Exception as e:
            logger.debug(f"东财直连获取失败 {code}: {e}")

        # 方案4: akshare 全量行情降级（stock_zh_a_spot_em）
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_zh_a_spot_em, "akshare_stock_quote", _timeout=60)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                row = df[df[code_col] == code]
                if not row.empty:
                    r = row.iloc[0]
                    logger.info(f"akshare 降级获取成功 {code}")
                    return self._build_quote_dict(r)
        except Exception as e:
            logger.debug(f"akshare 全量行情降级失败 {code}: {e}")

        # 方案4.5: 雪球数据源（stock_individual_spot_xq）
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_individual_spot_xq, "xueqiu_stock_quote", symbol=code, _timeout=15)
            if df is not None and not df.empty:
                # 雪球返回的是单行数据
                if isinstance(df, pd.DataFrame) and not df.empty:
                    r = df.iloc[0] if len(df) > 0 else df
                else:
                    r = df
                if hasattr(r, 'get'):
                    name_val = str(r.get("name", r.get("名称", "")))
                    current_val = self._safe_float(r.get("current", r.get("最新价")))
                    if current_val is not None:
                        logger.info(f"雪球数据获取成功 {code}")
                        return {
                            "code": code,
                            "name": name_val,
                            "current_price": current_val,
                            "change_pct": self._safe_float(r.get("percent", r.get("涨跌幅"))),
                            "change_amt": self._safe_float(r.get("chg", r.get("涨跌额"))),
                            "volume": self._safe_float(r.get("volume", r.get("成交量"))),
                            "amount": self._safe_float(r.get("amount", r.get("成交额"))),
                            "high": self._safe_float(r.get("high", r.get("最高"))),
                            "low": self._safe_float(r.get("low", r.get("最低"))),
                            "open": self._safe_float(r.get("open", r.get("今开"))),
                            "close": self._safe_float(r.get("last_close", r.get("昨收"))),
                            "pe_ttm": self._safe_float(r.get("pe_ttm", r.get("市盈率"))),
                            "pb": self._safe_float(r.get("pb", r.get("市净率"))),
                            "total_mv": self._safe_float(r.get("market_capital", r.get("总市值"))),
                        }
        except Exception as e:
            logger.debug(f"雪球数据获取失败 {code}: {e}")

                # 方案5: akshare 单股接口（stock_individual_info_em）
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_individual_info_em, "akshare_stock_info", symbol=code, _timeout=15)
            if df is not None and not df.empty:
                info = {}
                for _, row in df.iterrows():
                    key = str(row.iloc[0]).strip()
                    val = row.iloc[1]
                    if "股票代码" in key:
                        info["code"] = str(val)
                    elif "股票简称" in key:
                        info["name"] = str(val)
                    elif "总市值" in key:
                        info["total_mv"] = val
                    elif "流通市值" in key:
                        info["circ_mv"] = val
                if info.get("code"):
                    logger.info(f"stock_individual_info_em 获取成功 {code}")
                    return {
                        "code": info.get("code", code),
                        "name": info.get("name", ""),
                        "current_price": None,
                        "change_pct": None,
                        "change_amt": None,
                        "volume": None,
                        "amount": None,
                        "high": None,
                        "low": None,
                        "open": None,
                        "close": None,
                        "total_mv": info.get("total_mv"),
                        "circ_mv": info.get("circ_mv"),
                    }
        except Exception as e:
            logger.debug(f"stock_individual_info_em 失败 {code}: {e}")

        logger.warning(f"所有数据源均未找到 {code}")
        return {}

    def _get_hk_quote(self, code: str) -> dict:
        """获取港股实时报价"""
        # 方案1: 腾讯API（稳定直连，优先使用）
        try:
            result = self._fetch_tencent_quote(code)
            if result:
                return result
        except Exception as e:
            logger.debug(f"腾讯API获取港股失败 {code}: {e}")

        # 方案2: ak.stock_hk_spot（新浪源，批量获取后过滤）
        try:
            df = self._call_with_timeout(ak.stock_hk_spot, _timeout=60)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                row = df[df[code_col] == code]
                if not row.empty:
                    r = row.iloc[0]
                    logger.info(f"港股行情获取成功 {code}")
                    return {
                        "code": code,
                        "name": str(r.get("中文名称", r.get("名称", ""))),
                        "current_price": self._safe_float(r.get("最新价")),
                        "change_pct": self._safe_float(r.get("涨跌幅")),
                        "change_amt": self._safe_float(r.get("涨跌额")),
                        "volume": self._safe_float(r.get("成交量")),
                        "amount": self._safe_float(r.get("成交额")),
                        "high": self._safe_float(r.get("最高")),
                        "low": self._safe_float(r.get("最低")),
                        "open": self._safe_float(r.get("今开")),
                        "close": self._safe_float(r.get("昨收")),
                        "turn_over_rate": self._safe_float(r.get("换手率")),
                        "pe_ttm": self._safe_float(r.get("市盈率")),
                        "pb": self._safe_float(r.get("市净率")),
                        "total_mv": self._safe_float(r.get("总市值")),
                        "circ_mv": None,
                    }
        except Exception as e:
            logger.debug(f"ak.stock_hk_spot 获取失败 {code}: {e}")

        # 方案2: ak.stock_hk_spot_em（东财源）
        try:
            df = self._call_with_timeout(ak.stock_hk_spot_em, _timeout=60)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                row = df[df[code_col] == code]
                if not row.empty:
                    r = row.iloc[0]
                    logger.info(f"港股东财行情获取成功 {code}")
                    return {
                        "code": code,
                        "name": str(r.get("名称", "")),
                        "current_price": self._safe_float(r.get("最新价")),
                        "change_pct": self._safe_float(r.get("涨跌幅")),
                        "change_amt": self._safe_float(r.get("涨跌额")),
                        "volume": self._safe_float(r.get("成交量")),
                        "amount": self._safe_float(r.get("成交额")),
                        "high": self._safe_float(r.get("最高")),
                        "low": self._safe_float(r.get("最低")),
                        "open": self._safe_float(r.get("今开")),
                        "close": self._safe_float(r.get("昨收")),
                        "turn_over_rate": self._safe_float(r.get("换手率")),
                        "pe_ttm": None,
                        "pb": None,
                        "total_mv": None,
                        "circ_mv": None,
                    }
        except Exception as e:
            logger.debug(f"ak.stock_hk_spot_em 获取失败 {code}: {e}")

        # 方案3: 用历史K线最后一日作为降级
        try:
            df = self._call_with_timeout(ak.stock_hk_daily, symbol=code, adjust="qfq", _timeout=30)
            if df is not None and not df.empty:
                df["date"] = pd.to_datetime(df["date"], errors="coerce")
                df = df.dropna(subset=["date"]).sort_values("date")
                last = df.iloc[-1]
                prev = df.iloc[-2] if len(df) >= 2 else last
                last_close = float(last["close"])
                prev_close = float(prev["close"])
                chg_pct = round((last_close / prev_close - 1) * 100, 2)
                logger.info(f"港股历史K线降级获取成功 {code}")
                return {
                    "code": code,
                    "name": "",
                    "current_price": last_close,
                    "change_pct": chg_pct,
                    "change_amt": round(last_close - prev_close, 3),
                    "volume": self._safe_float(last.get("volume")),
                    "amount": None,
                    "high": self._safe_float(last.get("high")),
                    "low": self._safe_float(last.get("low")),
                    "open": self._safe_float(last.get("open")),
                    "close": prev_close,
                    "turn_over_rate": None,
                    "pe_ttm": None,
                    "pb": None,
                    "total_mv": None,
                    "circ_mv": None,
                }
        except Exception as e:
            logger.debug(f"港股历史K线降级失败 {code}: {e}")

        logger.warning(f"港股所有数据源均未找到 {code}")
        return {}

    def _get_us_stock_quote(self, code: str) -> dict:
        """获取美股实时报价（通过腾讯API）

        Args:
            code: 美股代码（如 AAPL, NVDA, TSLA）

        Returns:
            报价字典，包含 current_price, change_pct 等字段
        """
        import requests

        try:
            # 腾讯美股API格式: us + 代码
            url = f"https://qt.gtimg.cn/q=us{code}"
            r = requests.get(url, timeout=15)
            text = r.text.strip()

            if not text or '=""' in text:
                logger.warning(f"腾讯API未找到美股: {code}")
                return {}

            # 解析腾讯API返回的数据
            # 格式: v_usAAPL="200~Apple Inc~AAPL.OQ~312.06~312.51~311.78~70026752~..."
            match = __import__('re').search(r'v_us\w+="([^"]+)"', text)
            if not match:
                logger.warning(f"腾讯API美股数据解析失败: {code}")
                return {}

            parts = match.group(1).split("~")
            if len(parts) < 50:
                logger.warning(f"腾讯API美股数据字段不足: {code}")
                return {}

            # 字段索引 (腾讯美股格式)
            # 0: 市场代码, 1: 名称, 2: 代码, 3: 当前价, 4: 昨收, 5: 今开
            # 6: 成交量, 7-8: 买卖量, 9-14: 买卖盘, 15-16: 最新成交量/额
            # 17: 最高价, 18: 最低价, 19-24: 其他, 25: 时间
            # 26: 涨跌额, 27: 涨跌幅, 28: 最高, 29: 最低, 30: 币种
            # 31: 成交量, 32: 成交额, 33: 换手率, 34: 市盈率

            name = parts[1] if len(parts) > 1 else code
            # 检查市场代码（parts[0]）：A股为 1/2，港股为 100-199，美股为 200+
            market_code = self._safe_float(parts[0]) if len(parts) > 0 else 0
            if market_code and market_code < 200:
                # 市场代码 < 200 是A股/港股，不是美股
                logger.debug(f"腾讯返回非美股市场数据: {code} market={market_code}")
                return {}
            current_price = self._safe_float(parts[3]) if len(parts) > 3 else 0
            prev_close = self._safe_float(parts[4]) if len(parts) > 4 else 0
            open_price = self._safe_float(parts[5]) if len(parts) > 5 else 0
            volume = self._safe_float(parts[6]) if len(parts) > 6 else 0
            high = self._safe_float(parts[28]) if len(parts) > 28 else 0
            low = self._safe_float(parts[29]) if len(parts) > 29 else 0
            change_amt = self._safe_float(parts[26]) if len(parts) > 26 else 0
            change_pct = self._safe_float(parts[27]) if len(parts) > 27 else 0
            amount = self._safe_float(parts[32]) if len(parts) > 32 else 0
            pe = self._safe_float(parts[34]) if len(parts) > 34 else None
            market_cap = self._safe_float(parts[45]) if len(parts) > 45 else None  # 总市值(亿美元)

            if current_price <= 0:
                logger.warning(f"腾讯API美股价格异常: {code}")
                return {}

            logger.info(f"美股行情获取成功 {code}: price={current_price}")
            return {
                "code": code,
                "name": name,
                "current_price": current_price,
                "change_pct": change_pct,
                "change_amt": change_amt,
                "volume": volume,
                "amount": amount,
                "high": high,
                "low": low,
                "open": open_price,
                "close": prev_close,
                "turn_over_rate": None,
                "pe_ttm": pe,
                "pb": None,
                "total_mv": market_cap,
                "circ_mv": None,
            }
        except Exception as e:
            logger.warning(f"腾讯API获取美股失败 {code}: {e}")
            return {}

    def _get_us_stock_hist(self, code: str, start_date: str = "", end_date: str = "") -> pd.DataFrame:
        """获取美股历史K线（通过腾讯API）

        Args:
            code: 美股代码（如 AAPL, NVDA）
            start_date: 起始日期 YYYYMMDD（美股忽略此参数，取最近60天）
            end_date: 结束日期 YYYYMMDD

        Returns:
            DataFrame with columns: [date, open, close, high, low, volume]
        """
        import requests
        import json as _json

        try:
            # 腾讯美股日K线 API
            url = f"https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=us{code},day,,,60,qfq"
            r = requests.get(url, timeout=15)
            data = _json.loads(r.text)

            # 解析返回结构: {"code":0,"data":{"usAAPL":{"day":[["2025-01-02","312.5","315.0","316.0","310.0","70000000"],...]}}}
            stock_data = data.get("data", {})
            if not stock_data:
                logger.warning(f"腾讯美股K线无数据: {code}")
                return pd.DataFrame()

            # 取第一个key的数据
            first_key = next(iter(stock_data), None)
            if not first_key:
                return pd.DataFrame()

            klines = stock_data[first_key].get("day", []) or stock_data[first_key].get("qfqday", [])
            if not klines:
                logger.warning(f"腾讯美股K线为空: {code}")
                return pd.DataFrame()

            rows = []
            for k in klines:
                if len(k) >= 6:
                    try:
                        open_p = float(k[1])
                        close_p = float(k[2])
                        high_p = float(k[3])
                        low_p = float(k[4])
                        vol_p = float(k[5])
                        if close_p > 0:
                            rows.append({
                                "date": k[0],
                                "open": open_p,
                                "close": close_p,
                                "high": high_p,
                                "low": low_p,
                                "volume": vol_p,
                            })
                    except (ValueError, TypeError):
                        continue

            if not rows:
                return pd.DataFrame()

            df = pd.DataFrame(rows)
            df["date"] = pd.to_datetime(df["date"])
            df = df.sort_values("date").reset_index(drop=True)
            logger.info(f"美股 {code} K线获取成功: {len(df)} 条")
            return df

        except Exception as e:
            logger.warning(f"腾讯美股K线获取失败 {code}: {e}")
            return pd.DataFrame()

    def _build_quote_dict(self, row) -> dict:
        """从 DataFrame 行构建报价字典"""
        return {
            "code": str(row.get("代码", "")),
            "name": str(row.get("名称", "")),
            "current_price": self._safe_float(row.get("最新价")),
            "change_pct": self._safe_float(row.get("涨跌幅")),
            "change_amt": self._safe_float(row.get("涨跌额")),
            "volume": self._safe_float(row.get("成交量")),
            "amount": self._safe_float(row.get("成交额")),
            "amplitude": self._safe_float(row.get("振幅")),
            "high": self._safe_float(row.get("最高")),
            "low": self._safe_float(row.get("最低")),
            "open": self._safe_float(row.get("今开")),
            "close": self._safe_float(row.get("昨收")),
            "turn_over_rate": self._safe_float(row.get("换手率")),
            "pe_ttm": self._safe_float(row.get("市盈率-动态")),
            "pb": self._safe_float(row.get("市净率")),
            "total_mv": self._safe_float(row.get("总市值")),
            "circ_mv": self._safe_float(row.get("流通市值")),
            "volume_ratio": self._safe_float(row.get("量比")),
        }

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        """安全转换为浮点数"""
        if val is None:
            return None
        try:
            v = float(val)
            return v if not pd.isna(v) else None
        except (ValueError, TypeError):
            return None

    # ==================== 信号层 ====================


    def _merge_batch_from_cache(self, codes, quotes_df, flow_df=None):
        """从预加载缓存合并批量行情 + 资金流向"""
        import pandas as _pd
        result_rows = []
        codes_set = set(str(c).strip().zfill(6) for c in codes)

        # 确定行情代码列
        q_code_col = None
        for c in ("代码", "code"):
            if c in quotes_df.columns:
                q_code_col = c
                break
        if q_code_col is None:
            return None

        quotes_df = quotes_df.copy()
        quotes_df["_clean_code"] = quotes_df[q_code_col].astype(str).str.strip().str.zfill(6)
        matched = quotes_df[quotes_df["_clean_code"].isin(codes_set)]

        for _, r in matched.iterrows():
            c = str(r["_clean_code"])
            price = _pd.to_numeric(r.get("最新价", r.get("current_price")), errors="coerce")
            chg = _pd.to_numeric(r.get("涨跌幅", r.get("change_pct")), errors="coerce")
            pe = _pd.to_numeric(r.get("市盈率-动态", r.get("pe_ttm")), errors="coerce")
            pb = _pd.to_numeric(r.get("市净率", r.get("pb")), errors="coerce")
            tr = _pd.to_numeric(r.get("换手率", r.get("turn_over_rate")), errors="coerce")
            amt = _pd.to_numeric(r.get("成交额", r.get("amount")), errors="coerce")
            row = {
                "code": c,
                "name": str(r.get("名称", r.get("name", ""))),
                "price": float(price) if _pd.notna(price) else None,
                "change_pct": float(chg) if _pd.notna(chg) else None,
                "turnover_rate": float(tr) if _pd.notna(tr) else None,
                "amount": float(amt) if _pd.notna(amt) else None,
                "pe_ttm": float(pe) if _pd.notna(pe) else None,
                "pb": float(pb) if _pd.notna(pb) else None,
                "main_net": None,
                "inflow": None,
                "outflow": None,
            }
            result_rows.append(row)

        # 合并资金流向
        if flow_df is not None and not flow_df.empty and result_rows:
            f_code_col = None
            for c in ("股票代码", "代码", "code"):
                if c in flow_df.columns:
                    f_code_col = c
                    break
            if f_code_col:
                fdf = flow_df.copy()
                fdf["_fc"] = fdf[f_code_col].astype(str).str.strip().str.zfill(6)
                flow_map = {}
                for _, fr in fdf[fdf["_fc"].isin(codes_set)].iterrows():
                    fc = str(fr["_fc"])
                    flow_map[fc] = fr
                for row in result_rows:
                    fr = flow_map.get(row["code"])
                    if fr is not None:
                        row["main_net"] = self._parse_money(fr.get("净额", fr.get("主力净流入-净额", 0)))
                        row["inflow"] = self._parse_money(fr.get("流入资金", 0))
                        row["outflow"] = self._parse_money(fr.get("流出资金", 0))

        if not result_rows:
            return None
        return _pd.DataFrame(result_rows)

    def get_northbound_flow(self) -> pd.DataFrame:
        """获取北向资金流向"""
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("northbound_flow")
            if cached is not None and not cached.empty:
                logger.debug("北向资金: 从预加载缓存返回")
                return cached

        try:
            df = ak.stock_hsgt_north_net_flow_in_em()
            return df
        except Exception as e:
            logger.error(f"获取北向资金流向失败: {e}")
            return pd.DataFrame()

    def get_sector_fund_flow(self) -> pd.DataFrame:
        """获取行业板块资金流向"""
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("sector_fund_flow")
            if cached is not None and not cached.empty:
                logger.debug("板块资金: 从预加载缓存返回")
                return cached

        try:
            df = ak.stock_sector_fund_flow_rank(indicator="今日")
            return df
        except Exception as e:
            logger.error(f"获取行业资金流向失败: {e}")
            return pd.DataFrame()

    def get_concept_sectors(self) -> pd.DataFrame:
        """获取概念板块列表"""
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("concept_sectors")
            if cached is not None and not cached.empty:
                logger.debug("概念板块: 从预加载缓存返回")
                return cached

        try:
            df = ak.stock_board_concept_name_em()
            return df
        except Exception as e:
            logger.error(f"获取概念板块失败: {e}")
            return pd.DataFrame()

    def get_industry_sectors(self) -> pd.DataFrame:
        """获取行业板块列表"""
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("industry_sectors")
            if cached is not None and not cached.empty:
                logger.debug("行业板块: 从预加载缓存返回")
                return cached

        try:
            df = ak.stock_board_industry_name_em()
            return df
        except Exception as e:
            logger.error(f"获取行业板块失败: {e}")
            return pd.DataFrame()

    def get_stock_fund_flow(self, code: str) -> pd.DataFrame:
        """获取个股资金流向"""
        code = _clean_code(code)
        try:
            market = "sh" if code.startswith(("5", "6")) else "sz"
            df = ak.stock_individual_fund_flow(stock=code, market=market)
            return df
        except Exception as e:
            logger.debug(f"获取个股资金流向失败 {code}: {e}")
            return pd.DataFrame()

    def get_dragon_tiger_list(self) -> pd.DataFrame:
        """获取龙虎榜数据"""
        try:
            today = datetime.now().strftime("%Y%m%d")
            df = ak.stock_lhb_detail_em(start_date=today, end_date=today)
            return df
        except Exception as e:
            logger.error(f"获取龙虎榜失败: {e}")
            return pd.DataFrame()

    # ==================== 资金面层 ====================

    def get_margin_detail(self, code: str) -> pd.DataFrame:
        """获取融资融券明细"""
        try:
            df = ak.stock_margin_detail_szse(date=datetime.now().strftime("%Y%m%d"))
            return df
        except Exception as e:
            logger.error(f"获取融资融券明细失败: {e}")
            return pd.DataFrame()

    def get_block_trade(self, code: str) -> pd.DataFrame:
        """获取大宗交易"""
        code = _clean_code(code)
        try:
            df = ak.stock_dzjy_mrmx(
                symbol=code,
                start_date=(datetime.now() - timedelta(days=30)).strftime("%Y%m%d"),
                end_date=datetime.now().strftime("%Y%m%d"),
            )
            return df
        except Exception as e:
            logger.error(f"获取大宗交易失败: {e}")
            return pd.DataFrame()

    def get_dividend_history(self, code: str) -> pd.DataFrame:
        """获取分红送转历史"""
        code = _clean_code(code)
        try:
            df = ak.stock_dividend_cninfo(symbol=code)
            return df
        except Exception as e:
            logger.error(f"获取分红送转历史失败: {e}")
            return pd.DataFrame()

    # ==================== 新闻层 ====================

    def get_stock_news(self, code: str) -> pd.DataFrame:
        """获取个股新闻"""
        code = _clean_code(code)
        try:
            df = ak.stock_news_em(symbol=code)
            return df
        except Exception as e:
            logger.debug(f"获取个股新闻失败 {code}: {e}")
            return pd.DataFrame()

    def get_cailian_news(self) -> pd.DataFrame:
        """获取财联社全球电报"""
        # 预加载缓存优先
        _store = self._get_prefetch_store()
        if _store is not None:
            cached = _store.get("cailian_news")
            if cached is not None and not cached.empty:
                logger.debug("财联社新闻: 从预加载缓存返回")
                return cached

        try:
            result = self._call_with_timeout(ak.stock_info_global_cls, _timeout=15)
            if result is None:
                return pd.DataFrame()
            return result
        except Exception as e:
            logger.error(f"获取财联社电报失败: {e}")
            return pd.DataFrame()

    # ==================== 指数数据层 ====================

    def get_index_hist(
        self,
        symbol: str = "000300",
        start_date: str = "",
        end_date: str = "",
    ) -> pd.DataFrame:
        """获取指数历史行情

        Args:
            symbol: 指数代码，默认 000300（沪深300）
            start_date: 起始日期 YYYYMMDD
            end_date: 结束日期 YYYYMMDD
        """
        if not start_date:
            start_date = (datetime.now() - timedelta(days=365)).strftime("%Y%m%d")
        if not end_date:
            end_date = datetime.now().strftime("%Y%m%d")

        try:
            result = self._call_with_timeout(
                ak.index_zh_a_hist,
                symbol=symbol, period="daily",
                start_date=start_date, end_date=end_date,
                _timeout=20,
            )
            if result is None or result.empty:
                logger.warning(f"指数 {symbol} 数据获取为空，尝试降级获取ETF数据")
                return self._get_index_from_etf(symbol, start_date, end_date)
            col_map = {
                "日期": "date", "开盘": "open", "收盘": "close",
                "最高": "high", "最低": "low", "成交量": "volume",
                "成交额": "amount", "振幅": "amplitude",
                "涨跌幅": "change_pct", "涨跌额": "change_amt",
                "换手率": "turn_over_rate",
            }
            df = result.rename(columns=col_map)
            if "date" in df.columns:
                df["date"] = pd.to_datetime(df["date"])
            logger.info(f"指数 {symbol} 历史行情获取成功: {len(df)} 条")
            return df
        except Exception as e:
            logger.warning(f"获取指数 {symbol} 行情失败: {e}，尝试降级获取ETF数据")
            return self._get_index_from_etf(symbol, start_date, end_date)

    def _get_index_from_etf(self, symbol: str, start_date: str, end_date: str) -> pd.DataFrame:
        """用沪深300ETF(510300)历史数据作为指数降级替代"""
        etf_code = "510300"  # 沪深300ETF
        try:
            df = self.get_etf_hist(etf_code, start_date=start_date, end_date=end_date)
            if not df.empty:
                logger.info(f"使用ETF {etf_code} 作为指数 {symbol} 的降级数据")
                return df
        except Exception as e:
            logger.warning(f"ETF降级获取也失败: {e}")
        return pd.DataFrame()

    # ==================== 基础数据层 ====================

    def get_financial_report(self, code: str, report_type: str = "RPT_LICO_FN_CPD") -> pd.DataFrame:
        """获取季报快照"""
        code = _clean_code(code)
        try:
            df = ak.stock_financial_abstract_ths(symbol=code)
            return df
        except Exception as e:
            logger.debug(f"获取季报快照失败 {code}: {e}")
            return pd.DataFrame()

    # ==================== ETF 专用 ====================

    def get_etf_info(self, code: str) -> dict:
        """获取 ETF 详细信息"""
        code = _clean_code(code)
        try:
            df = ak.fund_etf_info_em(symbol=code)
            if df.empty:
                return {}
            return df.iloc[0].to_dict() if len(df) > 0 else {}
        except Exception as e:
            logger.debug(f"获取 ETF 信息失败 {code}: {e}")
            return {}

    def get_etf_list(self) -> pd.DataFrame:
        """获取全量 ETF 列表"""
        try:
            df = ak.fund_etf_category_sina(symbol="ETF基金")
            if not df.empty:
                df["代码"] = df["代码"].apply(_clean_code)
            return df
        except Exception as e:
            logger.error(f"获取 ETF 列表失败: {e}")
            return pd.DataFrame()

    def get_etf_realtime_list(self) -> pd.DataFrame:
        """获取 ETF 实时行情列表"""
        return self.get_etf_spot()

    def get_etf_holdings(self, code: str) -> pd.DataFrame:
        """获取 ETF 成分股/持仓股列表

        Args:
            code: ETF 代码 (如 "510300")

        Returns:
            DataFrame with columns: [stock_code, stock_name, weight%]
        """
        code = _clean_code(code)
        # 尝试多个季度日期(最近的可用)
        from datetime import datetime as _dt
        now = _dt.now()
        quarter_dates = []
        for y in [now.year, now.year - 1]:
            for q in ["1231", "0930", "0630", "0331"]:
                quarter_dates.append(f"{y}{q}")

        for qdate in quarter_dates[:4]:  # 最多尝试4个季度
            try:
                df = self._call_with_timeout(
                    ak.fund_portfolio_hold_em, symbol=code, date=qdate, _timeout=20
                )
                if df is not None and not df.empty:
                    break
            except Exception:
                df = None
                continue

        if df is None or df.empty:
            # 最后尝试 date=""
            try:
                df = self._call_with_timeout(
                    ak.fund_portfolio_hold_em, symbol=code, date="", _timeout=20
                )
            except Exception:
                df = None

        try:
            if df is None or df.empty:
                return pd.DataFrame()

            # 标准化列名
            result = pd.DataFrame()
            col_mapping = {
                "股票代码": "stock_code",
                "季度持仓股票代码": "stock_code",
                "股票名称": "stock_name",
                "季度持仓股票名称": "stock_name",
                "占净值比例": "weight",
                "季度持仓股票占净值比例": "weight",
            }
            for src, dst in col_mapping.items():
                if src in df.columns:
                    result[dst] = df[src].values

            if "stock_code" not in result.columns:
                return pd.DataFrame()

            # 清理股票代码
            result["stock_code"] = result["stock_code"].astype(str).str.strip()
            result["stock_name"] = result["stock_name"].astype(str).str.strip()
            if "weight" in result.columns:
                result["weight"] = pd.to_numeric(result["weight"], errors="coerce").fillna(0)

            return result[["stock_code", "stock_name", "weight"]] if "weight" in result.columns else result[["stock_code", "stock_name"]]

        except Exception as e:
            logger.debug(f"获取ETF成分股失败 {code}: {e}")
            return pd.DataFrame()

    def get_stock_indicator(self, code: str) -> dict:
        """获取单只股票的PE/PB指标（补充批量接口缺失值）

        使用 stock_financial_analysis_indicator 获取个股财务指标。
        注意：此接口可能返回空数据或超时，仅作为补充手段。

        Args:
            code: 股票代码（6位A股）

        Returns:
            dict with keys: pe_ttm, pb
        """
        code = code.strip()

        # 港股（5位代码）不支持此接口
        if len(code) == 5:
            return {}

        code = code.zfill(6)
        result = {}

        # 尝试1: stock_financial_analysis_indicator（含PE/PB/ROE等）
        try:
            df = self._call_with_timeout(
                ak.stock_financial_analysis_indicator,
                symbol=code, _timeout=15,
            )
            if df is not None and not df.empty:
                # 取最新一行
                last = df.iloc[-1]
                # 常见列名：市盈率, 市净率, 摊薄每股收益 等
                for pe_col in ["市盈率", "市盈率(动态)", "pe_ttm", "PE"]:
                    if pe_col in last.index:
                        pe = pd.to_numeric(last[pe_col], errors="coerce")
                        if pd.notna(pe) and pe > 0:
                            result["pe_ttm"] = float(pe)
                            break
                for pb_col in ["市净率", "市净率(动态)", "pb", "PB"]:
                    if pb_col in last.index:
                        pb = pd.to_numeric(last[pb_col], errors="coerce")
                        if pd.notna(pb) and pb > 0:
                            result["pb"] = float(pb)
                            break
        except Exception as e:
            logger.debug(f"financial_analysis_indicator 获取指标失败 {code}: {e}")

        # 尝试2: stock_financial_analysis_indicator_em（东财源，可能被阻断）
        if not result:
            try:
                df = self._call_with_timeout(
                    ak.stock_financial_analysis_indicator_em,
                    symbol=code, _timeout=15,
                )
                if df is not None and not df.empty:
                    last = df.iloc[-1]
                    for pe_col in ["市盈率", "市盈率(动态)", "pe_ttm"]:
                        if pe_col in last.index:
                            pe = pd.to_numeric(last[pe_col], errors="coerce")
                            if pd.notna(pe) and pe > 0:
                                result["pe_ttm"] = float(pe)
                                break
                    for pb_col in ["市净率", "市净率(动态)", "pb"]:
                        if pb_col in last.index:
                            pb = pd.to_numeric(last[pb_col], errors="coerce")
                            if pd.notna(pb) and pb > 0:
                                result["pb"] = float(pb)
                                break
            except Exception as e:
                logger.debug(f"financial_analysis_indicator_em 获取指标失败 {code}: {e}")

        return result

    def _fetch_em_spot_direct(self, target_codes: set) -> Optional[pd.DataFrame]:
        """直接调用东方财富行情API获取A股实时数据（绕过akshare）

        优势：
        1. 强制IPv4，避免IPv6端点返回空响应
        2. 多端点重试（push2his / push2 / 82.push2）
        3. 自定义User-Agent/Referer，提高CDN命中率
        4. 分页获取，避免单次请求过大
        5. 增加重试机制和连接池管理

        Returns: DataFrame with columns: 代码, 名称, 最新价, 涨跌幅, 涨跌额, 成交量, 成交额,
                 振幅, 最高, 最低, 今开, 昨收, 量比, 换手率, 市盈率-动态, 市净率, 总市值, 流通市值
        """
        import requests as _req
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        # 更完整的headers，模拟真实浏览器请求
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Referer": "https://quote.eastmoney.com/",
            "Accept": "*/*",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Connection": "keep-alive",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
        }

        # 多个CDN端点，按优先级尝试
        base_urls = [
            "http://push2his.eastmoney.com/api/qt/clist/get",
            "http://push2.eastmoney.com/api/qt/clist/get",
            "http://82.push2.eastmoney.com/api/qt/clist/get",
            "https://push2his.eastmoney.com/api/qt/clist/get",
            "https://push2.eastmoney.com/api/qt/clist/get",
        ]

        # A股全量行情参数（匹配 akshare stock_zh_a_spot_em 的字段）
        params = {
            "pn": "1",
            "pz": "6000",  # 单页6000条，覆盖全部A股
            "po": "1",
            "np": "1",
            "ut": "bd1d9ddb04089700cf9c27f6f7426281",
            "fltt": "2",
            "invt": "2",
            "fid": "f12",
            "fs": "m:0 t:6,m:0 t:80,m:1 t:2,m:1 t:23,m:0 t:81 s:2048",
            "fields": "f1,f2,f3,f4,f5,f6,f7,f8,f9,f10,f12,f13,f14,f15,f16,f17,f18,f20,f21,f23,f24,f25,f22,f11,f62,f128,f136,f115,f152",
        }

        # 字段映射：f编号 → 中文列名（与akshare stock_zh_a_spot_em 一致）
        field_map = {
            "f2": "最新价", "f3": "涨跌幅", "f4": "涨跌额", "f5": "成交量",
            "f6": "成交额", "f7": "振幅", "f8": "换手率", "f9": "市盈率-动态",
            "f10": "量比", "f12": "代码", "f14": "名称", "f15": "最高",
            "f16": "最低", "f17": "今开", "f18": "昨收", "f20": "总市值",
            "f21": "流通市值", "f23": "市净率", "f24": "60日涨跌幅",
            "f25": "年初至今涨跌幅", "f22": "涨速", "f11": "5分钟涨跌",
        }

        # 创建带有重试机制的Session
        def create_session():
            session = _req.Session()
            session.headers.update(headers)
            
            # 配置重试策略
            retry_strategy = Retry(
                total=3,
                backoff_factor=0.5,
                status_forcelist=[429, 500, 502, 503, 504],
                allowed_methods=["GET"],
            )
            
            # 创建适配器
            adapter = HTTPAdapter(
                max_retries=retry_strategy,
                pool_connections=10,
                pool_maxsize=10,
            )
            
            # 挂载适配器
            session.mount("http://", adapter)
            session.mount("https://", adapter)
            
            return session

        for base_url in base_urls:
            try:
                session = create_session()
                # 分别设置连接超时和读取超时
                resp = session.get(base_url, params=params, timeout=(5, 15))
                resp.raise_for_status()
                data = resp.json()

                if not data or data.get("rc") != 0 or not data.get("data"):
                    continue

                diff = data["data"].get("diff", {})
                if not diff:
                    continue

                # 解析数据
                rows = []
                for item in diff.values():
                    row = {}
                    for f_key, col_name in field_map.items():
                        val = item.get(f_key, "-")
                        if val == "-":
                            row[col_name] = None
                        else:
                            row[col_name] = val
                    rows.append(row)

                if not rows:
                    continue

                df = pd.DataFrame(rows)

                # 只返回目标代码的数据
                if "代码" in df.columns:
                    df["代码"] = df["代码"].astype(str).str.strip()
                    df = df[df["代码"].apply(lambda x: x.zfill(6)).isin(target_codes)]

                logger.info(f"东财直连API获取 {len(df)} 只A股行情 (endpoint: {base_url.split('//')[1].split('/')[0]})")
                return df

            except Exception as e:
                logger.debug(f"东财直连API失败 ({base_url.split('//')[1].split('/')[0]}): {e}")
                continue

        # 所有端点都失败，尝试 akshare 作为最后降级
        try:
            df = self._call_with_timeout(ak.stock_zh_a_spot_em, _timeout=60)
            if df is not None and not df.empty:
                logger.info("东财直连API全部失败，akshare降级成功")
                return df
        except Exception as e:
            logger.warning(f"东财行情所有获取方式失败: {e}")

        return None

    def _fetch_tencent_quote(self, code: str) -> Optional[dict]:
        """通过腾讯股票API获取实时行情

        腾讯API格式：http://qt.gtimg.cn/q=sh600036
        响应格式：v_sh600036="1~招商银行~600036~37.02~37.15~37.10~..."
        字段以~分隔，顺序为：
        0:未知 1:名称 2:代码 3:当前价 4:昨收 5:今开 6:成交量(手) 7:外盘 8:内盘
        9-28:买卖五档 29:未知 30:时间戳 31:涨跌额 32:涨跌幅 33:最高 34:最低
        35:当前价/成交量/成交额 36:成交量(手) 37:成交额(万) 38:换手率 39:市盈率
        40:未知 41:最高 42:最低 43:振幅 44:流通市值(亿) 45:总市值(亿) 46:市净率
        47:涨停价 48:跌停价

        Args:
            code: 股票代码（6位A股/ETF 或 5位港股）

        Returns:
            dict with quote data or None
        """
        import requests as _req

        # 判断市场前缀
        if len(code) == 5:
            # 港股
            symbol = f"hk{code}"
        else:
            # A股/ETF
            code = code.zfill(6)
            if code.startswith(("6", "5")):
                symbol = f"sh{code}"
            else:
                symbol = f"sz{code}"

        url = f"http://qt.gtimg.cn/q={symbol}"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
            "Referer": "https://finance.qq.com/",
        }

        try:
            resp = _req.get(url, timeout=(5, 10), headers=headers)
            resp.raise_for_status()
            text = resp.text.strip()

            # 解析响应：v_sh600036="1~招商银行~600036~..."
            if not text or "=" not in text:
                return None

            # 提取引号内的数据
            data_str = text.split("=", 1)[1].strip('" ;')
            if not data_str:
                return None

            fields = data_str.split("~")
            if len(fields) < 40:
                return None

            # 解析字段
            name = fields[1]
            stock_code = fields[2]
            current_price = self._safe_float(fields[3])
            prev_close = self._safe_float(fields[4])
            open_price = self._safe_float(fields[5])
            volume = self._safe_float(fields[6])  # 成交量（手）
            change_amt = self._safe_float(fields[31])
            change_pct = self._safe_float(fields[32])
            high = self._safe_float(fields[33])
            low = self._safe_float(fields[34])
            amount = self._safe_float(fields[37])  # 成交额（万）
            turnover_rate = self._safe_float(fields[38])
            pe_ttm = self._safe_float(fields[39])
            amplitude = self._safe_float(fields[43])
            total_mv = self._safe_float(fields[45])  # 总市值（亿）
            circ_mv = self._safe_float(fields[44])  # 流通市值（亿）
            pb = self._safe_float(fields[46])

            # 转换市值单位：亿 → 元
            if total_mv is not None:
                total_mv = total_mv * 1e8
            if circ_mv is not None:
                circ_mv = circ_mv * 1e8

            logger.info(f"腾讯API获取成功 {code}")
            return {
                "code": stock_code,
                "name": name,
                "current_price": current_price,
                "change_pct": change_pct,
                "change_amt": change_amt,
                "volume": volume,
                "amount": amount,
                "amplitude": amplitude,
                "high": high,
                "low": low,
                "open": open_price,
                "close": prev_close,
                "turn_over_rate": turnover_rate,
                "pe_ttm": pe_ttm,
                "pb": pb,
                "total_mv": total_mv,
                "circ_mv": circ_mv,
                "volume_ratio": None,
            }

        except Exception as e:
            logger.debug(f"腾讯API获取失败 {code}: {e}")
            return None

    def _search_stock_by_name(self, name: str) -> Optional[str]:
        """通过股票名称搜索股票代码

        使用腾讯智能搜索API：https://smartbox.gtimg.cn/s3/?v=2&q=NAME&t=all&c=1
        返回格式：v_hint="sh~600036~招商银行~zsyh~GP-A^hk~03968~招商银行~zsyh~GP"
        优先返回A股代码（6位数字），其次港股（5位数字）

        Args:
            name: 股票名称（如"招商银行"）

        Returns:
            股票代码字符串，未找到返回None
        """
        import requests as _req
        import re

        url = "https://smartbox.gtimg.cn/s3/"
        params = {
            "v": "2",
            "q": name,
            "t": "all",
            "c": "1",
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0",
            "Referer": "https://finance.qq.com/",
        }

        try:
            resp = _req.get(url, params=params, timeout=(5, 10), headers=headers)
            resp.raise_for_status()
            text = resp.text.strip()

            # 解析响应：v_hint="sh~600036~招商银行~zsyh~GP-A^hk~03968~招商银行~zsyh~GP"
            match = re.search(r'v_hint="([^"]*)"', text)
            if not match:
                logger.debug(f"腾讯搜索API无结果: {name}")
                return None

            hint_str = match.group(1)
            if not hint_str:
                return None

            # 分割多个结果（用^分隔）
            results = hint_str.split("^")
            
            # 优先选择A股（sh~或sz~开头，代码为6位数字）
            for result in results:
                parts = result.split("~")
                if len(parts) >= 3:
                    market = parts[0]  # sh, sz, hk, us等
                    code = parts[1]
                    stock_name = parts[2]
                    
                    # A股判断：sh或sz开头，代码为6位数字
                    if market in ("sh", "sz") and code.isdigit() and len(code) == 6:
                        logger.info(f"腾讯搜索API找到A股: {name} -> {market}{code}({stock_name})")
                        return code
            
            # 没找到A股，尝试港股（hk开头，代码为5位数字）
            for result in results:
                parts = result.split("~")
                if len(parts) >= 3:
                    market = parts[0]
                    code = parts[1]
                    stock_name = parts[2]
                    
                    if market == "hk" and code.isdigit() and len(code) == 5:
                        logger.info(f"腾讯搜索API找到港股: {name} -> {market}{code}({stock_name})")
                        return code
            
            # 没找到匹配的股票
            logger.debug(f"腾讯搜索API未找到匹配的股票: {name}")
            return None

        except Exception as e:
            logger.debug(f"腾讯搜索API失败 {name}: {e}")
            return None

    def get_stock_batch_quotes(self, codes: list[str]) -> pd.DataFrame:
        """批量获取个股实时行情（多源合并，最大化数据覆盖）

        策略：先用资金流向接口获取基础数据+资金流向，再用东财/新浪补充PE/PB等缺失字段。
        最终合并所有数据源，确保覆盖率和字段完整性。

        Args:
            codes: 股票代码列表

        Returns:
            DataFrame with columns: [code, name, price, change_pct, turnover_rate, amount, pe_ttm, pb, main_net, inflow, outflow]
        """
        if not codes:
            return pd.DataFrame()

        # 预加载缓存优先（合并行情+资金流向）
        _store = self._get_prefetch_store()
        if _store is not None:
            _quotes = _store.get("stock_quotes")
            _flow = _store.get("stock_fund_flow")
            if _quotes is not None and not _quotes.empty:
                _result = self._merge_batch_from_cache(codes, _quotes, _flow)
                if _result is not None and not _result.empty:
                    logger.debug(f"批量行情: 从预加载缓存返回 {len(_result)}/{len(codes)} 只")
                    return _result


        # 分离 A 股代码（6位）、港股代码（5位）和美股代码（字母）
        a_codes = set()
        hk_codes = set()
        us_codes = set()
        for c in codes:
            c_clean = c.strip()
            # 去掉市场前缀（sh/sz/SZ/SH）
            if c_clean.startswith(("sh", "sz", "SH", "SZ")):
                c_clean = c_clean[2:]
            if not c_clean:
                continue
            if c_clean.isalpha():
                us_codes.add(c_clean.upper())
            elif len(c_clean) == 5 and c_clean.isdigit():
                hk_codes.add(c_clean)
            else:
                a_codes.add(c_clean.zfill(6))

        target_codes_set = a_codes  # A股的目标集合
        # 用字典累积各股票数据，多源合并
        stock_data = {}  # code -> dict

        # === 美股数据源: 逐只调用腾讯API ===
        if us_codes:
            us_ok = 0
            for us_code in list(us_codes)[:20]:
                try:
                    quote = self._get_us_stock_quote(us_code)
                    if quote and quote.get("current_price"):
                        stock_data[us_code] = {
                            "code": us_code,
                            "name": quote.get("name", ""),
                            "price": quote.get("current_price"),
                            "change_pct": quote.get("change_pct"),
                            "turnover_rate": None,
                            "amount": quote.get("amount"),
                            "pe_ttm": quote.get("pe_ttm"),
                            "pb": None,
                            "main_net": None,
                            "inflow": None,
                            "outflow": None,
                        }
                        us_ok += 1
                except Exception:
                    pass
            if us_ok > 0:
                logger.info(f"美股接口获取 {us_ok} 只美股行情")

        # === 港股数据源: stock_hk_spot（新浪源，不走东财代理） ===
        if hk_codes:
            try:
                df = self._call_with_timeout(ak.stock_hk_spot, _timeout=60)
                if df is not None and not df.empty:
                    code_col = "代码" if "代码" in df.columns else "code"
                    df[code_col] = df[code_col].astype(str).str.strip()
                    filtered = df[df[code_col].isin(hk_codes)]
                    for _, r in filtered.iterrows():
                        c = str(r[code_col]).strip()
                        price_val = pd.to_numeric(r.get("最新价", None), errors="coerce")
                        chg_val = pd.to_numeric(r.get("涨跌幅", None), errors="coerce")
                        amt_val = pd.to_numeric(r.get("成交额", None), errors="coerce")
                        stock_data[c] = {
                            "code": c,
                            "name": str(r.get("中文名称", r.get("名称", ""))),
                            "price": price_val if pd.notna(price_val) else None,
                            "change_pct": chg_val if pd.notna(chg_val) else None,
                            "turnover_rate": None,  # 新浪港股无换手率
                            "amount": amt_val if pd.notna(amt_val) else None,
                            "pe_ttm": None,  # 新浪港股无PE
                            "pb": None,      # 新浪港股无PB
                            "main_net": None,
                            "inflow": None,
                            "outflow": None,
                        }
                    logger.info(f"港股接口获取 {len(filtered)} 只港股行情")
            except Exception as e:
                logger.warning(f"港股接口批量获取失败: {e}")

        # === 数据源1: stock_fund_flow_individual（最新价+涨跌幅+资金流向） ===
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_fund_flow_individual, "tencent_batch_quote", _timeout=60)
            if df is not None and not df.empty:
                code_col = "股票代码" if "股票代码" in df.columns else "代码"
                df[code_col] = df[code_col].astype(str).str.strip()
                df_codes = df[code_col].apply(lambda x: x.strip().zfill(6))
                filtered = df[df_codes.isin(target_codes_set)]
                for _, r in filtered.iterrows():
                    c = str(r[code_col]).strip().zfill(6)
                    stock_data[c] = {
                        "code": c,
                        "name": str(r.get("股票简称", r.get("名称", ""))),
                        "price": pd.to_numeric(r.get("最新价", 0), errors="coerce"),
                        "change_pct": pd.to_numeric(r.get("涨跌幅", 0), errors="coerce"),
                        "turnover_rate": pd.to_numeric(r.get("换手率", 0), errors="coerce"),
                        "amount": self._parse_money(r.get("成交额", 0)),
                        "pe_ttm": None,  # 该接口不含PE
                        "pb": None,      # 该接口不含PB
                        "main_net": self._parse_money(r.get("净额", 0)),
                        "inflow": self._parse_money(r.get("流入资金", 0)),
                        "outflow": self._parse_money(r.get("流出资金", 0)),
                    }
                logger.info(f"资金流向接口获取 {len(filtered)} 只个股行情")
        except Exception as e:
            logger.warning(f"资金流向接口批量获取失败: {e}")

        # === 数据源2: 东财全量行情（补充PE/PB/换手率等缺失字段） ===
        # 直接调用东方财富 API（绕过 akshare，避免 IPv6/CDN 不稳定问题）
        try:
            df = self._fetch_em_spot_direct(target_codes_set)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                df_codes = df[code_col].apply(lambda x: x.strip().zfill(6))
                filtered = df[df_codes.isin(target_codes_set)]
                for _, r in filtered.iterrows():
                    c = str(r[code_col]).strip().zfill(6)
                    pe_val = pd.to_numeric(r.get("市盈率-动态", None), errors="coerce")
                    pb_val = pd.to_numeric(r.get("市净率", None), errors="coerce")
                    tr_val = pd.to_numeric(r.get("换手率", None), errors="coerce")
                    amt_val = pd.to_numeric(r.get("成交额", None), errors="coerce")
                    price_val = pd.to_numeric(r.get("最新价", None), errors="coerce")
                    chg_val = pd.to_numeric(r.get("涨跌幅", None), errors="coerce")

                    if c in stock_data:
                        # 合并：只补充缺失字段
                        d = stock_data[c]
                        if d.get("pe_ttm") is None and pd.notna(pe_val):
                            d["pe_ttm"] = pe_val
                        if d.get("pb") is None and pd.notna(pb_val):
                            d["pb"] = pb_val
                        if (d.get("turnover_rate") is None or d.get("turnover_rate", 0) == 0) and pd.notna(tr_val):
                            d["turnover_rate"] = tr_val
                        if (d.get("amount") is None or d.get("amount", 0) == 0) and pd.notna(amt_val):
                            d["amount"] = amt_val
                        if (d.get("price") is None or d.get("price", 0) == 0) and pd.notna(price_val) and price_val > 0:
                            d["price"] = price_val
                        if (d.get("change_pct") is None or d.get("change_pct", 0) == 0) and pd.notna(chg_val) and chg_val != 0:
                            d["change_pct"] = chg_val
                        if d.get("main_net", 0) == 0 or d.get("main_net") is None:
                            # 东财无资金流向，保持原值
                            pass
                    else:
                        # 新增：该股票在数据源1中未找到
                        stock_data[c] = {
                            "code": c,
                            "name": str(r.get("名称", "")),
                            "price": price_val if pd.notna(price_val) else None,
                            "change_pct": chg_val if pd.notna(chg_val) else None,
                            "turnover_rate": tr_val if pd.notna(tr_val) else None,
                            "amount": amt_val if pd.notna(amt_val) else None,
                            "pe_ttm": pe_val if pd.notna(pe_val) else None,
                            "pb": pb_val if pd.notna(pb_val) else None,
                            "main_net": None,
                            "inflow": None,
                            "outflow": None,
                        }
                logger.info(f"东财补充行情: 已覆盖 {len(stock_data) & len(target_codes_set)} 只")
        except Exception as e:
            logger.warning(f"东财补充行情失败: {e}")

        # === 数据源3: 新浪（补充仍未覆盖的股票） ===
        try:
            df = self._call_with_timeout_and_monitor(ak.stock_zh_a_spot, "sina_stock_quote", _timeout=60)
            if df is not None and not df.empty:
                code_col = "代码" if "代码" in df.columns else "code"
                df[code_col] = df[code_col].astype(str).str.strip()
                df_codes = df[code_col].apply(lambda x: x.strip().zfill(6))
                # 只取尚未覆盖的
                missing_codes = target_codes_set - set(stock_data.keys())
                if missing_codes:
                    filtered = df[df_codes.isin(missing_codes)]
                    for _, r in filtered.iterrows():
                        c = str(r[code_col]).strip().zfill(6)
                        if c in stock_data:
                            continue  # 已有则跳过
                        price_val = pd.to_numeric(r.get("最新价", None), errors="coerce")
                        chg_val = pd.to_numeric(r.get("涨跌幅", None), errors="coerce")
                        amt_val = pd.to_numeric(r.get("成交额", None), errors="coerce")
                        stock_data[c] = {
                            "code": c,
                            "name": str(r.get("名称", "")),
                            "price": price_val if pd.notna(price_val) else None,
                            "change_pct": chg_val if pd.notna(chg_val) else None,
                            "turnover_rate": None,
                            "amount": amt_val if pd.notna(amt_val) else None,
                            "pe_ttm": None,
                            "pb": None,
                            "main_net": None,
                            "inflow": None,
                            "outflow": None,
                        }
                logger.info(f"新浪补充行情完成，总覆盖 {len(stock_data)} 只")
        except Exception as e:
            logger.warning(f"新浪补充行情失败: {e}")

        # === 数据源4: 港股历史数据回退（spot未覆盖的港股，用腾讯日K线） ===
        missing_hk = hk_codes - set(stock_data.keys())
        if missing_hk:
            for hk_code in list(missing_hk)[:20]:  # 限制最多20只
                try:
                    df_hist = self._call_with_timeout(
                        ak.stock_hk_daily,
                        symbol=hk_code, adjust="qfq", _timeout=15,
                    )
                    if df_hist is not None and not df_hist.empty:
                        # 腾讯港股列名: date, open, high, low, close, volume
                        df_hist["date"] = pd.to_datetime(df_hist["date"], errors="coerce")
                        df_hist = df_hist.dropna(subset=["date"]).sort_values("date")
                        if len(df_hist) >= 2:
                            close = pd.to_numeric(df_hist["close"], errors="coerce")
                            last_price = float(close.iloc[-1])
                            prev_price = float(close.iloc[-2])
                            chg = round((last_price / prev_price - 1) * 100, 2)
                            stock_data[hk_code] = {
                                "code": hk_code,
                                "name": "",
                                "price": last_price,
                                "change_pct": chg,
                                "turnover_rate": None,
                                "amount": None,
                                "pe_ttm": None,
                                "pb": None,
                                "main_net": None,
                                "inflow": None,
                                "outflow": None,
                            }
                except Exception:
                    pass

        # === 补全缺失的PE/PB/换手率（逐只调用指标接口） ===
        stocks_needing_pe = [c for c, d in stock_data.items()
                            if d.get("pe_ttm") is None or d.get("pb") is None or d.get("turnover_rate") is None]
        if stocks_needing_pe:
            pe_filled = 0
            for c in stocks_needing_pe[:30]:  # 限制最多30只
                try:
                    indicator = self.get_stock_indicator(c)
                    if indicator:
                        d = stock_data[c]
                        if d.get("pe_ttm") is None and indicator.get("pe_ttm") is not None:
                            d["pe_ttm"] = indicator["pe_ttm"]
                            pe_filled += 1
                        if d.get("pb") is None and indicator.get("pb") is not None:
                            d["pb"] = indicator["pb"]
                        if (d.get("turnover_rate") is None) and indicator.get("turnover_rate") is not None:
                            d["turnover_rate"] = indicator["turnover_rate"]
                except Exception:
                    pass
            if pe_filled > 0:
                logger.info(f"指标接口补充 PE/PB: {pe_filled} 只")

        if not stock_data:
            return pd.DataFrame()

        # 构建结果 DataFrame
        result = pd.DataFrame(stock_data.values())
        # 确保所有数值列类型正确
        for col in ["price", "change_pct", "turnover_rate", "amount", "pe_ttm", "pb", "main_net", "inflow", "outflow"]:
            if col in result.columns:
                result[col] = pd.to_numeric(result[col], errors="coerce")
        # NaN → None（方便下游判断缺失值）
        result = result.where(result.notna(), None)

        logger.info(f"批量获取个股行情完成: {len(result)}/{len(codes)} 只覆盖")
        return result

    def get_last_trade_date(self) -> str:
        """获取最近交易日期（不依赖个股数据）

        使用高流动性股票（600000 浦发银行）的历史K线获取最近交易日。
        非交易日（周末/节假日）也能正确返回上一个交易日的日期。

        Returns:
            日期字符串 "YYYY-MM-DD"，失败返回空字符串
        """
        # 尝试1: 腾讯数据源
        try:
            end_date = datetime.now().strftime("%Y%m%d")
            start_date = (datetime.now() - timedelta(days=10)).strftime("%Y%m%d")
            df = self._call_with_timeout(
                ak.stock_zh_a_hist_tx,
                symbol="sh600000", start_date=start_date, end_date=end_date,
                adjust="qfq", _timeout=15,
            )
            if df is not None and not df.empty:
                df["date"] = pd.to_datetime(df["date"])
                last_date = df["date"].max()
                return last_date.strftime("%Y-%m-%d")
        except Exception as e:
            logger.debug(f"腾讯获取最近交易日失败: {e}")

        # 尝试2: 东财数据源
        try:
            end_date = datetime.now().strftime("%Y%m%d")
            start_date = (datetime.now() - timedelta(days=10)).strftime("%Y%m%d")
            df = self._call_with_timeout(
                ak.stock_zh_a_hist,
                symbol="600000", period="daily",
                start_date=start_date, end_date=end_date, adjust="qfq",
                _timeout=15,
            )
            if df is not None and not df.empty:
                date_col = "日期" if "日期" in df.columns else "date"
                df[date_col] = pd.to_datetime(df[date_col])
                last_date = df[date_col].max()
                return last_date.strftime("%Y-%m-%d")
        except Exception as e:
            logger.debug(f"东财获取最近交易日失败: {e}")

        # 尝试3: 用 akshare 交易日历
        try:
            df = self._call_with_timeout(ak.tool_trade_date_hist_sina, _timeout=15)
            if df is not None and not df.empty:
                date_col = df.columns[0]
                dates = pd.to_datetime(df[date_col])
                today = pd.Timestamp.now().normalize()
                past_dates = dates[dates <= today]
                if not past_dates.empty:
                    return past_dates.max().strftime("%Y-%m-%d")
        except Exception as e:
            logger.debug(f"交易日历获取最近交易日失败: {e}")

        return ""

    @staticmethod
    def _parse_money_series(series) -> pd.Series:
        """解析带单位的金额 Series（如 '2.02亿', '348.43万'）为 float（元）"""
        def _parse_one(val):
            if val is None or (isinstance(val, float) and pd.isna(val)):
                return 0.0
            try:
                if isinstance(val, (int, float)):
                    return float(val)
                s = str(val).strip()
                if s.endswith("亿"):
                    return float(s[:-1]) * 1e8
                elif s.endswith("万"):
                    return float(s[:-1]) * 1e4
                else:
                    return float(s)
            except (ValueError, TypeError):
                return 0.0
        return series.apply(_parse_one)

    def get_stock_period_returns(self, code: str) -> dict:
        """获取个股近30日/15日/7日/当日收益

        优先腾讯数据源，东财降级备选。港股使用 stock_hk_hist_em。
        非交易日也能返回最近交易日的数据。

        Args:
            code: 股票代码（6位A股 或 5位港股）

        Returns:
            dict with keys: return_30d, return_15d, return_7d, return_today, last_trade_date, last_close
        """
        code_raw = code.strip()

        # === 美股路径 ===
        if code_raw.isalpha():
            return self._get_us_period_returns(code_raw.upper())

        # A股代码固定6位，5位一定是港股
        is_hk = len(code_raw) == 5

        # === 港股路径 ===
        if is_hk:
            return self._get_hk_period_returns(code_raw)

        # === A股路径 ===
        code = _clean_code(code_raw)

        # 尝试1: 腾讯数据源（稳定直连，非交易日也能返回历史数据）
        try:
            end_date = datetime.now().strftime("%Y%m%d")
            start_date = (datetime.now() - timedelta(days=90)).strftime("%Y%m%d")
            # 腾讯接口需要 sh/sz 前缀
            symbol = f"sh{code}" if code.startswith(("6", "5")) else f"sz{code}"

            df = self._call_with_timeout(
                ak.stock_zh_a_hist_tx,
                symbol=symbol, start_date=start_date, end_date=end_date,
                adjust="qfq", _timeout=45,
            )
            if df is not None and not df.empty:
                # 腾讯列名: date, open, close, high, low, amount
                df["date"] = pd.to_datetime(df["date"], errors="coerce")
                df = df.dropna(subset=["date"]).sort_values("date")
                close = pd.to_numeric(df["close"], errors="coerce")

                if len(close) == 0:
                    raise ValueError("腾讯K线无有效收盘价")

                result = {}
                # 最近交易日
                result["last_trade_date"] = df["date"].iloc[-1].strftime("%Y-%m-%d")
                # 最近交易日的收盘价
                result["last_close"] = float(close.iloc[-1]) if len(close) > 0 else None

                # 当日收益（最近两个交易日的涨跌）
                if len(close) >= 2:
                    result["return_today"] = round((close.iloc[-1] / close.iloc[-2] - 1) * 100, 2)
                else:
                    result["return_today"] = 0.0

                # N日收益
                for days, key in [(7, "return_7d"), (15, "return_15d"), (30, "return_30d")]:
                    if len(close) > days:
                        result[key] = round((close.iloc[-1] / close.iloc[-(days + 1)] - 1) * 100, 2)
                    else:
                        result[key] = None

                logger.debug(f"腾讯获取个股收益成功 {code}: last_date={result.get('last_trade_date')}")
                return result

        except Exception as e:
            logger.debug(f"腾讯获取个股收益失败 {code}: {e}")

        # 尝试2: 东财数据源（降级备选）
        try:
            end_date = datetime.now().strftime("%Y%m%d")
            start_date = (datetime.now() - timedelta(days=90)).strftime("%Y%m%d")

            df = self._call_with_timeout(
                ak.stock_zh_a_hist,
                symbol=code, period="daily",
                start_date=start_date, end_date=end_date, adjust="qfq",
                _timeout=45,
            )
            if df is not None and not df.empty:
                # 东财列名: 日期, 收盘
                date_col = "日期" if "日期" in df.columns else "date"
                close_col = "收盘" if "收盘" in df.columns else "close"
                df[date_col] = pd.to_datetime(df[date_col], errors="coerce")
                df = df.dropna(subset=[date_col]).sort_values(date_col)
                close = pd.to_numeric(df[close_col], errors="coerce")

                if len(close) == 0:
                    return {}

                result = {}
                result["last_trade_date"] = df[date_col].iloc[-1].strftime("%Y-%m-%d")
                result["last_close"] = float(close.iloc[-1]) if len(close) > 0 else None

                if len(close) >= 2:
                    result["return_today"] = round((close.iloc[-1] / close.iloc[-2] - 1) * 100, 2)
                else:
                    result["return_today"] = 0.0

                for days, key in [(7, "return_7d"), (15, "return_15d"), (30, "return_30d")]:
                    if len(close) > days:
                        result[key] = round((close.iloc[-1] / close.iloc[-(days + 1)] - 1) * 100, 2)
                    else:
                        result[key] = None

                return result

        except Exception as e:
            logger.debug(f"东财获取个股收益也失败 {code}: {e}")

        return {}

    def _get_hk_period_returns(self, code: str) -> dict:
        """获取港股近30日/15日/7日/当日收益

        使用 stock_hk_daily（腾讯源），支持非交易日数据。

        Args:
            code: 港股代码（5位，如 00700）

        Returns:
            dict with keys: return_30d, return_15d, return_7d, return_today, last_trade_date, last_close
        """
        try:
            df = self._call_with_timeout(
                ak.stock_hk_daily,
                symbol=code, adjust="qfq", _timeout=45,
            )
            if df is None or df.empty:
                return {}

            # 腾讯港股列名: date, open, high, low, close, volume
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"]).sort_values("date")

            # 只取最近90天数据（用 pd.Timestamp 比较）
            cutoff = pd.Timestamp.now() - pd.Timedelta(days=90)
            df = df[df["date"] >= cutoff]

            close = pd.to_numeric(df["close"], errors="coerce").dropna()

            if len(close) == 0:
                return {}

            result = {}
            result["last_trade_date"] = df["date"].iloc[-1].strftime("%Y-%m-%d")
            result["last_close"] = float(close.iloc[-1]) if len(close) > 0 else None

            if len(close) >= 2:
                result["return_today"] = round((close.iloc[-1] / close.iloc[-2] - 1) * 100, 2)
            else:
                result["return_today"] = 0.0

            for days, key in [(7, "return_7d"), (15, "return_15d"), (30, "return_30d")]:
                if len(close) > days:
                    result[key] = round((close.iloc[-1] / close.iloc[-(days + 1)] - 1) * 100, 2)
                else:
                    result[key] = None

            logger.debug(f"港股获取收益成功 {code}: last_date={result.get('last_trade_date')}")
            return result

        except Exception as e:
            logger.debug(f"港股获取收益失败 {code}: {e}")
            return {}

    def _get_us_period_returns(self, code: str) -> dict:
        """获取美股近30日/15日/7日/当日收益

        使用腾讯美股日K线API，获取近60天数据计算收益。

        Args:
            code: 美股代码（如 AAPL, NVDA）

        Returns:
            dict with keys: return_30d, return_15d, return_7d, return_today, last_trade_date, last_close
        """
        try:
            df = self._get_us_stock_hist(code)
            if df is None or df.empty:
                return {}

            close = pd.to_numeric(df["close"], errors="coerce").dropna()
            if len(close) == 0:
                return {}

            result = {}
            result["last_trade_date"] = df["date"].iloc[-1].strftime("%Y-%m-%d")
            result["last_close"] = float(close.iloc[-1])

            if len(close) >= 2:
                result["return_today"] = round((close.iloc[-1] / close.iloc[-2] - 1) * 100, 2)
            else:
                result["return_today"] = 0.0

            for days, key in [(7, "return_7d"), (15, "return_15d"), (30, "return_30d")]:
                if len(close) > days:
                    result[key] = round((close.iloc[-1] / close.iloc[-(days + 1)] - 1) * 100, 2)
                else:
                    result[key] = None

            logger.debug(f"美股获取收益成功 {code}: last_date={result.get('last_trade_date')}")
            return result

        except Exception as e:
            logger.debug(f"美股获取收益失败 {code}: {e}")
            return {}

    # Class-level cache for batch fund flow data

    # Reference to module-level ETF pool for external access
    _BUILTIN_ETF_POOL = None  # Set after module load

    def get_stock_fund_flow_summary(self, code: str) -> dict:
        """获取个股资金流向摘要（净流入/流入/流出）

        优先使用缓存的批量数据，其次逐只获取。

        Args:
            code: 股票代码

        Returns:
            dict with keys: main_net, inflow, outflow
        """
        code = _clean_code(code)

        # 方案1: 批量接口（带缓存，300秒有效）
        try:
            import time
            now = time.time()
            if (AStockDataProvider._fund_flow_cache is None or
                    now - AStockDataProvider._fund_flow_cache_time > 300):
                df = self._call_with_timeout(ak.stock_fund_flow_individual, _timeout=60)
                if df is not None and not df.empty:
                    AStockDataProvider._fund_flow_cache = df
                    AStockDataProvider._fund_flow_cache_time = now
                else:
                    raise ValueError("batch fund flow data empty")

            df = AStockDataProvider._fund_flow_cache
            if df is not None and not df.empty:
                code_col = "股票代码" if "股票代码" in df.columns else "代码"
                df[code_col] = df[code_col].astype(str).str.strip()
                row = df[df[code_col] == code]
                if not row.empty:
                    r = row.iloc[0]
                    result = {}
                    net_col = "净额" if "净额" in r.index else "主力净流入"
                    result["main_net"] = self._parse_money(r.get(net_col, 0))
                    inflow_col = "流入资金" if "流入资金" in r.index else "主力净流入"
                    result["inflow"] = self._parse_money(r.get(inflow_col, 0))
                    outflow_col = "流出资金" if "流出资金" in r.index else ""
                    result["outflow"] = self._parse_money(r.get(outflow_col, 0)) if outflow_col else 0
                    amt_col = "成交额" if "成交额" in r.index else ""
                    result["amount"] = self._parse_money(r.get(amt_col, 0)) if amt_col else 0
                    return result
        except Exception as e:
            logger.debug(f"batch fund flow failed {code}: {e}")

        # 方案2: 逐只获取（stock_individual_fund_flow）
        try:
            market = "sh" if code.startswith(("5", "6")) else "sz"
            df = self._call_with_timeout(
                ak.stock_individual_fund_flow, stock=code, market=market, _timeout=20
            )
            if df is not None and not df.empty:
                r = df.iloc[-1]
                result = {}
                for col_name in ["主力净流入-净额", "主力净流入", "净额"]:
                    if col_name in r.index:
                        result["main_net"] = self._parse_money(r[col_name])
                        break
                result.setdefault("main_net", 0)
                result.setdefault("inflow", 0)
                result.setdefault("outflow", 0)
                result.setdefault("amount", 0)
                return result
        except Exception as e:
            logger.debug(f"individual fund flow failed {code}: {e}")

        return {}
    @staticmethod
    def _parse_money(val) -> float:
        """解析带单位的金额字符串（如 '2.02亿', '348.43万'）为 float（元）"""
        if val is None:
            return 0
        try:
            if isinstance(val, (int, float)):
                return float(val)
            s = str(val).strip()
            if s.endswith("亿"):
                return float(s[:-1]) * 1e8
            elif s.endswith("万"):
                return float(s[:-1]) * 1e4
            else:
                return float(s)
        except (ValueError, TypeError):
            return 0



    def get_data_completeness_report(self, code, quote):
        """获取数据完整性报告"""
        fields = {
            "current_price": quote.get("current_price"),
            "change_pct": quote.get("change_pct"),
            "volume": quote.get("volume"),
            "amount": quote.get("amount"),
            "open": quote.get("open"),
            "high": quote.get("high"),
            "low": quote.get("low"),
            "close": quote.get("close"),
            "turn_over_rate": quote.get("turn_over_rate"),
        }
        total = len(fields)
        available = sum(1 for v in fields.values() if v is not None)
        missing = [k for k, v in fields.items() if v is None]
        return {
            "code": code,
            "total_fields": total,
            "available_fields": available,
            "missing_fields": missing,
            "completeness": round(available / total, 2) if total > 0 else 0,
        }

    def get_etf_with_fallback(self, code, name=""):
        """获取ETF数据，带内置池兜底"""
        try:
            spot_df = self.get_etf_spot()
            if spot_df is not None and not spot_df.empty:
                matched = spot_df[spot_df["code"] == code]
                if not matched.empty:
                    row = matched.iloc[0]
                    return {"code": code, "name": str(row.get("name", name)), "current_price": row.get("current_price"), "change_pct": row.get("change_pct"), "data_source": "realtime"}
        except Exception as e:
            logger.debug(f"realtime fetch failed {code}: {e}")
        for etf in self._BUILTIN_ETF_POOL:
            if etf.get("code") == code:
                return {"code": code, "name": etf.get("name", name), "industry": etf.get("industry", ""), "sub_industry": etf.get("sub_industry", ""), "current_price": None, "data_source": "builtin_pool"}
        return {"code": code, "name": name, "data_source": "unavailable"}


# 全局实例
_data_provider: Optional[AStockDataProvider] = None



# Populate class attribute from module-level variable
AStockDataProvider._BUILTIN_ETF_POOL = _BUILTIN_ETF_POOL

def get_data_provider() -> AStockDataProvider:
    """获取全局数据提供者实例"""
    global _data_provider
    if _data_provider is None:
        _data_provider = AStockDataProvider()
    return _data_provider
