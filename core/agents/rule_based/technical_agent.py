"""技术指标 Agent（规则型）

RSI/MACD/ADX/均线判定 —— 纯规则引擎，不调用 LLM
"""

from loguru import logger

from core.data.schema import ETFState, AgentSignal, SignalType, TechnicalSignal


class TechnicalAgent:
    """技术指标 Agent

    规则型 Agent：不调用 LLM，直接基于技术指标计算
    """

    name = "technical_agent"
    description = "技术指标分析 Agent（规则型）"

    @staticmethod
    def _rsi_signal(rsi: float) -> tuple[str, float]:
        """RSI 信号判定

        Returns:
            (signal, confidence)
        """
        if rsi > 80:
            return "overbought", 0.9
        elif rsi > 70:
            return "overbought", 0.7
        elif rsi < 20:
            return "oversold", 0.9
        elif rsi < 30:
            return "oversold", 0.7
        else:
            return "neutral", 0.5

    @staticmethod
    def _macd_signal(macd_hist: float) -> tuple[str, float]:
        """MACD 信号判定"""
        if macd_hist > 0:
            return "bullish", min(0.9, 0.5 + abs(macd_hist) * 10)
        elif macd_hist < 0:
            return "bearish", min(0.9, 0.5 + abs(macd_hist) * 10)
        else:
            return "neutral", 0.3

    @staticmethod
    def _ma_signal(ma5: float, ma10: float, ma20: float) -> tuple[str, float]:
        """均线信号判定"""
        if ma5 > ma10 > ma20:
            return "bullish_alignment", 0.8
        elif ma5 < ma10 < ma20:
            return "bearish_alignment", 0.8
        elif ma5 > ma10:
            return "short_bullish", 0.6
        elif ma5 < ma10:
            return "short_bearish", 0.6
        else:
            return "neutral", 0.4

    def analyze(self, state: ETFState) -> AgentSignal:
        """分析 ETF 技术指标

        Returns:
            AgentSignal
        """
        tech = state.technical_indicators
        reasons = []
        buy_score = 0
        sell_score = 0
        total_weight = 0
        rsi_sig = None
        macd_sig = None

        # RSI 分析
        if tech.rsi_14 is not None:
            rsi_sig, rsi_conf = self._rsi_signal(tech.rsi_14)
            if rsi_sig == "oversold":
                buy_score += rsi_conf * 0.25
                reasons.append(f"RSI({tech.rsi_14:.1f})超卖")
            elif rsi_sig == "overbought":
                sell_score += rsi_conf * 0.25
                reasons.append(f"RSI({tech.rsi_14:.1f})超买")
            else:
                reasons.append(f"RSI({tech.rsi_14:.1f})中性")
            total_weight += 0.25

        # MACD 分析
        if tech.macd_hist is not None:
            macd_sig, macd_conf = self._macd_signal(tech.macd_hist)
            if macd_sig == "bullish":
                buy_score += macd_conf * 0.25
                reasons.append(f"MACD看多(柱状值{tech.macd_hist:.4f})")
            elif macd_sig == "bearish":
                sell_score += macd_conf * 0.25
                reasons.append(f"MACD看空(柱状值{tech.macd_hist:.4f})")
            total_weight += 0.25

        # 均线分析
        if tech.ma5 and tech.ma10 and tech.ma20:
            ma_sig, ma_conf = self._ma_signal(tech.ma5, tech.ma10, tech.ma20)
            if "bullish" in ma_sig:
                buy_score += ma_conf * 0.30
                reasons.append(f"均线{ma_sig}")
            elif "bearish" in ma_sig:
                sell_score += ma_conf * 0.30
                reasons.append(f"均线{ma_sig}")
            total_weight += 0.30

        # ADX 趋势强度
        if tech.adx is not None:
            if tech.adx > 25:
                reasons.append(f"ADX({tech.adx:.1f})趋势明确")
                # 趋势明确时增加信号权重
                if buy_score > sell_score:
                    buy_score += 0.1
                else:
                    sell_score += 0.1
            else:
                reasons.append(f"ADX({tech.adx:.1f})趋势不明")
            total_weight += 0.20

        # 综合判断
        if total_weight == 0:
            return AgentSignal(
                signal=SignalType.HOLD,
                confidence=0.3,
                reasoning="技术指标数据不足",
            )

        net_score = (buy_score - sell_score) / total_weight if total_weight > 0 else 0

        if net_score > 0.3:
            signal = SignalType.BUY
        elif net_score < -0.3:
            signal = SignalType.SELL
        else:
            signal = SignalType.HOLD

        confidence = min(0.95, abs(net_score) + 0.3)

        # 写入技术信号子字段
        state.agent_signals.technicals = TechnicalSignal(
            trend="up" if net_score > 0.2 else ("down" if net_score < -0.2 else "sideways"),
            rsi_signal=rsi_sig if tech.rsi_14 else None,
            macd_signal=macd_sig if tech.macd_hist else None,
        )

        return AgentSignal(
            signal=signal,
            confidence=round(confidence, 4),
            reasoning="；".join(reasons) if reasons else "技术指标中性",
        )
