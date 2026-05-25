"""回测报告页

策略回测与绩效展示 · 沪深300基准对比 · 超额收益分析 · 买卖点标注 · 策略说明
"""

import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from loguru import logger
from datetime import datetime, timedelta

from core.export.report_generator import HTMLReportGenerator

# 配色
_COLORS = {
    "primary": "#2d3142", "success": "#27ae60", "warning": "#d4a017",
    "danger": "#c0392b", "info": "#2c3e50", "neutral": "#8a8a9a",
    "benchmark": "#d4a017", "buy_marker": "#27ae60", "sell_marker": "#c0392b",
}

# Plotly 主题
_PLOTLY_THEME = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#4a5568", size=12),
)

# ===== 策略说明文档 =====
_STRATEGY_DOC = {
    "name": "MA5/MA20 均线交叉策略",
    "logic": (
        "本策略基于短期均线（MA5）与长期均线（MA20）的交叉信号进行趋势跟踪。"
        "当短期均线从下方穿越长期均线时产生金叉（买入信号），表明短期动能转强；"
        "当短期均线从上方穿越长期均线时产生死叉（卖出信号），表明短期动能转弱。"
    ),
    "entry": (
        "金叉买入：MA5 向上穿越 MA20（即当日 MA5 > MA20 且前一日 MA5 <= MA20）"
    ),
    "exit": (
        "死叉卖出：MA5 向下穿越 MA20（即当日 MA5 < MA20 且前一日 MA5 >= MA20）"
    ),
    "params": [
        ("短期均线", "MA5（5日简单移动平均线）"),
        ("长期均线", "MA20（20日简单移动平均线）"),
        ("信号延迟", "前20个交易日不产生信号（等待MA20建立）"),
    ],
    "risk_control": [
        ("仓位管理", "买入时使用 95% 可用资金，保留5%现金储备"),
        ("佣金", "买卖双向收取，默认万2.5（0.025%），最低5元/笔"),
        ("过户费", "沪市ETF/股票买卖双向收取，万0.1（0.001%）；深市免征。根据代码前缀自动判断：6/51/56/58开头为沪市，0/3/15/16开头为深市"),
        ("印花税", "ETF免征印花税（股票卖出收取0.05%，ETF不收）"),
        ("滑点模型", "买入价上浮、卖出价下浮（默认万1=0.01%），模拟真实成交偏差"),
        ("双边费率", "买入总费 = 佣金 + 过户费；卖出总费 = 佣金 + 过户费，买卖费率完全统一"),
        ("最小交易单位", "100股（1手）整数倍"),
        ("止损", "本策略未设置固定止损线，依赖均线死叉信号平仓"),
    ],
}


