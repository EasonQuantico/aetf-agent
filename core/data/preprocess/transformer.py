"""数据预处理与 ETFState 格式化

将原始数据清洗、转换为标准 ETFState 结构
"""

from typing import Optional
from datetime import datetime

import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import (
    ETFState, BasicInfo, MarketData, ValuationData, CapitalFlow,
    TechnicalIndicators, NewsItem, RiskMetrics,
)
from core.data.etf_pool.classifier import classify_etf
from core.data.astock.provider import get_data_provider
from core.data.cache.manager import get_cache, RedisCache


def safe_float(val) -> Optional[float]:
    """安全转换为 float"""
    if val is None or pd.isna(val):
        return None
    try:
        return float(val)
    except (ValueError, TypeError):
        return None


def safe_str(val) -> Optional[str]:
    """安全转换为 str"""
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return None
    try:
        return str(val)
    except (ValueError, TypeError):
        return None


class DataPreprocessor:
    """数据预处理器

    负责将原始数据源的数据清洗、格式化为 ETFState
    """

    def __init__(self):
        self.provider = get_data_provider()
        self.cache = get_cache()

    def build_basic_info(self, code: str, name: str, **kwargs) -> BasicInfo:
        """构建基本信息"""
        industry, sub_industry = classify_etf(name, code)
        return BasicInfo(
            code=code,
            name=name,
            industry=industry,
            sub_industry=sub_industry,
            market_cap=kwargs.get("market_cap"),
            list_date=kwargs.get("list_date"),
        )

    def build_market_data(self, row: pd.Series) -> MarketData:
        """从行情数据行构建 MarketData"""
        return MarketData(
            current_price=safe_float(row.get("current_price") or row.get("最新价")),
            open=safe_float(row.get("open") or row.get("今开")),
            high=safe_float(row.get("high") or row.get("最高")),
            low=safe_float(row.get("low") or row.get("最低")),
            close=safe_float(row.get("close") or row.get("昨收")),
            change_pct=safe_float(row.get("change_pct") or row.get("涨跌幅")),
            change_amt=safe_float(row.get("change_amt") or row.get("涨跌额")),
            volume=safe_float(row.get("volume") or row.get("成交量")),
            amount=safe_float(row.get("amount") or row.get("成交额")),
            turn_over_rate=safe_float(row.get("turn_over_rate") or row.get("换手率")),
            volume_ratio=safe_float(row.get("volume_ratio") or row.get("量比")),
        )

    def build_valuation_data(self, row: pd.Series) -> ValuationData:
        """从行情数据行构建 ValuationData"""
        return ValuationData(
            pe_ttm=safe_float(row.get("pe_ttm") or row.get("市盈率-动态")),
            pb=safe_float(row.get("pb") or row.get("市净率")),
            ps=safe_float(row.get("ps")),
            total_mv=safe_float(row.get("total_mv") or row.get("总市值")),
            circ_mv=safe_float(row.get("circ_mv") or row.get("流通市值")),
            peg=safe_float(row.get("peg")),
        )

    def build_news_items(self, code: str, limit: int = 10) -> list[NewsItem]:
        """获取并构建新闻列表"""
        try:
            df = self.provider.get_stock_news(code)
            if df.empty:
                return []
            items = []
            for _, row in df.head(limit).iterrows():
                # stock_news_em 列名: 关键词, 新闻标题, 新闻内容, 发布时间, 文章来源, 新闻链接
                items.append(NewsItem(
                    title=safe_str(
                        row.get("新闻标题") or row.get("标题") or row.get("title", "")
                    ) or "",
                    time=safe_str(row.get("发布时间") or row.get("time")),
                    source=safe_str(
                        row.get("文章来源") or row.get("来源") or row.get("source")
                    ),
                    content=safe_str(
                        row.get("新闻内容") or row.get("内容") or row.get("content")
                    ),
                    sentiment=self._quick_sentiment(
                        safe_str(row.get("新闻标题") or row.get("标题") or row.get("title", ""))
                    ),
                ))
            return items
        except Exception as e:
            logger.error(f"构建新闻数据失败 {code}: {e}")
            return []

    def build_etf_state_from_spot(self, code: str, name: str, row: pd.Series, *, fetch_stock_news: bool = False) -> ETFState:
        """从实时行情快照构建完整 ETFState

        Args:
            code: ETF 代码
            name: ETF 名称
            row: 行情数据行
            fetch_stock_news: 是否获取个股新闻（批量筛选时关闭以提速）
        """
        # 市值转换（元 → 亿）
        total_mv = safe_float(row.get("total_mv") or row.get("总市值"))
        market_cap = total_mv / 1e8 if total_mv and total_mv > 0 else None
        circ_mv = safe_float(row.get("circ_mv") or row.get("流通市值"))
        circ_mv_yi = circ_mv / 1e8 if circ_mv and circ_mv > 0 else None

        # 从成交量/额估算资金流向（新浪数据不含主力资金，用成交额估算）
        capital_flow = self._estimate_capital_flow(row)

        # 获取新闻数据（带行业关键词缓存，批量模式跳过个股新闻以提速）
        news_data = self._fetch_news_with_cache(code, name, fetch_stock_news=fetch_stock_news)

        state = ETFState(
            basic_info=self.build_basic_info(code, name, market_cap=market_cap),
            market_data=self.build_market_data(row),
            valuation_data=ValuationData(
                pe_ttm=safe_float(row.get("pe_ttm") or row.get("市盈率-动态")),
                pb=safe_float(row.get("pb") or row.get("市净率")),
                total_mv=total_mv,
                circ_mv=circ_mv,
            ),
            capital_flow=capital_flow,
            news_data=news_data,
            updated_at=datetime.now().isoformat(),
        )
        return state

    # ===== 新闻缓存 =====
    _news_cache: dict = {}  # {industry: [NewsItem, ...]}
    _cailian_cache: list = []  # 财联社电报缓存
    _cailian_cache_time: Optional[datetime] = None

    def _fetch_news_with_cache(self, code: str, name: str, *, fetch_stock_news: bool = False) -> list:
        """获取新闻数据（带行业级缓存，避免逐只重复请求）

        策略：
        1. 先获取财联社宏观电报（5分钟缓存，行业关键词匹配）
        2. 东财个股新闻（仅详情模式启用，3条）
        3. 快速情感判断

        Args:
            code: ETF 代码
            name: ETF 名称
            fetch_stock_news: 是否获取个股新闻（批量模式跳过以提速）
        """
        from core.data.etf_pool.classifier import classify_etf

        industry, _ = classify_etf(name, code)
        now = datetime.now()
        news_items = []

        # 1. 财联社宏观电报（5分钟缓存）
        try:
            cache_valid = (
                self._cailian_cache_time is not None
                and (now - self._cailian_cache_time).seconds < 300
            )
            if not cache_valid:
                cailian_df = self.provider.get_cailian_news()
                if not cailian_df.empty:
                    self._cailian_cache = []
                    for _, r in cailian_df.head(30).iterrows():
                        # stock_info_global_cls 列名: 标题, 内容, 发布日期, 发布时间
                        title = safe_str(r.get("标题") or r.get("title", "")) or ""
                        self._cailian_cache.append({
                            "title": title,
                            "time": safe_str(r.get("发布时间") or r.get("time")),
                            "source": "财联社",
                            "content": safe_str(r.get("内容") or r.get("content")),
                        })
                    self._cailian_cache_time = now

            # 按行业关键词筛选相关电报
            industry_keywords = self._get_industry_keywords(industry)
            for item in self._cailian_cache:
                title = item.get("title", "")
                if any(kw in title for kw in industry_keywords):
                    news_items.append(NewsItem(
                        title=title,
                        time=item.get("time"),
                        source=item.get("source", "财联社"),
                        content=item.get("content"),
                        sentiment=self._quick_sentiment(title),
                    ))
        except Exception as e:
            logger.debug(f"财联社新闻获取失败: {e}")

        # 2. 东财个股新闻（仅详情模式启用，3条，每个ETF一个API请求，批量时跳过）
        if fetch_stock_news:
            # stock_news_em 列名: 关键词, 新闻标题, 新闻内容, 发布时间, 文章来源, 新闻链接
            try:
                df = self.provider.get_stock_news(code)
                if not df.empty:
                    for _, r in df.head(3).iterrows():
                        title = safe_str(
                            r.get("新闻标题") or r.get("标题") or r.get("title", "")
                        ) or ""
                        news_items.append(NewsItem(
                            title=title,
                            time=safe_str(r.get("发布时间") or r.get("time")),
                            source=safe_str(
                                r.get("文章来源") or r.get("来源") or r.get("source")
                            ),
                            content=safe_str(
                                r.get("新闻内容") or r.get("内容") or r.get("content")
                            ),
                            sentiment=self._quick_sentiment(title),
                        ))
            except Exception as e:
                logger.debug(f"个股新闻获取失败 {code}: {e}")

        return news_items[:10]

    @staticmethod
    def _get_industry_keywords(industry: str) -> list[str]:
        """获取行业关键词（用于从宏观新闻中筛选相关条目）"""
        keyword_map = {
            "科技": ["芯片", "半导体", "人工智能", "AI", "5G", "通信", "软件", "计算机", "电子", "科技", "华为", "中芯"],
            "金融": ["银行", "证券", "保险", "金融", "券商", "央行", "利率", "LPR", "A股"],
            "消费": ["消费", "食品", "饮料", "白酒", "家电", "零售", "电商", "茅台"],
            "医药": ["医药", "医疗", "药品", "中药", "创新药", "器械", "集采", "医保"],
            "新能源": ["新能源", "光伏", "锂电", "风电", "储能", "充电桩", "碳", "电动车"],
            "周期": ["有色", "钢铁", "煤炭", "化工", "石油", "铜", "铝", "大宗"],
            "军工": ["军工", "国防", "航天", "兵器", "航母", "导弹"],
            "制造": ["制造", "工业", "装备", "机械", "机床", "机器人"],
        }
        # 通用关键词（所有行业都匹配）
        common = ["A股", "大盘", "指数", "ETF", "市场", "板块", "资金", "行情"]
        return keyword_map.get(industry, []) + common

    @staticmethod
    def _quick_sentiment(title: str) -> Optional[str]:
        """基于关键词的快速情感判断"""
        if not title:
            return None
        positive_kw = [
            "利好", "上涨", "增长", "突破", "新高", "复苏", "超预期", "获批", "中标", "订单",
            "大涨", "飙升", "暴涨", "走强", "回升", "反弹", "利好", "净申购", "净流入",
            "加仓", "增持", "翻红", "走牛", "回暖", "盈利",
        ]
        negative_kw = [
            "利空", "下跌", "下滑", "亏损", "暴雷", "违约", "制裁", "限制", "处罚", "退市",
            "大跌", "暴跌", "重挫", "走弱", "承压", "回落", "净赎回", "净流出",
            "减仓", "减持", "破发", "破净", "清盘", "止损", "闪崩", "跌停",
        ]
        for kw in positive_kw:
            if kw in title:
                return "positive"
        for kw in negative_kw:
            if kw in title:
                return "negative"
        return "neutral"

    @staticmethod
    def _estimate_capital_flow(row: pd.Series) -> CapitalFlow:
        """从行情数据估算资金流向

        新浪数据不含主力资金分拆，用涨跌幅+成交额估算：
        - 涨 > 0: 主力净流入 ≈ 成交额 × 涨幅比例
        - 涨 < 0: 主力净流出 ≈ -成交额 × |跌幅|比例
        - 北向资金: 无法从行情估算，设为 None
        """
        amount = safe_float(row.get("amount") or row.get("成交额"))
        change_pct = safe_float(row.get("change_pct") or row.get("涨跌幅"))

        main_net = None
        if amount is not None and change_pct is not None and amount > 0:
            # 简单估算：主力净流入 ≈ 成交额 × sign(涨跌) × min(|涨跌幅|/5, 1) × 0.3
            # 假设主力贡献约30%的成交额方向性
            direction = 1.0 if change_pct > 0 else -1.0
            intensity = min(abs(change_pct) / 5.0, 1.0)
            main_net = round(amount * direction * intensity * 0.3, 2)

        # 大单/中单/小单估算（主力 = 超大单 + 大单）
        large_net = main_net * 0.6 if main_net is not None else None
        medium_net = main_net * 0.25 if main_net is not None else None
        small_net = main_net * 0.15 if main_net is not None else None
        super_large_net = main_net * 0.4 if main_net is not None else None

        return CapitalFlow(
            main_net_inflow=main_net,
            super_large_net=super_large_net,
            large_net=large_net,
            medium_net=medium_net,
            small_net=small_net,
        )

    def compute_technical_indicators(self, hist_df: pd.DataFrame) -> TechnicalIndicators:
        """从历史K线计算技术指标

        Args:
            hist_df: 历史K线 DataFrame
        """
        if hist_df.empty or len(hist_df) < 20:
            return TechnicalIndicators()

        close = hist_df["close"].astype(float)
        high = hist_df["high"].astype(float)
        low = hist_df["low"].astype(float)

        indicators = TechnicalIndicators()

        # MA 均线
        if len(close) >= 5:
            indicators.ma5 = round(float(close.rolling(5).mean().iloc[-1]), 4)
        if len(close) >= 10:
            indicators.ma10 = round(float(close.rolling(10).mean().iloc[-1]), 4)
        if len(close) >= 20:
            indicators.ma20 = round(float(close.rolling(20).mean().iloc[-1]), 4)
        if len(close) >= 60:
            indicators.ma60 = round(float(close.rolling(60).mean().iloc[-1]), 4)

        # RSI(14)
        if len(close) >= 15:
            delta = close.diff()
            gain = delta.clip(lower=0).rolling(14).mean()
            loss = (-delta.clip(upper=0)).rolling(14).mean()
            rs = gain / loss.replace(0, np.nan)
            indicators.rsi_14 = round(float(100 - (100 / (1 + rs.iloc[-1]))), 2) if not rs.iloc[-1] != rs.iloc[-1] else None

        # MACD
        if len(close) >= 35:
            ema12 = close.ewm(span=12, adjust=False).mean()
            ema26 = close.ewm(span=26, adjust=False).mean()
            dif = ema12 - ema26
            dea = dif.ewm(span=9, adjust=False).mean()
            macd_hist = 2 * (dif - dea)
            indicators.macd_hist = round(float(macd_hist.iloc[-1]), 4)
            if macd_hist.iloc[-1] > 0 and macd_hist.iloc[-2] <= 0 if len(macd_hist) > 1 else False:
                indicators.macd = "bullish"
            elif macd_hist.iloc[-1] < 0 and macd_hist.iloc[-2] >= 0 if len(macd_hist) > 1 else False:
                indicators.macd = "bearish"
            else:
                indicators.macd = "neutral"

        # ATR
        if len(close) >= 15:
            tr = pd.concat([
                high - low,
                (high - close.shift(1)).abs(),
                (low - close.shift(1)).abs(),
            ], axis=1).max(axis=1)
            indicators.atr = round(float(tr.rolling(14).mean().iloc[-1]), 4)

        # ADX
        if len(close) >= 30:
            plus_dm = high.diff()
            minus_dm = low.diff()
            plus_dm = plus_dm.where((plus_dm > minus_dm.abs()) & (plus_dm > 0), 0)
            minus_dm = (-minus_dm).where((minus_dm.abs() > plus_dm) & (minus_dm < 0), 0)
            tr14 = tr.rolling(14).sum()
            plus_di = 100 * plus_dm.rolling(14).sum() / tr14
            minus_di = 100 * (-minus_dm).rolling(14).sum() / tr14
            dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
            indicators.adx = round(float(dx.rolling(14).mean().iloc[-1]), 2) if not dx.empty else None

        return indicators

    def compute_risk_metrics(self, hist_df: pd.DataFrame) -> RiskMetrics:
        """从历史K线计算风险指标"""
        if hist_df.empty or len(hist_df) < 30:
            return RiskMetrics()

        close = hist_df["close"].astype(float)
        returns = close.pct_change().dropna()

        metrics = RiskMetrics()

        # 波动率
        if len(returns) >= 20:
            metrics.volatility_30d = round(float(returns.tail(20).std() * np.sqrt(252)), 4)
        if len(returns) >= 40:
            metrics.volatility_60d = round(float(returns.tail(40).std() * np.sqrt(252)), 4)

        # 最大回撤
        cummax = close.cummax()
        drawdown = (close - cummax) / cummax
        metrics.max_drawdown_1y = round(float(drawdown.min()), 4)

        # VaR (95%)
        if len(returns) >= 60:
            metrics.var_95 = round(float(returns.quantile(0.05)), 4)

        # 流动性评分
        if "volume" in hist_df.columns:
            avg_vol = hist_df["volume"].astype(float).tail(20).mean()
            metrics.liquidity_score = min(1.0, avg_vol / 1e6) if avg_vol else None

        # 清盘风险
        if metrics.liquidity_score is not None and metrics.liquidity_score < 0.1:
            metrics.delisting_risk = "high"
        elif metrics.liquidity_score is not None and metrics.liquidity_score < 0.3:
            metrics.delisting_risk = "moderate"
        else:
            metrics.delisting_risk = "low"

        return metrics

    def enrich_etf_state(self, state: ETFState) -> ETFState:
        """用历史数据丰富 ETFState（技术指标 + 风险指标 + 资金流 + 新闻）

        Args:
            state: 基础 ETFState（已有行情快照数据）

        Returns:
            丰富后的 ETFState
        """
        code = state.basic_info.code
        errors = []

        # 获取历史K线
        try:
            hist_df = self.provider.get_etf_hist(code)
            if not hist_df.empty:
                state.technical_indicators = self.compute_technical_indicators(hist_df)
                state.risk_metrics = self.compute_risk_metrics(hist_df)
            else:
                errors.append(f"{code}: 历史K线数据为空")
        except Exception as e:
            errors.append(f"{code}: 获取历史K线失败 - {str(e)}")

        # 获取资金流向
        try:
            fund_df = self.provider.get_stock_fund_flow(code)
            if not fund_df.empty:
                latest = fund_df.iloc[-1]
                state.capital_flow = CapitalFlow(
                    main_net_inflow=safe_float(latest.get("主力净流入-净额")),
                    super_large_net=safe_float(latest.get("超大单净流入-净额")),
                    large_net=safe_float(latest.get("大单净流入-净额")),
                    medium_net=safe_float(latest.get("中单净流入-净额")),
                    small_net=safe_float(latest.get("小单净流入-净额")),
                )
        except Exception as e:
            errors.append(f"{code}: 获取资金流向失败 - {str(e)}")

        # 获取新闻
        try:
            state.news_data = self.build_news_items(code, limit=10)
        except Exception as e:
            errors.append(f"{code}: 获取新闻失败 - {str(e)}")

        state.errors = errors
        state.updated_at = datetime.now().isoformat()
        return state


# 全局实例
_preprocessor: Optional[DataPreprocessor] = None


def get_preprocessor() -> DataPreprocessor:
    """获取全局预处理器实例"""
    global _preprocessor
    if _preprocessor is None:
        _preprocessor = DataPreprocessor()
    return _preprocessor
