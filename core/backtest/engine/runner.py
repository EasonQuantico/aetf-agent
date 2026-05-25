"""回测引擎

信号 → 仓位 → 组合 → 执行 → PnL → 指标
"""

from typing import Optional
from datetime import datetime
import pandas as pd
import numpy as np
from loguru import logger

from core.data.schema import ETFState, SignalType, BacktestResult
from core.data.astock.provider import get_data_provider
from core.backtest.broker import SimulatedBroker
from core.backtest.metrics.calculator import MetricsCalculator
from app.config.settings import backtest_config


class BacktestEngine:
    """回测引擎

    流水线：信号 → 仓位计算 → 组合构建 → 模拟执行 → 盈亏计算 → 绩效指标
    """

    def __init__(self):
        self.provider = get_data_provider()
        self.metrics = MetricsCalculator()

    def run_single(
        self,
        code: str,
        signals: pd.DataFrame,
        initial_capital: Optional[float] = None,
        commission_rate: Optional[float] = None,
        transfer_fee_rate: Optional[float] = None,
        slippage_rate: Optional[float] = None,
    ) -> dict:
        """单只 ETF 回测

        Args:
            code: ETF 代码
            signals: 信号 DataFrame，需包含 [date, signal, price] 列
            initial_capital: 初始资金
            commission_rate: 佣金率
            transfer_fee_rate: 过户费率
            slippage_rate: 滑点率

        Returns:
            回测结果 dict
        """
        capital = initial_capital or backtest_config.initial_capital
        broker = SimulatedBroker(
            initial_capital=capital,
            commission_rate=commission_rate or backtest_config.commission_rate,
            transfer_fee_rate=transfer_fee_rate or backtest_config.transfer_fee_rate,
            slippage_rate=slippage_rate or backtest_config.slippage_rate,
        )

        portfolio_values = []
        weights_history = []

        for _, row in signals.iterrows():
            date = str(row.get("date", ""))
            signal = row.get("signal", "hold")
            price = float(row.get("price", row.get("close", 0)))

            if price <= 0:
                continue

            # 执行交易
            if signal == "buy":
                if code not in broker.positions:
                    broker.buy(code, price, timestamp=date)
            elif signal == "sell":
                if code in broker.positions:
                    broker.sell(code, price, timestamp=date)

            # 记录组合价值
            pv = broker.get_portfolio_value({code: price})
            portfolio_values.append({"date": date, "portfolio_value": pv})

            # 记录权重
            weights = broker.get_portfolio_weights({code: price})
            weights_history.append(weights)

        if not portfolio_values:
            return {"error": "无有效回测数据"}

        # 计算绩效
        pv_df = pd.DataFrame(portfolio_values)
        pv_df["date"] = pd.to_datetime(pv_df["date"])
        pv_df = pv_df.set_index("date")

        returns = pv_df["portfolio_value"].pct_change().dropna()

        result = self.metrics.evaluate(returns, pv_df["portfolio_value"])

        # 添加回测元数据
        result.update({
            "code": code,
            "initial_capital": capital,
            "final_capital": pv_df["portfolio_value"].iloc[-1] if not pv_df.empty else capital,
            "total_trades": len(broker.trades),
            "total_commission": broker.total_commission,
            "total_transfer_fee": broker.total_transfer_fee,
            "total_sh_transfer_fee": broker.total_sh_transfer_fee,
            "total_slippage": broker.total_slippage,
            "portfolio_values": pv_df,
            "trades": broker.trades,
        })

        return result

    def run_portfolio(
        self,
        codes: list[str],
        signal_generator=None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        initial_capital: Optional[float] = None,
        rebalance_freq: str = "weekly",
    ) -> dict:
        """组合回测

        Args:
            codes: ETF 代码列表
            signal_generator: 信号生成函数 (code, hist_df) → DataFrame
            start_date: 起始日期
            end_date: 结束日期
            initial_capital: 初始资金
            rebalance_freq: 再平衡频率 daily/weekly/monthly

        Returns:
            回测结果 dict
        """
        from core.quant.signals import SignalEngine

        capital = initial_capital or backtest_config.initial_capital
        broker = SimulatedBroker(initial_capital=capital)
        signal_engine = SignalEngine()

        # 获取所有 ETF 历史数据
        hist_data = {}
        for code in codes:
            df = self.provider.get_etf_hist(code, start_date=start_date, end_date=end_date)
            if not df.empty:
                hist_data[code] = df

        if not hist_data:
            return {"error": "无可用历史数据"}

        # 对齐日期
        all_dates = set()
        for df in hist_data.values():
            if "date" in df.columns:
                all_dates.update(df["date"].astype(str).tolist())

        all_dates = sorted(all_dates)
        portfolio_values = []
        weights_history = []

        for date in all_dates:
            prices = {}

            # 获取当日价格
            for code, df in hist_data.items():
                day_data = df[df["date"].astype(str) == date]
                if not day_data.empty:
                    prices[code] = float(day_data.iloc[-1]["close"])

            if not prices:
                continue

            # 再平衡逻辑（简化：每5个交易日再平衡一次）
            day_idx = all_dates.index(date)
            if day_idx % 5 == 0 or not broker.positions:
                # 等权买入
                n_codes = len(prices)
                if n_codes > 0:
                    target_per_etf = capital / n_codes
                    for code, price in prices.items():
                        if code in broker.positions:
                            # 调仓
                            pos = broker.positions[code]
                            if pos.market_value > target_per_etf * 1.1:
                                broker.sell(code, price, timestamp=date)
                                broker.buy(code, price, amount=target_per_etf, timestamp=date)
                        else:
                            broker.buy(code, price, amount=target_per_etf, timestamp=date)

            # 记录
            pv = broker.get_portfolio_value(prices)
            portfolio_values.append({"date": date, "portfolio_value": pv})
            weights = broker.get_portfolio_weights(prices)
            weights_history.append(weights)

        if not portfolio_values:
            return {"error": "回测期间无交易数据"}

        # 计算绩效
        pv_df = pd.DataFrame(portfolio_values)
        pv_df["date"] = pd.to_datetime(pv_df["date"])
        pv_df = pv_df.set_index("date")

        returns = pv_df["portfolio_value"].pct_change().dropna()

        result = self.metrics.evaluate(returns, pv_df["portfolio_value"])
        result.update({
            "codes": codes,
            "initial_capital": capital,
            "final_capital": pv_df["portfolio_value"].iloc[-1] if not pv_df.empty else capital,
            "total_trades": len(broker.trades),
            "total_commission": broker.total_commission,
            "total_slippage": broker.total_slippage,
        })

        return result