def render_backtest():
    """渲染回测报告页"""
    st.header("📈 回测报告")
    st.caption("策略回测 · 沪深300基准对比 · 超额收益分析")

    # 参数设置
    with st.sidebar:
        st.subheader("回测参数")
        code = st.text_input("ETF 代码", value="510300")
        initial_capital = st.number_input("初始资金(万)", value=100, min_value=10)
        commission_rate = st.number_input("佣金率(%)", value=0.025, min_value=0.0, max_value=1.0, step=0.005,
                                          help="ETF标准佣金：万1~万3，主流万2.5=0.025%，买卖双向收取") / 100
        transfer_fee_rate = st.number_input("过户费率(%)", value=0.001, min_value=0.0, max_value=1.0, step=0.001,
                                            help="沪市ETF过户费：万0.1=0.001%，买卖双向收取") / 100
        slippage_rate = st.number_input("滑点率(%)", value=0.01, min_value=0.0, max_value=1.0, step=0.005,
                                        help="ETF流动性好，通常万1=0.01%") / 100

        st.markdown("---")
        st.subheader("买入日期")
        default_start = datetime.now() - timedelta(days=365)
        start_date = st.date_input(
            "策略起始日期",
            value=default_start,
            min_value=datetime(2015, 1, 1).date(),
            max_value=datetime.now().date(),
        )
        end_date = st.date_input(
            "策略结束日期",
            value=datetime.now().date(),
            min_value=datetime(2015, 1, 1).date(),
            max_value=datetime.now().date(),
        )

        st.markdown("---")
        enable_benchmark = st.checkbox("沪深300 基准对比", value=True)
        show_trade_markers = st.checkbox("标注买卖点", value=True)

        run_backtest = st.button("🚀 开始回测", type="primary", use_container_width=True)

    if not run_backtest and "backtest_result" not in st.session_state:
        _render_strategy_doc()
        st.info("👈 请在左侧设置回测参数，然后点击「开始回测」")
        return

    if run_backtest:
        with st.spinner("正在运行回测..."):
            try:
                start_str = start_date.strftime("%Y%m%d")
                end_str = end_date.strftime("%Y%m%d")
                result = _run_backtest(
                    code, initial_capital * 10000,
                    commission_rate, slippage_rate,
                    start_date=start_str, end_date=end_str,
                    enable_benchmark=enable_benchmark,
                    transfer_fee_rate=transfer_fee_rate,
                )
                result["show_trade_markers"] = show_trade_markers
                st.session_state["backtest_result"] = result
            except Exception as e:
                st.error(f"回测失败: {e}")
                logger.error(f"回测失败: {e}", exc_info=True)
                return

    result = st.session_state.get("backtest_result")
    if not result:
        return

    _render_backtest_result(result)

    # === 内联导出与历史保存 ===
    from app.frontend.inline_export import render_inline_export_buttons

    render_inline_export_buttons(
        module="backtest",
        data=result,
        html_content=_build_backtest_html(result),
        label=result.get("code", ""),
        key_prefix="bt",
    )


def _build_backtest_html(result: dict) -> str:
    """从回测结果构建 HTML 报告"""
    gen = HTMLReportGenerator(title=f"AETF-Agent 回测报告 - {result.get('code', '')}")

    # 构建回测摘要
    perf_data = []
    perf_data.append({"label": "年化收益率", "value": f"{result.get('annual_return', 0):.2%}",
                      "color": "#e53e3e" if result.get('annual_return', 0) > 0 else "#276749"})
    perf_data.append({"label": "最大回撤", "value": f"{result.get('max_drawdown', 0):.2%}", "color": "#9b2c2c"})
    perf_data.append({"label": "夏普比率", "value": f"{result.get('sharpe_ratio', 0):.2f}"})
    perf_data.append({"label": "胜率", "value": f"{result.get('win_rate', 0):.2%}"})
    perf_data.append({"label": "总交易次数", "value": str(result.get('total_trades', 0))})

    content = HTMLReportGenerator.build_metrics_grid(perf_data)
    content += HTMLReportGenerator.build_abstract(
        f"MA5/MA20 均线交叉策略回测，标的 {result.get('code', '')}，"
        f"区间 {result.get('start_date', '')} ~ {result.get('end_date', '')}。"
    )

    gen.add_section("回测绩效", content)

    return gen.render(export_date=datetime.now().strftime("%Y-%m-%d %H:%M"))


