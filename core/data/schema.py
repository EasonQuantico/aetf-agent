"""ETFState 统一数据结构定义

所有 Agent 只能读取 ETFState、只能写入自己的专属字段，确保数据一致性。
"""

from typing import Optional
from pydantic import BaseModel, Field
from enum import Enum


class SignalType(str, Enum):
    """信号类型"""
    BUY = "buy"
    HOLD = "hold"
    SELL = "sell"


class RiskLevel(str, Enum):
    """风险等级"""
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    EXTREME = "extreme"


class MACDSignal(str, Enum):
    """MACD 信号"""
    BULLISH = "bullish"
    BEARISH = "bearish"
    NEUTRAL = "neutral"


class TrendDirection(str, Enum):
    """趋势方向"""
    UP = "up"
    DOWN = "down"
    SIDEWAYS = "sideways"


class SentimentPolarity(str, Enum):
    """情绪极性"""
    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


# ===== 基本信息 =====
class BasicInfo(BaseModel):
    """ETF 基本信息"""
    code: str = Field(default="", description="ETF 代码，如 516000")
    name: str = Field(default="", description="ETF 名称，如 科技ETF")
    industry: str = Field(default="", description="一级行业门类")
    sub_industry: str = Field(default="", description="二级细分赛道")
    market_cap: Optional[float] = Field(None, description="总市值（亿）")
    list_date: Optional[str] = Field(None, description="上市日期")


# ===== 行情数据 =====
class MarketData(BaseModel):
    """行情数据"""
    current_price: Optional[float] = Field(None, description="当前价")
    open: Optional[float] = Field(None, description="今开")
    high: Optional[float] = Field(None, description="最高")
    low: Optional[float] = Field(None, description="最低")
    close: Optional[float] = Field(None, description="昨收")
    change_pct: Optional[float] = Field(None, description="涨跌幅(%)")
    change_amt: Optional[float] = Field(None, description="涨跌额")
    volume: Optional[float] = Field(None, description="成交量")
    amount: Optional[float] = Field(None, description="成交额（万）")
    turn_over_rate: Optional[float] = Field(None, description="换手率(%)")
    volume_ratio: Optional[float] = Field(None, description="量比")


# ===== 估值数据 =====
class ValuationData(BaseModel):
    """估值数据"""
    pe_ttm: Optional[float] = Field(None, description="PE(TTM)")
    pb: Optional[float] = Field(None, description="PB")
    ps: Optional[float] = Field(None, description="PS")
    total_mv: Optional[float] = Field(None, description="总市值")
    circ_mv: Optional[float] = Field(None, description="流通市值")
    peg: Optional[float] = Field(None, description="PEG")


# ===== 资金流向 =====
class CapitalFlow(BaseModel):
    """资金流向数据"""
    northbound_net: Optional[float] = Field(None, description="北向资金净流入")
    main_net_inflow: Optional[float] = Field(None, description="主力净流入")
    super_large_net: Optional[float] = Field(None, description="超大单净流入")
    large_net: Optional[float] = Field(None, description="大单净流入")
    medium_net: Optional[float] = Field(None, description="中单净流入")
    small_net: Optional[float] = Field(None, description="小单净流入")
    margin_balance: Optional[float] = Field(None, description="融资融券余额")
    block_trade_premium: Optional[float] = Field(None, description="大宗交易溢价率")


# ===== 技术指标 =====
class TechnicalIndicators(BaseModel):
    """技术指标"""
    ma5: Optional[float] = Field(None, description="MA5")
    ma10: Optional[float] = Field(None, description="MA10")
    ma20: Optional[float] = Field(None, description="MA20")
    ma60: Optional[float] = Field(None, description="MA60")
    rsi_14: Optional[float] = Field(None, description="RSI(14)")
    macd: Optional[str] = Field(None, description="MACD 信号")
    macd_hist: Optional[float] = Field(None, description="MACD 柱状值")
    adx: Optional[float] = Field(None, description="ADX")
    atr: Optional[float] = Field(None, description="ATR")
    boll_upper: Optional[float] = Field(None, description="布林带上轨")
    boll_lower: Optional[float] = Field(None, description="布林带下轨")
    kdj_k: Optional[float] = Field(None, description="KDJ-K")
    kdj_d: Optional[float] = Field(None, description="KDJ-D")


# ===== 新闻条目 =====
class NewsItem(BaseModel):
    """新闻条目"""
    title: str = Field(..., description="标题")
    time: Optional[str] = Field(None, description="时间")
    source: Optional[str] = Field(None, description="来源")
    content: Optional[str] = Field(None, description="内容摘要")
    sentiment: Optional[str] = Field(None, description="情感极性")


# ===== 风险指标 =====
class RiskMetrics(BaseModel):
    """风险指标"""
    volatility_30d: Optional[float] = Field(None, description="30日波动率")
    volatility_60d: Optional[float] = Field(None, description="60日波动率")
    max_drawdown_1y: Optional[float] = Field(None, description="1年最大回撤")
    liquidity_score: Optional[float] = Field(None, description="流动性评分 0-1")
    delisting_risk: Optional[str] = Field(None, description="清盘风险")
    var_95: Optional[float] = Field(None, description="95% VaR")
    tracking_error: Optional[float] = Field(None, description="跟踪误差")


