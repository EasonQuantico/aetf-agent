"""
混合数据提供者

结合悟道 MCP 和 akshare 的优势：
- 悟道 MCP：稳定、实时、专业分析工具
- akshare：ETF 持仓穿透、融资融券等补充数据
- 预加载缓存：离线兜底

数据源优先级：
1. 预加载缓存（最快）
2. 悟道 MCP（稳定、功能丰富）
3. akshare（兜底、补充数据）
"""

import os
import pandas as pd
from typing import Optional, List, Dict, Any, Union
from datetime import datetime, timedelta
from loguru import logger

from core.data.astock.provider import AStockDataProvider, _clean_code


class HybridDataProvider:
    """混合数据提供者
    
    集成悟道 MCP 和 akshare，提供最优的数据获取策略
    """
    
    def __init__(self, wudao_api_key: Optional[str] = None):
        """初始化混合数据提供者
        
        Args:
            wudao_api_key: 悟道 API Key（可选，默认从环境变量读取）
        """
        # akshare 数据提供者（兜底）
        self.akshare_provider = AStockDataProvider()
        
        # 悟道 MCP 客户端
        self._wudao = None
        self._wudao_enabled = False
        
        try:
            from core.data.wudao.client import WudaoMCPClient
            self._wudao = WudaoMCPClient(api_key=wudao_api_key)
            
            # 测试连接
            if self._wudao.api_key:
                self._wudao_enabled = True
                logger.info("悟道 MCP 客户端初始化成功")
            else:
                logger.warning("悟道 API Key 未配置，悟道 MCP 功能禁用")
                
        except Exception as e:
            logger.warning(f"悟道 MCP 初始化失败: {e}")
    
    @property
    def wudao(self):
        """获取悟道客户端"""
        return self._wudao
    
    @property
    def is_wudao_enabled(self) -> bool:
        """悟道 MCP 是否可用"""
        return self._wudao_enabled
    
    # ==================== 行情数据 ====================
    
    def get_stock_quote(self, code: str) -> dict:
        """获取个股实时行情
        
        优先级：预加载缓存 → 悟道 MCP → akshare
        
        Args:
            code: 股票代码
            
        Returns:
            行情数据字典
        """
        code = _clean_code(code)
        
        # 1. 预加载缓存
        cached = self.akshare_provider._get_prefetch_store()
        if cached:
            for key in ["stock_quotes", "etf_spot"]:
                df = cached.get(key)
                if df is not None and not df.empty:
                    code_col = None
                    for col in ["code", "代码", "基金代码"]:
                        if col in df.columns:
                            code_col = col
                            break
                    if code_col:
                        match = df[df[code_col].astype(str).str.strip().str.zfill(6) == code]
                        if not match.empty:
                            logger.debug(f"行情数据来自缓存: {code}")
                            return self.akshare_provider._build_quote_dict(match.iloc[0])
        
        # 2. 悟道 MCP
        if self._wudao_enabled:
            try:
                df = self._wudao.minute_data(code)
                if not df.empty:
                    logger.info(f"行情数据来自悟道 MCP: {code}")
                    return self._parse_wudao_quote(df, code)
            except Exception as e:
                logger.warning(f"悟道行情获取失败 {code}: {e}")
        
        # 3. akshare 兜底
        return self.akshare_provider.get_stock_quote(code)
    
    def get_stock_hist(
        self,
        code: str,
        period: str = "daily",
        start_date: str = "",
        end_date: str = "",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取个股历史K线
        
        优先级：预加载缓存 → 悟道 MCP → akshare
        
        Args:
            code: 股票代码
            period: 周期（daily, weekly, monthly）
            start_date: 开始日期
            end_date: 结束日期
            adjust: 复权方式
            
        Returns:
            K线数据 DataFrame
        """
        code = _clean_code(code)
        
        # 1. 预加载缓存
        cached = self.akshare_provider._get_prefetch_store()
        if cached:
            df = cached.get(f"stock_hist_{code}")
            if df is not None and not df.empty:
                logger.debug(f"K线数据来自缓存: {code}")
                return df
        
        # 2. 悟道 MCP
        if self._wudao_enabled:
            try:
                # 计算天数
                if start_date and end_date:
                    start = datetime.strptime(start_date, "%Y%m%d")
                    end = datetime.strptime(end_date, "%Y%m%d")
                    days = (end - start).days + 1
                else:
                    days = 120  # 默认 120 天
                
                df = self._wudao.kline(code, days=days, adjust=adjust)
                if not df.empty:
                    logger.info(f"K线数据来自悟道 MCP: {code}")
                    return self._normalize_kline_columns(df)
            except Exception as e:
                logger.warning(f"悟道K线获取失败 {code}: {e}")
        
        # 3. akshare 兜底
        return self.akshare_provider.get_stock_hist(
            code, period, start_date, end_date, adjust
        )
    
    def get_etf_spot(self) -> pd.DataFrame:
        """获取 ETF 实时行情
        
        注意：悟道 MCP 不直接支持 ETF 行情，使用 akshare
        
        Returns:
            ETF 行情 DataFrame
        """
        return self.akshare_provider.get_etf_spot()
    
    def get_etf_hist(
        self,
        code: str,
        period: str = "daily",
        start_date: str = "",
        end_date: str = "",
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取 ETF 历史K线
        
        优先级：预加载缓存 → 悟道 MCP → akshare
        
        Args:
            code: ETF 代码
            period: 周期
            start_date: 开始日期
            end_date: 结束日期
            adjust: 复权方式
            
        Returns:
            K线数据 DataFrame
        """
        code = _clean_code(code)
        
        # 1. 预加载缓存
        cached = self.akshare_provider._get_prefetch_store()
        if cached:
            df = cached.get(f"etf_hist_{code}")
            if df is not None and not df.empty:
                logger.debug(f"ETF K线数据来自缓存: {code}")
                return df
        
        # 2. 悟道 MCP
        if self._wudao_enabled:
            try:
                if start_date and end_date:
                    start = datetime.strptime(start_date, "%Y%m%d")
                    end = datetime.strptime(end_date, "%Y%m%d")
                    days = (end - start).days + 1
                else:
                    days = 120
                
                df = self._wudao.kline(code, days=days, adjust=adjust)
                if not df.empty:
                    logger.info(f"ETF K线数据来自悟道 MCP: {code}")
                    return self._normalize_kline_columns(df)
            except Exception as e:
                logger.warning(f"悟道 ETF K线获取失败 {code}: {e}")
        
        # 3. akshare 兜底
        return self.akshare_provider.get_etf_hist(
            code, period, start_date, end_date, adjust
        )
    
    def get_stock_batch_quotes(self, codes: List[str]) -> pd.DataFrame:
        """批量获取股票行情
        
        优先级：悟道 MCP（批量更高效） → akshare
        
        Args:
            codes: 股票代码列表
            
        Returns:
            行情数据 DataFrame
        """
        # 悟道 MCP
        if self._wudao_enabled:
            try:
                df = self._wudao.minute_data(codes)
                if not df.empty:
                    logger.info(f"批量行情来自悟道 MCP: {len(codes)} 只")
                    return df
            except Exception as e:
                logger.warning(f"悟道批量行情获取失败: {e}")
        
        # akshare 兜底
        return self.akshare_provider.get_stock_batch_quotes(codes)
    
    # ==================== 资金流向 ====================
    
    def get_northbound_flow(self) -> pd.DataFrame:
        """获取北向资金流向
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                # 使用悟道的资金流向工具
                df = self._wudao.call_tool_as_dataframe(
                    "capital_flow",
                    codes="sh000001",  # 上证指数作为市场代表
                    period="1day",
                )
                if not df.empty:
                    logger.info("北向资金数据来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道北向资金获取失败: {e}")
        
        return self.akshare_provider.get_northbound_flow()
    
    def get_sector_fund_flow(self) -> pd.DataFrame:
        """获取板块资金流向
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                df = self._wudao.sector_analysis()
                if not df.empty:
                    logger.info("板块资金数据来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道板块资金获取失败: {e}")
        
        return self.akshare_provider.get_sector_fund_flow()
    
    def get_stock_fund_flow(self, code: str) -> pd.DataFrame:
        """获取个股资金流向
        
        优先级：悟道 MCP → akshare
        """
        code = _clean_code(code)
        
        if self._wudao_enabled:
            try:
                df = self._wudao.capital_flow(code)
                if not df.empty:
                    logger.info(f"个股资金流向来自悟道 MCP: {code}")
                    return df
            except Exception as e:
                logger.warning(f"悟道个股资金流向获取失败 {code}: {e}")
        
        return self.akshare_provider.get_stock_fund_flow(code)
    
    # ==================== 板块数据 ====================
    
    def get_concept_sectors(self) -> pd.DataFrame:
        """获取概念板块
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                df = self._wudao.concept_ranking(limit=100)
                if not df.empty:
                    logger.info("概念板块数据来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道概念板块获取失败: {e}")
        
        return self.akshare_provider.get_concept_sectors()
    
    def get_industry_sectors(self) -> pd.DataFrame:
        """获取行业板块
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                df = self._wudao.hot_sectors(limit=100)
                if not df.empty:
                    logger.info("行业板块数据来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道行业板块获取失败: {e}")
        
        return self.akshare_provider.get_industry_sectors()
    
    # ==================== 龙虎榜 ====================
    
    def get_dragon_tiger_list(self) -> pd.DataFrame:
        """获取龙虎榜
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                df = self._wudao.dragon_tiger()
                if not df.empty:
                    logger.info("龙虎榜数据来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道龙虎榜获取失败: {e}")
        
        return self.akshare_provider.get_dragon_tiger_list()
    
    # ==================== 新闻资讯 ====================
    
    def get_stock_news(self, code: str) -> pd.DataFrame:
        """获取个股新闻
        
        优先级：悟道 MCP → akshare
        """
        code = _clean_code(code)
        
        if self._wudao_enabled:
            try:
                df = self._wudao.cls_news(stock_code=code)
                if not df.empty:
                    logger.info(f"个股新闻来自悟道 MCP: {code}")
                    return df
            except Exception as e:
                logger.warning(f"悟道个股新闻获取失败 {code}: {e}")
        
        return self.akshare_provider.get_stock_news(code)
    
    def get_cailian_news(self) -> pd.DataFrame:
        """获取财联社新闻
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                df = self._wudao.cls_news(hours=24)
                if not df.empty:
                    logger.info("财联社新闻来自悟道 MCP")
                    return df
            except Exception as e:
                logger.warning(f"悟道财联社新闻获取失败: {e}")
        
        return self.akshare_provider.get_cailian_news()
    
    # ==================== 悟道独有功能 ====================
    
    def get_limit_up_ladder(self, date: Optional[str] = None) -> pd.DataFrame:
        """获取涨停梯队（悟道独有）
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            涨停梯队数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取涨停梯队")
            return pd.DataFrame()
        
        return self._wudao.limit_up_ladder(date)
    
    def get_limit_stats(self, date: Optional[str] = None) -> Dict[str, Any]:
        """获取涨跌停统计（悟道独有）
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            涨跌停统计数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取涨跌停统计")
            return {}
        
        return self._wudao.limit_stats(date)
    
    def get_sector_analysis(self) -> pd.DataFrame:
        """板块轮动四象限分析（悟道独有）
        
        Returns:
            板块轮动分析数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法进行板块轮动分析")
            return pd.DataFrame()
        
        return self._wudao.sector_analysis()
    
    def get_auction_data(self, codes: Union[str, List[str]]) -> pd.DataFrame:
        """获取集合竞价数据（悟道独有）
        
        Args:
            codes: 股票代码
            
        Returns:
            集合竞价数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取集合竞价数据")
            return pd.DataFrame()
        
        return self._wudao.auction_data(codes)
    
    def get_auction_market_scan(
        self,
        min_amount: float = 0,
        min_change_pct: float = 0,
    ) -> pd.DataFrame:
        """全市场集合竞价扫描（悟道独有）
        
        Args:
            min_amount: 最小竞价金额
            min_change_pct: 最小竞价涨幅
            
        Returns:
            竞价扫描结果
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法进行竞价扫描")
            return pd.DataFrame()
        
        return self._wudao.auction_market_scan(min_amount, min_change_pct)
    
    def get_stock_screener(
        self,
        concepts: Optional[List[str]] = None,
        industries: Optional[List[str]] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None,
        min_market_cap: Optional[float] = None,
        max_market_cap: Optional[float] = None,
        min_change_pct: Optional[float] = None,
        max_change_pct: Optional[float] = None,
        limit: int = 50,
    ) -> pd.DataFrame:
        """条件选股（悟道独有）
        
        Args:
            concepts: 概念板块过滤
            industries: 行业过滤
            min_price/max_price: 价格范围
            min_market_cap/max_market_cap: 市值范围
            min_change_pct/max_change_pct: 涨跌幅范围
            limit: 返回数量
            
        Returns:
            选股结果
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法进行条件选股")
            return pd.DataFrame()
        
        return self._wudao.stock_screener(
            concepts=concepts,
            industries=industries,
            min_price=min_price,
            max_price=max_price,
            min_market_cap=min_market_cap,
            max_market_cap=max_market_cap,
            min_change_pct=min_change_pct,
            max_change_pct=max_change_pct,
            limit=limit,
        )
    
    def get_smart_hotlist(self, limit: int = 50) -> pd.DataFrame:
        """获取热股排行（悟道独有）
        
        Args:
            limit: 返回数量
            
        Returns:
            热股排行数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取热股排行")
            return pd.DataFrame()
        
        return self._wudao.smart_hotlist(limit)
    
    def get_research_reports(
        self,
        keyword: Optional[str] = None,
        stock_code: Optional[str] = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        """获取券商研报（悟道独有）
        
        Args:
            keyword: 搜索关键词
            stock_code: 股票代码
            limit: 返回数量
            
        Returns:
            研报数据
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取券商研报")
            return pd.DataFrame()
        
        return self._wudao.research_reports(keyword, stock_code, limit)
    
    def get_briefings(self, type: str = "morning") -> Dict[str, Any]:
        """获取 AI 简报（悟道独有）
        
        Args:
            type: 简报类型（morning, noon, closing, evening）
            
        Returns:
            AI 简报内容
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法获取 AI 简报")
            return {}
        
        return self._wudao.briefings(type)
    
    def get_market_replay(self, date: Optional[str] = None) -> Dict[str, Any]:
        """获取市场复盘数据（悟道独有）
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            复盘数据包
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法进行市场复盘")
            return {}
        
        return self._wudao.market_replay_workflow(date)
    
    def get_stock_research(self, code: str) -> Dict[str, Any]:
        """获取个股研究数据（悟道独有）
        
        Args:
            code: 股票代码
            
        Returns:
            研究数据包
        """
        if not self._wudao_enabled:
            logger.warning("悟道 MCP 未启用，无法进行个股研究")
            return {}
        
        return self._wudao.stock_research_workflow(code)
    
    # ==================== 保留原有接口 ====================
    
    def get_etf_info(self, code: str) -> dict:
        """获取 ETF 信息（使用 akshare）"""
        return self.akshare_provider.get_etf_info(code)
    
    def get_etf_list(self) -> pd.DataFrame:
        """获取 ETF 列表（使用 akshare）"""
        return self.akshare_provider.get_etf_list()
    
    def get_etf_holdings(self, code: str) -> pd.DataFrame:
        """获取 ETF 持仓（使用 akshare）"""
        return self.akshare_provider.get_etf_holdings(code)
    
    def get_financial_report(self, code: str, report_type: str = "RPT_LICO_FN_CPD") -> pd.DataFrame:
        """获取财务报表（使用 akshare）"""
        return self.akshare_provider.get_financial_report(code, report_type)
    
    def get_margin_detail(self, code: str) -> pd.DataFrame:
        """获取融资融券明细（使用 akshare）"""
        return self.akshare_provider.get_margin_detail(code)
    
    def get_block_trade(self, code: str) -> pd.DataFrame:
        """获取大宗交易（使用 akshare）"""
        return self.akshare_provider.get_block_trade(code)
    
    def get_dividend_history(self, code: str) -> pd.DataFrame:
        """获取分红历史（使用 akshare）"""
        return self.akshare_provider.get_dividend_history(code)
    
    def get_index_hist(
        self,
        code: str,
        period: str = "daily",
        start_date: str = "",
        end_date: str = "",
    ) -> pd.DataFrame:
        """获取指数历史（使用 akshare）"""
        return self.akshare_provider.get_index_hist(code, period, start_date, end_date)
    
    def get_last_trade_date(self) -> str:
        """获取最近交易日
        
        优先级：悟道 MCP → akshare
        """
        if self._wudao_enabled:
            try:
                result = self._wudao.trading_calendar()
                if result and "trade_date" in result:
                    return result["trade_date"]
            except Exception as e:
                logger.warning(f"悟道交易日获取失败: {e}")
        
        return self.akshare_provider.get_last_trade_date()
    
    # ==================== 辅助方法 ====================
    
    def _parse_wudao_quote(self, df: pd.DataFrame, code: str) -> dict:
        """解析悟道行情数据为标准格式
        
        Args:
            df: 悟道返回的 DataFrame
            code: 股票代码
            
        Returns:
            标准格式的行情字典
        """
        if df.empty:
            return {}
        
        row = df.iloc[0] if len(df) > 0 else {}
        
        # 尝试多种列名映射
        def get_value(keys, default=None):
            for key in keys:
                if key in row:
                    return row[key]
            return default
        
        return {
            "code": code,
            "name": get_value(["name", "stock_name", "名称"], ""),
            "current_price": get_value(["current_price", "price", "latest", "最新价"]),
            "change_pct": get_value(["change_pct", "pct_change", "涨跌幅"]),
            "change_amt": get_value(["change_amt", "change", "涨跌额"]),
            "volume": get_value(["volume", "vol", "成交量"]),
            "amount": get_value(["amount", "turnover", "成交额"]),
            "high": get_value(["high", "最高价"]),
            "low": get_value(["low", "最低价"]),
            "open": get_value(["open", "开盘价"]),
            "close": get_value(["close", "pre_close", "昨收"]),
        }
    
    def _normalize_kline_columns(self, df: pd.DataFrame) -> pd.DataFrame:
        """标准化K线数据列名
        
        Args:
            df: 原始 DataFrame
            
        Returns:
            标准化后的 DataFrame
        """
        # 列名映射
        col_map = {
            "date": "date",
            "trade_date": "date",
            "日期": "date",
            "open": "open",
            "开盘": "open",
            "开盘价": "open",
            "close": "close",
            "收盘": "close",
            "收盘价": "close",
            "high": "high",
            "最高": "high",
            "最高价": "high",
            "low": "low",
            "最低": "low",
            "最低价": "low",
            "volume": "volume",
            "成交量": "volume",
            "amount": "amount",
            "成交额": "amount",
            "change_pct": "change_pct",
            "涨跌幅": "change_pct",
            "turn_over_rate": "turn_over_rate",
            "换手率": "turn_over_rate",
        }
        
        # 执行映射
        rename_map = {}
        for old_name, new_name in col_map.items():
            if old_name in df.columns and old_name != new_name:
                rename_map[old_name] = new_name
        
        if rename_map:
            df = df.rename(columns=rename_map)
        
        return df
    
    def close(self):
        """关闭所有连接"""
        if self._wudao:
            self._wudao.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


# ==================== 全局实例 ====================

_hybrid_provider: Optional[HybridDataProvider] = None


def get_hybrid_provider() -> HybridDataProvider:
    """获取混合数据提供者单例
    
    Returns:
        HybridDataProvider 实例
    """
    global _hybrid_provider
    
    if _hybrid_provider is None:
        _hybrid_provider = HybridDataProvider()
    
    return _hybrid_provider


def reset_hybrid_provider():
    """重置混合数据提供者"""
    global _hybrid_provider
    
    if _hybrid_provider is not None:
        _hybrid_provider.close()
        _hybrid_provider = None