def _run_backtest(
    code: str,
    initial_capital: float,
    commission_rate: float,
    slippage_rate: float,
    *,
    start_date: str = "",
    end_date: str = "",
    enable_benchmark: bool = True,
    transfer_fee_rate: float = 0.00001,
) -> dict:
    """运行回测"""
    from core.backtest.engine.runner import BacktestEngine
    from core.data.astock.provider import get_data_provider

    provider = get_data_provider()
    hist_df = provider.get_etf_hist(code, start_date=start_date, end_date=end_date)

    if hist_df.empty:
        raise ValueError(f"ETF {code} 历史数据为空，请检查代码或日期范围")

    # 确保数据严格从用户设定的起始日期开始
    if start_date:
        hist_df["date"] = pd.to_datetime(hist_df["date"])
        user_start = pd.to_datetime(start_date)
        hist_df = hist_df[hist_df["date"] >= user_start].reset_index(drop=True)
        if hist_df.empty:
            raise ValueError(f"ETF {code} 在 {start_date} 之后无历史数据")
    else:
        hist_df["date"] = pd.to_datetime(hist_df["date"])

    # 生成均线交叉信号
    close = hist_df["close"].astype(float)
    ma5 = close.rolling(5).mean()
    ma20 = close.rolling(20).mean()

    signals = pd.DataFrame({
        "date": hist_df["date"],
        "price": close,
        "close": close,
        "signal": "hold",
    })

    for i in range(1, len(signals)):
        if pd.notna(ma5.iloc[i]) and pd.notna(ma20.iloc[i]):
            if ma5.iloc[i] > ma20.iloc[i] and ma5.iloc[i-1] <= ma20.iloc[i-1]:
                signals.iloc[i, signals.columns.get_loc("signal")] = "buy"
            elif ma5.iloc[i] < ma20.iloc[i] and ma5.iloc[i-1] >= ma20.iloc[i-1]:
                signals.iloc[i, signals.columns.get_loc("signal")] = "sell"

    # 跳过前20个交易日（MA20建立期），信号从用户设定的起始日期 + 20个交易日后开始
    signals = signals.iloc[20:].reset_index(drop=True)

    engine = BacktestEngine()
    result = engine.run_single(
        code=code,
        signals=signals,
        initial_capital=initial_capital,
        commission_rate=commission_rate,
        transfer_fee_rate=transfer_fee_rate,
        slippage_rate=slippage_rate,
    )

    if "error" in result:
        return result

    # 将交易记录转换为 DataFrame 方便标注买卖点
    trades = result.get("trades", [])
    if trades:
        trade_records = []
        for t in trades:
            trade_records.append({
                "date": pd.to_datetime(t.timestamp) if t.timestamp else None,
                "direction": t.direction,
                "price": t.price,
                "quantity": t.quantity,
                "commission": t.commission,
                "transfer_fee": t.transfer_fee,
                "market": getattr(t, "market", ""),
            })
        result["trades_df"] = pd.DataFrame(trade_records)
    else:
        result["trades_df"] = pd.DataFrame()

    # 获取沪深300基准数据
    if enable_benchmark:
        pv_df = result.get("portfolio_values")
        if pv_df is not None and not pv_df.empty:
            benchmark_data = _fetch_benchmark_data(provider, pv_df, start_date, end_date)
            result["benchmark_data"] = benchmark_data
            result["enable_benchmark"] = True

            # 计算超额收益指标
            if benchmark_data is not None and not benchmark_data.empty:
                _compute_benchmark_metrics(result, pv_df, benchmark_data)

    result["start_date"] = start_date
    result["end_date"] = end_date
    result["code"] = code
    result["commission_rate"] = commission_rate
    result["transfer_fee_rate"] = transfer_fee_rate
    result["slippage_rate"] = slippage_rate
    result["initial_capital"] = initial_capital
    return result


def _fetch_benchmark_data(
    provider,
    pv_df: pd.DataFrame,
    start_date: str,
    end_date: str,
) -> pd.DataFrame:
    """获取沪深300基准数据，与回测区间对齐"""
    try:
        bench_df = provider.get_index_hist(
            symbol="000300",
            start_date=start_date,
            end_date=end_date,
        )
        if bench_df.empty:
            logger.warning("沪深300数据获取为空")
            return pd.DataFrame()

        bench_df["date"] = pd.to_datetime(bench_df["date"])
        bench_df = bench_df.set_index("date")

        bt_start = pv_df.index.min()
        bt_end = pv_df.index.max()
        bench_df = bench_df[(bench_df.index >= bt_start) & (bench_df.index <= bt_end)]

        if bench_df.empty:
            return pd.DataFrame()

        first_close = bench_df["close"].iloc[0]
        bench_df["benchmark_nav"] = bench_df["close"] / first_close

        return bench_df
    except Exception as e:
        logger.warning(f"获取沪深300基准数据失败: {e}")
        return pd.DataFrame()