# ===== Agent 信号 =====
class AgentSignal(BaseModel):
    """单个 Agent 信号"""
    signal: SignalType = Field(..., description="信号: buy/hold/sell")
    confidence: float = Field(..., ge=0, le=1, description="置信度 [0,1]")
    reasoning: str = Field(..., description="推理链")


class ValuationSignal(BaseModel):
    """估值 Agent 信号"""
    fair_value: Optional[float] = Field(None, description="公允价值")
    margin_of_safety: Optional[float] = Field(None, description="安全边际")
    pe_percentile: Optional[float] = Field(None, description="PE 分位数")
    pb_percentile: Optional[float] = Field(None, description="PB 分位数")


class FundamentalsSignal(BaseModel):
    """基本面信号"""
    roe: Optional[float] = Field(None, description="ROE")
    score: Optional[float] = Field(None, description="基本面评分")


class TechnicalSignal(BaseModel):
    """技术信号"""
    trend: Optional[str] = Field(None, description="趋势方向")
    rsi_signal: Optional[str] = Field(None, description="RSI 信号")
    macd_signal: Optional[str] = Field(None, description="MACD 信号")


class SentimentSignal(BaseModel):
    """情绪信号"""
    score: Optional[float] = Field(None, description="情绪评分")
    news_sentiment: Optional[str] = Field(None, description="新闻情绪")


class RiskSignal(BaseModel):
    """风险信号"""
    var_95: Optional[float] = Field(None, description="95% VaR")
    risk_score: Optional[float] = Field(None, description="风险评分")
    risk_level: Optional[str] = Field(None, description="风险等级")


class AgentSignals(BaseModel):
    """所有 Agent 信号集合"""
    buffett: Optional[AgentSignal] = Field(None, description="巴菲特 Agent")
    munger: Optional[AgentSignal] = Field(None, description="芒格 Agent")
    graham: Optional[AgentSignal] = Field(None, description="格雷厄姆 Agent")
    lynch: Optional[AgentSignal] = Field(None, description="林奇 Agent")
    valuation: Optional[ValuationSignal] = Field(None, description="估值 Agent")
    fundamentals: Optional[FundamentalsSignal] = Field(None, description="基本面 Agent")
    technicals: Optional[TechnicalSignal] = Field(None, description="技术 Agent")
    sentiment: Optional[SentimentSignal] = Field(None, description="情绪 Agent")
    risk: Optional[RiskSignal] = Field(None, description="风险 Agent")


# ===== 综合评分 =====
class Score(BaseModel):
    """综合评分"""
    quant_factor_score: Optional[float] = Field(None, description="量化因子评分 1-5")
    agent_opinion_score: Optional[float] = Field(None, description="Agent 意见评分 1-5")
    sentiment_adjust: Optional[float] = Field(None, description="新闻情绪微调 1-5")
    final_score: Optional[float] = Field(None, description="综合评分 1-5")
    recommendation: Optional[SignalType] = Field(None, description="建议方向")


# ===== 回测结果 =====
class BacktestResult(BaseModel):
    """回测结果"""
    annual_return: Optional[float] = Field(None, description="年化收益率")
    max_drawdown: Optional[float] = Field(None, description="最大回撤")
    sharpe: Optional[float] = Field(None, description="夏普比率")
    sortino: Optional[float] = Field(None, description="Sortino 比率")
    calmar: Optional[float] = Field(None, description="Calmar 比率")
    win_rate: Optional[float] = Field(None, description="胜率")
    alpha: Optional[float] = Field(None, description="Alpha")
    beta: Optional[float] = Field(None, description="Beta")
    turnover: Optional[float] = Field(None, description="换手率")
    information_ratio: Optional[float] = Field(None, description="信息比率")


# ===== ETFState 根模型 =====
class ETFState(BaseModel):
    """ETF 统一状态数据结构

    所有 Agent 只能读取 ETFState、只能写入自己的专属字段。
    """
    basic_info: BasicInfo = Field(default_factory=BasicInfo)
    market_data: MarketData = Field(default_factory=MarketData)
    valuation_data: ValuationData = Field(default_factory=ValuationData)
    capital_flow: CapitalFlow = Field(default_factory=CapitalFlow)
    technical_indicators: TechnicalIndicators = Field(default_factory=TechnicalIndicators)
    news_data: list[NewsItem] = Field(default_factory=list)
    risk_metrics: RiskMetrics = Field(default_factory=RiskMetrics)
    agent_signals: AgentSignals = Field(default_factory=AgentSignals)
    score: Score = Field(default_factory=Score)
    backtest_result: Optional[BacktestResult] = Field(None)

    # 元信息
    errors: list[str] = Field(default_factory=list, description="处理过程中的错误信息")
    updated_at: Optional[str] = Field(None, description="最后更新时间")

    class Config:
        arbitrary_types_allowed = True
