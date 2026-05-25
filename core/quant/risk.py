"""风险分析引擎

ETF 级 + 组合级 + 市场级，三层风险控制
"""

from typing import Optional
from loguru import logger

from core.data.schema import ETFState, RiskLevel


class RiskEngine:
    """风险分析引擎"""

    # ===== ETF 级风险阈值 =====
    ETF_LIQUIDITY_WARNING = 100  # 日均成交额 < 100 万 → 警告
    ETF_LIQUIDITY_DANGER = 50   # 日均成交额 < 50 万 → 危险
    ETF_DELISTING_THRESHOLD = 1  # 总市值 < 1 亿 → 清盘风险
    ETF_TRACKING_ERROR_WARNING = 0.02  # 跟踪误差 > 2% → 警告
    ETF_PREMIUM_WARNING = 0.01  # 折溢价 > 1% → 提示

    # ===== 组合级风险阈值 =====
    PORTFOLIO_INDUSTRY_MAX = 0.40  # 行业集中度 > 40%
    PORTFOLIO_VOLATILITY_MAX = 0.30  # 组合波动率 > 30%
    PORTFOLIO_DRAWDOWN_MAX = -0.20  # 组合最大回撤 > 20%
    PORTFOLIO_CORRELATION_MAX = 0.70  # 持仓相关性 > 0.7

    # ===== 市场级风险阈值 =====
    NORTHBOUND_OUTFLOW_DANGER = -5e9  # 北向单日净流出 > 50 亿

    def analyze_etf_risk(self, state: ETFState) -> dict:
        """ETF 级风险分析

        Returns:
            {
                "liquidity_risk": str,     # low/moderate/high/extreme
                "delisting_risk": str,      # low/moderate/high
                "tracking_error_risk": str, # low/moderate/high
                "overall_risk": RiskLevel,
                "risk_details": list[str],
            }
        """
        details = []
        risks = {}

        # 流动性风险
        amount = state.market_data.amount  # 成交额（万）
        if amount is not None:
            if amount < self.ETF_LIQUIDITY_DANGER:
                risks["liquidity_risk"] = "extreme"
                details.append(f"极端流动性风险：日均成交额 {amount:.0f}万 < {self.ETF_LIQUIDITY_DANGER}万")
            elif amount < self.ETF_LIQUIDITY_WARNING:
                risks["liquidity_risk"] = "high"
                details.append(f"流动性警告：日均成交额 {amount:.0f}万 < {self.ETF_LIQUIDITY_WARNING}万")
            else:
                risks["liquidity_risk"] = "low"
        else:
            risks["liquidity_risk"] = "unknown"

        # 清盘风险
        market_cap = state.basic_info.market_cap
        if market_cap is not None:
            if market_cap < self.ETF_DELISTING_THRESHOLD:
                risks["delisting_risk"] = "high"
                details.append(f"清盘风险：总市值 {market_cap:.2f}亿 < {self.ETF_DELISTING_THRESHOLD}亿")
            elif market_cap < 2:
                risks["delisting_risk"] = "moderate"
                details.append(f"清盘风险提示：总市值 {market_cap:.2f}亿偏低")
            else:
                risks["delisting_risk"] = "low"
        else:
            risks["delisting_risk"] = "unknown"

        # 跟踪误差风险
        tracking_error = state.risk_metrics.tracking_error
        if tracking_error is not None:
            if tracking_error > self.ETF_TRACKING_ERROR_WARNING:
                risks["tracking_error_risk"] = "high"
                details.append(f"跟踪误差偏高: {tracking_error:.2%}")
            else:
                risks["tracking_error_risk"] = "low"
        else:
            risks["tracking_error_risk"] = "unknown"

        # 综合风险等级
        risk_scores = {"low": 0, "moderate": 1, "high": 2, "extreme": 3, "unknown": 1}
        max_risk = max(
            risk_scores.get(risks.get("liquidity_risk", "unknown"), 1),
            risk_scores.get(risks.get("delisting_risk", "unknown"), 1),
            risk_scores.get(risks.get("tracking_error_risk", "unknown"), 1),
        )
        overall = [RiskLevel.LOW, RiskLevel.MODERATE, RiskLevel.HIGH, RiskLevel.EXTREME][max_risk]

        return {
            "liquidity_risk": risks.get("liquidity_risk", "unknown"),
            "delisting_risk": risks.get("delisting_risk", "unknown"),
            "tracking_error_risk": risks.get("tracking_error_risk", "unknown"),
            "overall_risk": overall,
            "risk_details": details,
        }

    def analyze_portfolio_risk(
        self, states: list[ETFState], weights: dict[str, float]
    ) -> dict:
        """组合级风险分析

        Returns:
            {
                "industry_concentration": dict,
                "portfolio_volatility": float,
                "max_drawdown": float,
                "correlation_risk": str,
                "warnings": list[str],
            }
        """
        warnings = []
        code_to_state = {s.basic_info.code: s for s in states}

        # 行业集中度
        industry_weights = {}
        for code, weight in weights.items():
            s = code_to_state.get(code)
            if s:
                ind = s.basic_info.industry
                industry_weights[ind] = industry_weights.get(ind, 0) + weight

        for ind, w in industry_weights.items():
            if w > self.PORTFOLIO_INDUSTRY_MAX:
                warnings.append(f"行业集中度过高: {ind} = {w:.1%}")

        # 组合波动率
        portfolio_vol = 0
        for code, weight in weights.items():
            s = code_to_state.get(code)
            if s:
                vol = s.risk_metrics.volatility_30d or 0.25
                portfolio_vol += weight * vol

        if portfolio_vol > self.PORTFOLIO_VOLATILITY_MAX:
            warnings.append(f"组合波动率偏高: {portfolio_vol:.2%}")

        # 组合最大回撤
        portfolio_drawdown = 0
        for code, weight in weights.items():
            s = code_to_state.get(code)
            if s:
                dd = s.risk_metrics.max_drawdown_1y or 0
                portfolio_drawdown += weight * dd

        if portfolio_drawdown < self.PORTFOLIO_DRAWDOWN_MAX:
            warnings.append(f"组合回撤偏大: {portfolio_drawdown:.2%}")

        return {
            "industry_concentration": industry_weights,
            "portfolio_volatility": round(portfolio_vol, 4),
            "max_drawdown": round(portfolio_drawdown, 4),
            "warnings": warnings,
        }

    def analyze_market_risk(self, states: list[ETFState]) -> dict:
        """市场级风险分析

        Returns:
            {
                "north_flow_warning": bool,
                "style_switch_risk": str,
                "policy_risk": str,
                "warnings": list[str],
            }
        """
        warnings = []

        # 北向资金突变
        north_flow_warning = False
        for s in states:
            nb = s.capital_flow.northbound_net
            if nb is not None and nb < self.NORTHBOUND_OUTFLOW_DANGER:
                north_flow_warning = True
                warnings.append(f"北向资金突变流出: {s.basic_info.name} 净流入 {nb/1e8:.1f}亿")
                break

        # 市场情绪极端值（简化判断）
        sentiment_extreme = False
        for s in states:
            vol = s.risk_metrics.volatility_30d
            if vol and vol > 0.50:
                sentiment_extreme = True
                warnings.append(f"市场波动率极端: {s.basic_info.name} 30日波动率 {vol:.2%}")
                break

        return {
            "north_flow_warning": north_flow_warning,
            "style_switch_risk": "unknown",
            "policy_risk": "unknown",
            "sentiment_extreme": sentiment_extreme,
            "warnings": warnings,
        }

    def compute_risk_score(self, state: ETFState) -> float:
        """计算 ETF 风险评分 0-5（5=最安全）

        Returns:
            risk_score: 0-5
        """
        score = 5.0  # 基线

        # 流动性
        liquidity = state.risk_metrics.liquidity_score
        if liquidity is not None:
            score -= (1 - liquidity) * 1.5

        # 波动率
        vol = state.risk_metrics.volatility_30d
        if vol is not None:
            if vol > 0.35:
                score -= 1.0
            elif vol > 0.25:
                score -= 0.5

        # 最大回撤
        dd = state.risk_metrics.max_drawdown_1y
        if dd is not None:
            if dd < -0.20:
                score -= 1.0
            elif dd < -0.10:
                score -= 0.5

        # 清盘风险
        if state.risk_metrics.delisting_risk == "high":
            score -= 2.0
        elif state.risk_metrics.delisting_risk == "moderate":
            score -= 1.0

        return max(0, min(5, round(score, 2)))