def _compute_benchmark_metrics(result: dict, pv_df: pd.DataFrame, bench_df: pd.DataFrame):
    """计算策略 vs 基准的超额收益指标"""
    from core.backtest.metrics.calculator import MetricsCalculator

    try:
        strategy_nav = pv_df["portfolio_value"]
        strategy_returns = strategy_nav.pct_change().dropna()

        bench_close = bench_df["close"]
        bench_returns = bench_close.pct_change().dropna()

        common_idx = strategy_returns.index.intersection(bench_returns.index)
        if len(common_idx) < 2:
            return

        aligned_strategy = strategy_returns.loc[common_idx]
        aligned_benchmark = bench_returns.loc[common_idx]

        calc = MetricsCalculator()
        alpha, beta = calc.alpha_beta(aligned_strategy, aligned_benchmark)
        ir = calc.information_ratio(aligned_strategy, aligned_benchmark)

        result["alpha"] = round(alpha, 4)
        result["beta"] = round(beta, 4)
        result["information_ratio"] = round(ir, 4)

        bench_annual = calc.annual_return_from_returns(aligned_benchmark)
        result["benchmark_annual_return"] = round(bench_annual, 4)

        strategy_annual = result.get("annual_return", 0)
        result["excess_return"] = round(strategy_annual - bench_annual, 4)

        bench_nav = bench_df["benchmark_nav"]
        bench_mdd = calc.max_drawdown(bench_nav)
        result["benchmark_max_drawdown"] = round(bench_mdd, 4)

        excess_daily = aligned_strategy - aligned_benchmark
        excess_cumulative = (1 + excess_daily).cumprod()
        result["excess_cumulative"] = excess_cumulative

    except Exception as e:
        logger.warning(f"计算基准对比指标失败: {e}")


