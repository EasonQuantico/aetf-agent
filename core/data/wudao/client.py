"""
悟道 A 股 MCP 客户端实现

通过 HTTP MCP 协议与悟道 A 股服务通信，提供：
- 标准 MCP JSON-RPC 调用
- 自动重试和错误处理
- 数据格式转换（JSON -> pandas DataFrame）
- 缓存支持
"""

import os
import json
import time
import asyncio
from typing import Optional, Dict, List, Any, Union
from datetime import datetime, timedelta
from functools import lru_cache

import httpx
import pandas as pd
from loguru import logger


class WudaoMCPClient:
    """悟道 A 股 MCP 客户端
    
    使用 HTTP MCP 协议与悟道服务通信，支持：
    - 状态无关 JSON-RPC（不建立长连接）
    - Bearer Token 认证
    - 自动重试
    - 数据格式转换
    """
    
    # 默认配置
    DEFAULT_URL = "https://stock.quicktiny.cn/api/mcp"
    DEFAULT_TIMEOUT = 30
    MAX_RETRIES = 3
    RETRY_DELAY = 1.0
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = DEFAULT_TIMEOUT,
        max_retries: int = MAX_RETRIES,
    ):
        """初始化悟道 MCP 客户端
        
        Args:
            api_key: 悟道 API Key（默认从环境变量 WUDAO_API_KEY 读取）
            base_url: MCP 服务器地址（默认使用稳定 MCP URL）
            timeout: 请求超时时间（秒）
            max_retries: 最大重试次数
        """
        self.api_key = api_key or os.getenv("WUDAO_API_KEY", "")
        self.base_url = base_url or os.getenv("WUDAO_MCP_URL", self.DEFAULT_URL)
        self.timeout = timeout
        self.max_retries = max_retries
        
        # 请求 ID 计数器
        self._request_id = 0
        
        # 工具缓存
        self._tools_cache: Optional[List[Dict]] = None
        self._tools_cache_time: float = 0
        self._tools_cache_ttl: float = 300  # 5 分钟
        
        # 验证配置
        if not self.api_key:
            logger.warning("悟道 API Key 未配置，悟道 MCP 功能将不可用")
        
        # HTTP 客户端（延迟初始化）
        self._client: Optional[httpx.Client] = None
    
    @property
    def client(self) -> httpx.Client:
        """延迟初始化 HTTP 客户端"""
        if self._client is None or self._client.is_closed:
            self._client = httpx.Client(
                timeout=self.timeout,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._client
    
    def _next_request_id(self) -> int:
        """生成下一个请求 ID"""
        self._request_id += 1
        return self._request_id
    
    def _call_tool_sync(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
        request_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """同步调用 MCP 工具
        
        Args:
            tool_name: 工具名称
            arguments: 工具参数
            request_id: 请求 ID（可选）
            
        Returns:
            MCP 响应结果
            
        Raises:
            WudaoMCPError: 调用失败时抛出
        """
        if not self.api_key:
            raise WudaoMCPError("悟道 API Key 未配置")
        
        if request_id is None:
            request_id = self._next_request_id()
        
        # 构建 MCP JSON-RPC 请求
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
        }
        
        # 重试逻辑
        last_error = None
        for attempt in range(self.max_retries):
            try:
                response = self.client.post(self.base_url, json=payload)
                response.raise_for_status()
                
                result = response.json()
                
                # 检查 JSON-RPC 错误
                if "error" in result:
                    error = result["error"]
                    raise WudaoMCPError(
                        f"MCP 调用失败: {error.get('message', 'Unknown error')}",
                        error_code=error.get("code"),
                    )
                
                return result.get("result", {})
                
            except httpx.TimeoutException as e:
                last_error = e
                logger.warning(f"悟道 MCP 超时 (尝试 {attempt + 1}/{self.max_retries}): {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.RETRY_DELAY * (attempt + 1))
                    
            except httpx.HTTPStatusError as e:
                last_error = e
                if e.response.status_code == 429:  # 限流
                    logger.warning(f"悟道 MCP 限流，等待后重试")
                    time.sleep(self.RETRY_DELAY * 2)
                    continue
                elif e.response.status_code >= 500:  # 服务器错误
                    logger.warning(f"悟道 MCP 服务器错误: {e}")
                    if attempt < self.max_retries - 1:
                        time.sleep(self.RETRY_DELAY * (attempt + 1))
                        continue
                raise WudaoMCPError(f"HTTP 错误: {e.response.status_code}")
                
            except Exception as e:
                last_error = e
                logger.warning(f"悟道 MCP 调用异常: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.RETRY_DELAY)
        
        raise WudaoMCPError(f"悟道 MCP 调用失败，已重试 {self.max_retries} 次: {last_error}")
    
    async def _call_tool_async(
        self,
        tool_name: str,
        arguments: Dict[str, Any],
    ) -> Dict[str, Any]:
        """异步调用 MCP 工具"""
        if not self.api_key:
            raise WudaoMCPError("悟道 API Key 未配置")
        
        request_id = self._next_request_id()
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
        }
        
        async with httpx.AsyncClient(
            timeout=self.timeout,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
        ) as client:
            for attempt in range(self.max_retries):
                try:
                    response = await client.post(self.base_url, json=payload)
                    response.raise_for_status()
                    
                    result = response.json()
                    if "error" in result:
                        error = result["error"]
                        raise WudaoMCPError(
                            f"MCP 调用失败: {error.get('message', 'Unknown error')}",
                            error_code=error.get("code"),
                        )
                    
                    return result.get("result", {})
                    
                except Exception as e:
                    if attempt < self.max_retries - 1:
                        await asyncio.sleep(self.RETRY_DELAY * (attempt + 1))
                    else:
                        raise WudaoMCPError(f"悟道 MCP 异步调用失败: {e}")
    
    def _parse_content(self, result: Dict[str, Any]) -> Any:
        """解析 MCP 工具返回的 content"""
        content = result.get("content", [])
        if not content:
            return None
        
        # 合并所有 text content
        texts = []
        for item in content:
            if item.get("type") == "text":
                texts.append(item.get("text", ""))
        
        if not texts:
            return None
        
        # 尝试解析 JSON
        combined = "\n".join(texts)
        try:
            return json.loads(combined)
        except json.JSONDecodeError:
            return combined
    
    def call_tool(self, tool_name: str, **kwargs) -> Any:
        """调用悟道 MCP 工具并返回解析后的结果
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
            
        Returns:
            解析后的工具返回值
        """
        result = self._call_tool_sync(tool_name, kwargs)
        return self._parse_content(result)
    
    def call_tool_as_dataframe(self, tool_name: str, **kwargs) -> pd.DataFrame:
        """调用工具并返回 DataFrame
        
        Args:
            tool_name: 工具名称
            **kwargs: 工具参数
            
        Returns:
            pandas DataFrame
        """
        data = self.call_tool(tool_name, **kwargs)
        
        if data is None:
            return pd.DataFrame()
        
        if isinstance(data, list):
            return pd.DataFrame(data)
        elif isinstance(data, dict):
            # 某些工具返回嵌套结构
            if "data" in data:
                return pd.DataFrame(data["data"])
            elif "items" in data:
                return pd.DataFrame(data["items"])
            elif "records" in data:
                return pd.DataFrame(data["records"])
            else:
                return pd.DataFrame([data])
        
        return pd.DataFrame()
    
    # ==================== 行情数据 ====================
    
    def stock_search(self, keyword: str) -> pd.DataFrame:
        """股票搜索
        
        Args:
            keyword: 股票名称、代码、拼音或行业关键词
            
        Returns:
            搜索结果 DataFrame
        """
        return self.call_tool_as_dataframe("stock_search", keyword=keyword)
    
    def kline(
        self,
        codes: Union[str, List[str]],
        days: int = 120,
        adjust: str = "qfq",
    ) -> pd.DataFrame:
        """获取K线数据
        
        Args:
            codes: 股票代码（单个或列表）
            days: 获取天数
            adjust: 复权方式（qfq=前复权, hfq=后复权, ""=不复权）
            
        Returns:
            K线数据 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe(
            "kline",
            codes=codes,
            days=days,
            adjust=adjust,
        )
    
    def minute_data(self, codes: Union[str, List[str]]) -> pd.DataFrame:
        """获取实时分时数据
        
        Args:
            codes: 股票代码（单个或列表）
            
        Returns:
            分时数据 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe("minute_data", codes=codes)
    
    def stock_rank(
        self,
        sort_by: str = "change_pct",
        ascending: bool = False,
        limit: int = 50,
    ) -> pd.DataFrame:
        """获取股票排行
        
        Args:
            sort_by: 排序字段（change_pct, volume, amount, turn_over_rate）
            ascending: 是否升序
            limit: 返回数量
            
        Returns:
            排行数据 DataFrame
        """
        return self.call_tool_as_dataframe(
            "stock_rank",
            sortBy=sort_by,
            ascending=ascending,
            limit=limit,
        )
    
    def market_overview(self) -> Dict[str, Any]:
        """获取市场概况
        
        Returns:
            市场概况数据（涨跌家数、市场温度等）
        """
        return self.call_tool("market_overview")
    
    def trading_calendar(self, date: Optional[str] = None) -> Dict[str, Any]:
        """查询交易日历
        
        Args:
            date: 日期（YYYY-MM-DD 格式，默认今天）
            
        Returns:
            交易日信息
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool("trading_calendar", **kwargs)
    
    # ==================== 涨跌停分析 ====================
    
    def limit_up_ladder(self, date: Optional[str] = None) -> pd.DataFrame:
        """获取涨停梯队
        
        Args:
            date: 日期（YYYY-MM-DD 格式，默认今天）
            
        Returns:
            涨停梯队数据 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool_as_dataframe("limit_up_ladder", **kwargs)
    
    def limit_up_filter(
        self,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        min_boards: int = 1,
    ) -> pd.DataFrame:
        """筛选涨停事件
        
        Args:
            start_date: 开始日期
            end_date: 结束日期
            min_boards: 最小连板数
            
        Returns:
            涨停事件 DataFrame
        """
        kwargs = {"min_boards": min_boards}
        if start_date:
            kwargs["start_date"] = start_date
        if end_date:
            kwargs["end_date"] = end_date
        return self.call_tool_as_dataframe("limit_up_filter", **kwargs)
    
    def limit_up_premium(self, days: int = 5) -> pd.DataFrame:
        """获取涨停次日溢价统计
        
        Args:
            days: 统计天数
            
        Returns:
            溢价统计 DataFrame
        """
        return self.call_tool_as_dataframe("limit_up_premium", days=days)
    
    def broken_limit_up(self, date: Optional[str] = None) -> pd.DataFrame:
        """获取炸板股列表
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            炸板股 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool_as_dataframe("broken_limit_up", **kwargs)
    
    def limit_down(self, date: Optional[str] = None) -> pd.DataFrame:
        """获取跌停股列表
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            跌停股 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool_as_dataframe("limit_down", **kwargs)
    
    def limit_stats(self, date: Optional[str] = None) -> Dict[str, Any]:
        """获取涨跌停统计
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            涨跌停统计数据
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool("limit_stats", **kwargs)
    
    # ==================== 资金流向 ====================
    
    def capital_flow(
        self,
        codes: Union[str, List[str]],
        period: str = "1day",
    ) -> pd.DataFrame:
        """获取资金流向
        
        Args:
            codes: 股票代码（单个或列表）
            period: 周期（1day, 3day, 5day, 10day）
            
        Returns:
            资金流向 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe(
            "capital_flow",
            codes=codes,
            period=period,
        )
    
    def dragon_tiger(
        self,
        date: Optional[str] = None,
        stock_name: Optional[str] = None,
    ) -> pd.DataFrame:
        """获取龙虎榜数据
        
        Args:
            date: 日期（默认今天）
            stock_name: 股票名称（可选）
            
        Returns:
            龙虎榜 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        if stock_name:
            kwargs["stockName"] = stock_name
        return self.call_tool_as_dataframe("dragon_tiger", **kwargs)
    
    # ==================== 板块分析 ====================
    
    def sector_analysis(self) -> pd.DataFrame:
        """板块轮动四象限分析
        
        Returns:
            板块轮动分析 DataFrame（动量 × 强度）
        """
        return self.call_tool_as_dataframe("sector_analysis")
    
    def concept_ranking(
        self,
        sort_by: str = "limit_up_count",
        limit: int = 20,
    ) -> pd.DataFrame:
        """获取概念板块排行
        
        Args:
            sort_by: 排序字段（limit_up_count, change_pct, fund_flow）
            limit: 返回数量
            
        Returns:
            概念板块排行 DataFrame
        """
        return self.call_tool_as_dataframe(
            "concept_ranking",
            sortBy=sort_by,
            limit=limit,
        )
    
    def concept_stocks(self, concept_name: str) -> pd.DataFrame:
        """获取概念板块成分股
        
        Args:
            concept_name: 概念板块名称
            
        Returns:
            成分股 DataFrame
        """
        return self.call_tool_as_dataframe("concept_stocks", concept=concept_name)
    
    def hot_sectors(self, limit: int = 10) -> pd.DataFrame:
        """获取热门板块
        
        Args:
            limit: 返回数量
            
        Returns:
            热门板块 DataFrame
        """
        return self.call_tool_as_dataframe("hot_sectors", limit=limit)
    
    # ==================== 集合竞价分析 ====================
    
    def auction_data(self, codes: Union[str, List[str]]) -> pd.DataFrame:
        """获取集合竞价数据
        
        Args:
            codes: 股票代码（单个或列表）
            
        Returns:
            集合竞价数据 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe("auction_data", codes=codes)
    
    def auction_market_scan(
        self,
        min_amount: float = 0,
        min_change_pct: float = 0,
    ) -> pd.DataFrame:
        """全市场集合竞价扫描
        
        Args:
            min_amount: 最小竞价金额（万元）
            min_change_pct: 最小竞价涨幅（%）
            
        Returns:
            竞价扫描结果 DataFrame
        """
        return self.call_tool_as_dataframe(
            "auction_market_scan",
            minAmount=min_amount,
            minChangePct=min_change_pct,
        )
    
    def auction_theme_strength(self) -> pd.DataFrame:
        """竞价题材强度分析
        
        Returns:
            题材强度 DataFrame
        """
        return self.call_tool_as_dataframe("auction_theme_strength")
    
    def auction_limitup_feedback(self, date: Optional[str] = None) -> pd.DataFrame:
        """昨日涨停竞价反馈
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            涨停竞价反馈 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool_as_dataframe("auction_limitup_feedback", **kwargs)
    
    def auction_weak_to_strong(self, date: Optional[str] = None) -> pd.DataFrame:
        """弱转强候选
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            弱转强候选 DataFrame
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool_as_dataframe("auction_weak_to_strong", **kwargs)
    
    # ==================== 选股与筛选 ====================
    
    def stock_screener(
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
        """条件选股
        
        Args:
            concepts: 概念板块过滤
            industries: 行业过滤
            min_price/max_price: 价格范围
            min_market_cap/max_market_cap: 市值范围（亿元）
            min_change_pct/max_change_pct: 涨跌幅范围
            limit: 返回数量
            
        Returns:
            选股结果 DataFrame
        """
        kwargs = {"limit": limit}
        
        if concepts:
            kwargs["concepts"] = ",".join(concepts)
        if industries:
            kwargs["industries"] = ",".join(industries)
        if min_price is not None:
            kwargs["minPrice"] = min_price
        if max_price is not None:
            kwargs["maxPrice"] = max_price
        if min_market_cap is not None:
            kwargs["minMarketCap"] = min_market_cap
        if max_market_cap is not None:
            kwargs["maxMarketCap"] = max_market_cap
        if min_change_pct is not None:
            kwargs["minChangePct"] = min_change_pct
        if max_change_pct is not None:
            kwargs["maxChangePct"] = max_change_pct
        
        return self.call_tool_as_dataframe("stock_screener", **kwargs)
    
    def smart_hotlist(self, limit: int = 50) -> pd.DataFrame:
        """获取热股排行
        
        Args:
            limit: 返回数量
            
        Returns:
            热股排行 DataFrame
        """
        return self.call_tool_as_dataframe("smart_hotlist", limit=limit)
    
    # ==================== 资讯数据 ====================
    
    def research_reports(
        self,
        keyword: Optional[str] = None,
        stock_code: Optional[str] = None,
        limit: int = 20,
    ) -> pd.DataFrame:
        """获取券商研报
        
        Args:
            keyword: 搜索关键词
            stock_code: 股票代码
            limit: 返回数量
            
        Returns:
            研报数据 DataFrame
        """
        kwargs = {"limit": limit}
        if keyword:
            kwargs["keyword"] = keyword
        if stock_code:
            kwargs["stockCode"] = stock_code
        return self.call_tool_as_dataframe("research_reports", **kwargs)
    
    def briefings(
        self,
        type: str = "morning",
    ) -> Dict[str, Any]:
        """获取 AI 简报
        
        Args:
            type: 简报类型（morning, noon, closing, evening）
            
        Returns:
            AI 简报内容
        """
        return self.call_tool("briefings", type=type)
    
    def news_hotlist(self, limit: int = 30) -> pd.DataFrame:
        """获取热点新闻
        
        Args:
            limit: 返回数量
            
        Returns:
            热点新闻 DataFrame
        """
        return self.call_tool_as_dataframe("news_hotlist", limit=limit)
    
    def cls_news(
        self,
        keyword: Optional[str] = None,
        stock_code: Optional[str] = None,
        level: Optional[str] = None,
        hours: int = 24,
    ) -> pd.DataFrame:
        """获取财联社快讯
        
        Args:
            keyword: 关键词过滤
            stock_code: 股票代码过滤
            level: 消息级别（important, normal）
            hours: 获取最近N小时的数据
            
        Returns:
            财联社快讯 DataFrame
        """
        kwargs = {"hours": hours}
        if keyword:
            kwargs["keyword"] = keyword
        if stock_code:
            kwargs["stockCode"] = stock_code
        if level:
            kwargs["level"] = level
        return self.call_tool_as_dataframe("cls_news", **kwargs)
    
    # ==================== 基本面数据 ====================
    
    def valuation_snapshot(self, codes: Union[str, List[str]]) -> pd.DataFrame:
        """获取估值快照
        
        Args:
            codes: 股票代码（单个或列表）
            
        Returns:
            估值数据 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe("valuation_snapshot", codes=codes)
    
    def financial_summary(self, code: str) -> Dict[str, Any]:
        """获取财务摘要
        
        Args:
            code: 股票代码
            
        Returns:
            财务摘要数据
        """
        return self.call_tool("financial_summary", code=code)
    
    def shareholder_structure(self, code: str) -> Dict[str, Any]:
        """获取股东结构
        
        Args:
            code: 股票代码
            
        Returns:
            股东结构数据
        """
        return self.call_tool("shareholder_structure", code=code)
    
    # ==================== 官方信息 ====================
    
    def official_announcements(
        self,
        stock_code: Optional[str] = None,
        keyword: Optional[str] = None,
        days: int = 7,
    ) -> pd.DataFrame:
        """获取官方公告
        
        Args:
            stock_code: 股票代码
            keyword: 搜索关键词
            days: 获取最近N天的数据
            
        Returns:
            公告数据 DataFrame
        """
        kwargs = {"days": days}
        if stock_code:
            kwargs["stockCode"] = stock_code
        if keyword:
            kwargs["keyword"] = keyword
        return self.call_tool_as_dataframe("official_announcements", **kwargs)
    
    def official_interactions(
        self,
        stock_code: Optional[str] = None,
        keyword: Optional[str] = None,
        days: int = 7,
    ) -> pd.DataFrame:
        """获取互动问答数据
        
        Args:
            stock_code: 股票代码
            keyword: 搜索关键词
            days: 获取最近N天的数据
            
        Returns:
            互动问答 DataFrame
        """
        kwargs = {"days": days}
        if stock_code:
            kwargs["stockCode"] = stock_code
        if keyword:
            kwargs["keyword"] = keyword
        return self.call_tool_as_dataframe("official_interactions", **kwargs)
    
    # ==================== 异动检测 ====================
    
    def anomaly_detection(
        self,
        codes: Union[str, List[str]],
        days: int = 3,
    ) -> pd.DataFrame:
        """异动检测
        
        Args:
            codes: 股票代码（单个或列表）
            days: 检测天数
            
        Returns:
            异动检测结果 DataFrame
        """
        if isinstance(codes, list):
            codes = ",".join(codes)
        
        return self.call_tool_as_dataframe(
            "anomaly_detection",
            codes=codes,
            days=days,
        )
    
    # ==================== 工作流 ====================
    
    def market_replay_workflow(self, date: Optional[str] = None) -> Dict[str, Any]:
        """市场复盘工作流
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            复盘数据包
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool("market_replay_workflow", **kwargs)
    
    def stock_research_workflow(self, code: str) -> Dict[str, Any]:
        """个股研究工作流
        
        Args:
            code: 股票代码
            
        Returns:
            研究数据包
        """
        return self.call_tool("stock_research_workflow", code=code)
    
    def limitup_review_workflow(self, date: Optional[str] = None) -> Dict[str, Any]:
        """涨停复盘工作流
        
        Args:
            date: 日期（默认今天）
            
        Returns:
            涨停复盘数据包
        """
        kwargs = {}
        if date:
            kwargs["date"] = date
        return self.call_tool("limitup_review_workflow", **kwargs)
    
    # ==================== 工具发现 ====================
    
    def list_tools(self, force_refresh: bool = False) -> List[Dict[str, Any]]:
        """获取可用工具列表
        
        Args:
            force_refresh: 强制刷新缓存
            
        Returns:
            工具列表
        """
        now = time.time()
        
        # 检查缓存
        if (
            not force_refresh
            and self._tools_cache is not None
            and now - self._tools_cache_time < self._tools_cache_ttl
        ):
            return self._tools_cache
        
        # 调用 MCP tools/list
        payload = {
            "jsonrpc": "2.0",
            "id": self._next_request_id(),
            "method": "tools/list",
            "params": {},
        }
        
        try:
            response = self.client.post(self.base_url, json=payload)
            response.raise_for_status()
            result = response.json()
            
            tools = result.get("result", {}).get("tools", [])
            
            # 更新缓存
            self._tools_cache = tools
            self._tools_cache_time = now
            
            return tools
            
        except Exception as e:
            logger.error(f"获取悟道工具列表失败: {e}")
            return self._tools_cache or []
    
    # ==================== 资源管理 ====================
    
    def close(self):
        """关闭 HTTP 客户端"""
        if self._client and not self._client.is_closed:
            self._client.close()
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()


class WudaoMCPError(Exception):
    """悟道 MCP 调用异常"""
    
    def __init__(self, message: str, error_code: Optional[int] = None):
        super().__init__(message)
        self.error_code = error_code


# ==================== 全局客户端实例 ====================

_wudao_client: Optional[WudaoMCPClient] = None


def get_wudao_client() -> WudaoMCPClient:
    """获取悟道 MCP 客户端单例
    
    Returns:
        WudaoMCPClient 实例
    """
    global _wudao_client
    
    if _wudao_client is None:
        _wudao_client = WudaoMCPClient()
    
    return _wudao_client


def reset_wudao_client():
    """重置悟道 MCP 客户端（用于测试或重新初始化）"""
    global _wudao_client
    
    if _wudao_client is not None:
        _wudao_client.close()
        _wudao_client = None