def _render_backtest_result(result: dict):
    """渲染回测结果"""
    if "error" in result:
        st.error(result["error"])
        return

    enable_benchmark = result.get("enable_benchmark", False)
    show_markers = result.get("show_trade_markers", True)
    trades_df = result.get("trades_df", pd.DataFrame())

    # === 核心指标 ===
    st.subheader("📊 核心绩效指标")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("年化收益率", f"{result.get('annual_return', 0):.2%}")
    col2.metric("最大回撤", f"{result.get('max_drawdown', 0):.2%}")
    col3.metric("夏普比率", f"{result.get('sharpe_ratio', 0):.2f}")
    col4.metric("胜率", f"{result.get('win_rate', 0):.2%}")

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Sortino 比率", f"{result.get('sortino_ratio', 0):.2f}")
    col2.metric("Calmar 比率", f"{result.get('calmar_ratio', 0):.2f}")
    col3.metric("总交易次数", f"{result.get('total_trades', 0)}")
    total_fee = result.get('total_commission', 0) + result.get('total_transfer_fee', 0)
    sh_tf = result.get('total_sh_transfer_fee', 0)
    sz_tf = result.get('total_transfer_fee', 0) - sh_tf
    col4.metric("总手续费", f"¥{total_fee:,.0f}", f"佣金¥{result.get('total_commission', 0):,.0f} + 过户费¥{result.get('total_transfer_fee', 0):,.0f}(沪市¥{sh_tf:.0f}/深市¥{sz_tf:.0f})")

    # === Alpha/Beta 和基准对比 ===
    if enable_benchmark and "alpha" in result:
        st.subheader("📊 策略 vs 沪深300 基准对比")

        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Alpha", f"{result.get('alpha', 0):.4f}",
                     "超额收益能力" if result.get('alpha', 0) > 0 else "收益不足")
        col2.metric("Beta", f"{result.get('beta', 0):.4f}",
                     "低Beta防御型" if result.get('beta', 0) < 0.8 else "高Beta进攻型" if result.get('beta', 0) > 1.2 else "中等Beta")
        col3.metric("信息比率(IR)", f"{result.get('information_ratio', 0):.2f}",
                     "超额收益稳定" if result.get('information_ratio', 0) > 0.5 else "")
        excess = result.get("excess_return", 0)
        col4.metric("超额年化收益", f"{excess:.2%}")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("策略年化收益", f"{result.get('annual_return', 0):.2%}")
        with col2:
            st.metric("沪深300年化收益", f"{result.get('benchmark_annual_return', 0):.2%}")
        with col3:
            st.metric("策略最大回撤", f"{result.get('max_drawdown', 0):.2%}",
                       f"基准 {result.get('benchmark_max_drawdown', 0):.2%}")

    # === 净值曲线（含买卖点标注）===
    pv_df = result.get("portfolio_values")
    if pv_df is not None and not pv_df.empty:
        st.subheader("📈 净值曲线" + ("（含买卖点标注）" if show_markers and not trades_df.empty else ""))

        strategy_nav = pv_df["portfolio_value"] / pv_df["portfolio_value"].iloc[0]

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=pv_df.index,
            y=strategy_nav,
            mode="lines",
            name="策略净值",
            line=dict(color=_COLORS["primary"], width=2.5),
        ))

        # 基准对比线
        if enable_benchmark:
            bench_df = result.get("benchmark_data")
            if bench_df is not None and not bench_df.empty and "benchmark_nav" in bench_df.columns:
                fig.add_trace(go.Scatter(
                    x=bench_df.index,
                    y=bench_df["benchmark_nav"],
                    mode="lines",
                    name="沪深300",
                    line=dict(color=_COLORS["benchmark"], width=2, dash="dash"),
                ))

        # 买卖点标注
        if show_markers and not trades_df.empty and "date" in trades_df.columns:
            # 在净值曲线上标注：找到交易日期对应的归一化净值
            buy_dates, buy_navs, buy_texts = [], [], []
            sell_dates, sell_navs, sell_texts = [], [], []

            for _, trade in trades_df.iterrows():
                t_date = trade["date"]
                if t_date is None or pd.isna(t_date):
                    continue

                # 找到交易日期对应的净值
                t_date = pd.to_datetime(t_date)
                # 在 pv_df 中找到最近的日期
                if t_date in pv_df.index:
                    nav_val = pv_df.loc[t_date, "portfolio_value"] / pv_df["portfolio_value"].iloc[0]
                else:
                    # 找最近的交易日
                    later = pv_df.index[pv_df.index >= t_date]
                    if len(later) == 0:
                        continue
                    nearest = later[0]
                    nav_val = pv_df.loc[nearest, "portfolio_value"] / pv_df["portfolio_value"].iloc[0]
                    t_date = nearest

                price = trade["price"]
                qty = trade["quantity"]
                comm = trade["commission"]
                tf = trade.get("transfer_fee", 0)
                total_t_fee = comm + tf
                mkt = trade.get("market", "")
                mkt_label = "沪市" if mkt == "SH" else "深市" if mkt == "SZ" else ""
                tf_note = f"过户费 ¥{tf:.1f}（{mkt_label}）" if tf > 0 else "过户费 ¥0（深市免征）"

                if trade["direction"] == "buy":
                    buy_dates.append(t_date)
                    buy_navs.append(nav_val)
                    buy_texts.append(f"买入 {price:.3f} x {qty}手 [{mkt_label}]<br>佣金 ¥{comm:.1f} + {tf_note} = ¥{total_t_fee:.1f}")
                else:
                    sell_dates.append(t_date)
                    sell_navs.append(nav_val)
                    sell_texts.append(f"卖出 {price:.3f} x {qty}手 [{mkt_label}]<br>佣金 ¥{comm:.1f} + {tf_note} = ¥{total_t_fee:.1f}")

            # 买入点 - 绿色上三角
            if buy_dates:
                fig.add_trace(go.Scatter(
                    x=buy_dates,
                    y=buy_navs,
                    mode="markers",
                    name=f"买入 ({len(buy_dates)}次)",
                    marker=dict(
                        symbol="triangle-up",
                        size=12,
                        color=_COLORS["buy_marker"],
                        line=dict(color="#fff", width=1),
                    ),
                    text=buy_texts,
                    hovertemplate="%{text}<extra></extra>",
                ))

            # 卖出点 - 红色下三角
            if sell_dates:
                fig.add_trace(go.Scatter(
                    x=sell_dates,
                    y=sell_navs,
                    mode="markers",
                    name=f"卖出 ({len(sell_dates)}次)",
                    marker=dict(
                        symbol="triangle-down",
                        size=12,
                        color=_COLORS["sell_marker"],
                        line=dict(color="#fff", width=1),
                    ),
                    text=sell_texts,
                    hovertemplate="%{text}<extra></extra>",
                ))

        fig.update_layout(
            xaxis_title="日期", yaxis_title="归一化净值",
            height=500, showlegend=True,
            legend=dict(
                orientation="h", yanchor="bottom", y=1.02,
                xanchor="right", x=1,
                font=dict(family="Inter", color="#4a5568", size=11),
            ),
            **_PLOTLY_THEME,
        )
        st.plotly_chart(fig, use_container_width=True)

    # === 超额收益曲线 ===
    if enable_benchmark and "excess_cumulative" in result:
        st.subheader("📈 累计超额收益曲线")

        excess_cum = result["excess_cumulative"]
        fig2 = go.Figure()

        is_positive = excess_cum.iloc[-1] >= 1
        line_color = _COLORS["success"] if is_positive else _COLORS["danger"]
        fill_r, fill_g, fill_b = (56, 161, 105) if is_positive else (229, 62, 62)

        fig2.add_trace(go.Scatter(
            x=excess_cum.index,
            y=excess_cum.values - 1,
            mode="lines",
            name="累计超额收益",
            line=dict(color=line_color, width=2),
            fill="tozeroy",
            fillcolor=f"rgba({fill_r},{fill_g},{fill_b},0.12)",
        ))
        fig2.add_hline(y=0, line_dash="dash", line_color="#718096", line_width=1)

        fig2.update_layout(
            xaxis_title="日期", yaxis_title="累计超额收益",
            height=350, showlegend=False,
            **_PLOTLY_THEME,
        )
        st.plotly_chart(fig2, use_container_width=True)

        daily_excess = excess_cum.pct_change().dropna()
        col1, col2, col3 = st.columns(3)
        with col1:
            total_excess = excess_cum.iloc[-1] - 1
            st.metric("累计超额收益", f"{total_excess:.2%}")
        with col2:
            st.metric("超额收益胜率", f"{(daily_excess > 0).sum() / len(daily_excess):.2%}" if len(daily_excess) > 0 else "—")
        with col3:
            max_excess_drawdown = _max_drawdown_from_nav(excess_cum)
            st.metric("超额收益最大回撤", f"{max_excess_drawdown:.2%}")

    # === 交易明细 ===
    if not trades_df.empty:
        with st.expander("📋 交易明细", expanded=False):
            display_df = trades_df.copy()
            display_df["direction"] = display_df["direction"].map(
                {"buy": "🟢 买入", "sell": "🔴 卖出"}
            )
            display_df["market"] = display_df["market"].map(
                {"SH": "沪市", "SZ": "深市", "": "—"}
            )
            display_df = display_df.rename(columns={
                "date": "日期", "direction": "方向", "price": "成交价",
                "quantity": "数量", "commission": "佣金",
                "transfer_fee": "过户费", "market": "市场",
            })
            if "日期" in display_df.columns:
                display_df["日期"] = display_df["日期"].dt.strftime("%Y-%m-%d")
            st.dataframe(display_df, use_container_width=True, hide_index=True)

    # === 策略详细说明 ===
    _render_strategy_doc(
        code=result.get("code", ""),
        start_date=result.get("start_date", ""),
        end_date=result.get("end_date", ""),
        initial_capital=result.get("initial_capital", 0),
        commission_rate=result.get("commission_rate", 0),
        transfer_fee_rate=result.get("transfer_fee_rate", 0),
        slippage_rate=result.get("slippage_rate", 0),
    )

    # === 回测区间信息 ===
    if result.get("start_date") or result.get("end_date"):
        st.caption(f"📅 回测区间: {result.get('start_date', '—')} ~ {result.get('end_date', '—')}")

    # === 风险提示 ===
    st.warning("⚠️ 过往回测表现不代表未来收益。股市有风险，投资需谨慎。")


def _render_strategy_doc(**kwargs):
    """渲染策略详细说明"""
    with st.expander("📖 策略详细说明", expanded=False):
        st.markdown(f"### {_STRATEGY_DOC['name']}")

        st.markdown("#### 策略逻辑")
        st.markdown(_STRATEGY_DOC["logic"])

        col1, col2 = st.columns(2)
        with col1:
            st.markdown("#### 入场条件")
            st.markdown(_STRATEGY_DOC["entry"])
        with col2:
            st.markdown("#### 出场条件")
            st.markdown(_STRATEGY_DOC["exit"])

        st.markdown("#### 参数设置")

        param_rows = ""
        for name, val in _STRATEGY_DOC["params"]:
            param_rows += f"| {name} | {val} |\n"

        # 追加本次回测的实际参数
        if kwargs.get("code"):
            param_rows += f"| 回测标的 | {kwargs['code']} |\n"
        if kwargs.get("start_date"):
            param_rows += f"| 起始日期 | {kwargs['start_date']} |\n"
        if kwargs.get("end_date"):
            param_rows += f"| 结束日期 | {kwargs['end_date']} |\n"
        if kwargs.get("initial_capital"):
            param_rows += f"| 初始资金 | ¥{kwargs['initial_capital']:,.0f} |\n"
        if kwargs.get("commission_rate") is not None and kwargs["commission_rate"] > 0:
            param_rows += f"| 佣金率 | {kwargs['commission_rate']:.4%} |\n"
        if kwargs.get("transfer_fee_rate") is not None and kwargs["transfer_fee_rate"] > 0:
            param_rows += f"| 过户费率 | {kwargs['transfer_fee_rate']:.4%} |\n"
        if kwargs.get("slippage_rate") is not None and kwargs["slippage_rate"] > 0:
            param_rows += f"| 滑点率 | {kwargs['slippage_rate']:.4%} |\n"

        st.markdown(f"| 参数 | 值 |\n|------|-----|\n{param_rows}")

        st.markdown("#### 风控规则")
        risk_rows = ""
        for name, val in _STRATEGY_DOC["risk_control"]:
            risk_rows += f"| {name} | {val} |\n"
        st.markdown(f"| 规则 | 说明 |\n|------|------|\n{risk_rows}")

        st.caption("💡 本策略为趋势跟踪型策略，在震荡行情中可能频繁交易产生滑点损耗。建议配合趋势强度指标（如ADX）过滤弱势行情。")


def _max_drawdown_from_nav(nav_series: pd.Series) -> float:
    """从净值序列计算最大回撤"""
    if nav_series.empty or len(nav_series) < 2:
        return 0.0
    cummax = nav_series.cummax()
    drawdown = (nav_series - cummax) / cummax
    return float(drawdown.min())
