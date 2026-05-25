"""评分汇总表 · Neumorphism 新拟态风格

柔和阴影卡片 · 优雅评分条 · 精致数据面板
"""

import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# 配色
_COLORS = {
    "primary": "#2d3142", "success": "#27ae60", "warning": "#d4a017",
    "danger": "#c0392b", "info": "#2c3e50", "neutral": "#8a8a9a",
}

_INDUSTRY_COLOR = {
    "电子科技": "#2c3e50", "金融": "#d4a017", "消费": "#8e44ad",
    "医药": "#27ae60", "新能源": "#e74c3c", "周期": "#9b59b6",
    "军工": "#3498db", "制造": "#e67e22",
}

# Plotly 主题
_PLOTLY_THEME = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#4a5568", size=12),
)


def _calc_sentiment_for_score(stock: dict) -> str:
    """从热门选股结果推断情绪"""
    from app.frontend.hot_stocks import _calculate_sentiment
    return _calculate_sentiment(stock)


def _hex_to_rgba(hex_color: str, alpha: float = 0.5) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def _neu_metric_html(label: str, value: str, sub: str = "", color: str = "#4f6ef7") -> str:
    return f"""
    <div class="neu-metric">
        <div class="neu-metric-label">{label}</div>
        <div class="neu-metric-value" style="color:{color};">{value}</div>
        {f'<div class="neu-metric-sub">{sub}</div>' if sub else ''}
    </div>
    """


def render_score_table(etf_states: list[dict]):
    """渲染评分汇总"""
    st.subheader("📊 评分汇总")
    st.caption("三层加权评分系统 · 量化因子(70%) + Agent意见(20%) + 情绪微调(10%)")

    if not etf_states:
        # 尝试从热门选股结果中获取评分数据
        hot_results = st.session_state.get("hot_results")
        if not hot_results:
            hs = st.session_state.get("hs_result")
            if hs and hs.get("results"):
                hot_results = {"stocks": hs["results"]}
        if hot_results and hot_results.get("stocks"):
            st.info("📊 显示热门选股结果中的评分数据")
            _render_hot_scores(hot_results["stocks"])
            _add_score_export(hot_results)
            return
        st.info("暂无评分数据，请先执行热门选股")
        return

    _render_score_overview(etf_states)
    st.markdown("---")
    _render_score_dataframe(etf_states)
    st.markdown("---")

    col1, col2 = st.columns(2)
    with col1:
        _render_score_distribution(etf_states)
    with col2:
        _render_industry_avg_scores(etf_states)

    # 内联导出
    _add_score_export({"etf_states": etf_states})


def _render_hot_scores(stocks: list[dict]):
    """渲染热门选股的评分数据"""
    import plotly.graph_objects as go

    if not stocks:
        return

    # 评分统计
    scores = [s.get("score", s.get("agent_score", 0)) for s in stocks]
    sentiments = [s.get("sentiment", _calc_sentiment_for_score(s)) for s in stocks]

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        avg_score = sum(scores) / len(scores) if scores else 0
        st.metric("平均评分", f"{avg_score:.0f}")
    with col2:
        bull = sentiments.count("看多")
        st.metric("看多个股", f"{bull}", f"{bull/len(stocks)*100:.0f}%")
    with col3:
        bear = sentiments.count("看空")
        st.metric("看空个股", f"{bear}")
    with col4:
        top = max(scores) if scores else 0
        top_name = ""
        for s in stocks:
            if (s.get("score", s.get("agent_score", 0))) == top:
                top_name = s.get("stock_name", "")[:8]
                break
        st.metric("最高评分", f"{top:.0f}", top_name)

    # 评分分布图
    fig = go.Figure(data=[go.Histogram(
        x=scores, nbinsx=15,
        marker_color="#2d3142", opacity=0.75,
    )])
    fig.update_layout(
        title="Agent 评分分布",
        xaxis_title="评分", yaxis_title="个股数",
        height=350, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#4a5568"),
    )
    st.plotly_chart(fig, use_container_width=True)

    # Top-20 评分表格
    sorted_stocks = sorted(stocks, key=lambda x: x.get("score", x.get("agent_score", 0)), reverse=True)[:20]
    rows = []
    for s in sorted_stocks:
        rows.append({
            "代码": s.get("stock_code", ""),
            "名称": s.get("stock_name", ""),
            "评分": s.get("score", s.get("agent_score", 0)),
            "情绪": s.get("sentiment", "中性"),
            "出现次数": s.get("freq", 0),
            "当日涨跌%": s.get("change_pct"),
            "7日收益%": s.get("return_7d"),
            "主力净流入": s.get("main_net_inflow"),
        })
    df = pd.DataFrame(rows)
    if not df.empty:
        st.dataframe(
            df, use_container_width=True, hide_index=True,
            column_config={
                "Agent评分": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%.0f"),
            },
        )


def _add_score_export(data: dict):
    """添加评分模块的内联导出"""
    from app.frontend.inline_export import render_inline_export_buttons
    from core.export.report_generator import HTMLReportGenerator

# Color coding
_T0_KW = ["债券", "债", "货基", "货币", "添益", "理财", "黄金", "恒生", "港股通", "跨境", "H股", "恒指", "纳指", "标普", "日经", "德国", "短债", "国债", "地债", "政金"]
_ST_KW = ["ST", "*ST", "S*ST", "SST"]
def _row_bg(code, name):
    c2s = str(code).strip(); n2u = str(name).upper()
    if any(k in n2u for k in _ST_KW): return "background:rgba(192,57,43,0.08);"
    if c2s.startswith("688"): return "background:rgba(39,174,96,0.08);"
    if len(c2s) == 5: return "background:rgba(212,160,23,0.08);"
    if any(k in name for k in _T0_KW): return "background:rgba(44,62,80,0.08);"
    return ""

    gen = HTMLReportGenerator(title="AETF-Agent 评分汇总报告")
    gen.add_section(
        "评分汇总",
        HTMLReportGenerator.build_score_section(data.get("etf_states", []))
    )

    render_inline_export_buttons(
        module="score_table",
        data=data,
        html_generator=gen,
        key_prefix="score",
    )


def _render_score_overview(etf_states):
    """评分概览"""
    scores = [s.get("score", {}).get("final_score", 0) or 0 for s in etf_states]

    col1, col2, col3, col4, col5 = st.columns(5)

    avg = sum(scores) / len(scores) if scores else 0
    with col1:
        st.metric("平均评分", f"{avg:.2f}")

    buy_count = sum(1 for s in scores if s >= 4.0)
    with col2:
        st.metric("买入信号", f"{buy_count}", f"{buy_count/len(scores)*100:.0f}%" if scores else "")

    hold_count = sum(1 for s in scores if 2.0 <= s < 4.0)
    with col3:
        st.metric("持有信号", f"{hold_count}")

    sell_count = sum(1 for s in scores if s < 2.0)
    with col4:
        st.metric("卖出信号", f"{sell_count}")

    top_score = max(scores) if scores else 0
    top_etf = ""
    for s in etf_states:
        sc = s.get("score", {}).get("final_score", 0) or 0
        if sc == top_score:
            top_etf = s.get("basic_info", {}).get("name", "")
            break
    with col5:
        st.metric("最高评分", f"{top_score:.2f}", top_etf[:12])


def _render_score_dataframe(etf_states):
    """评分汇总数据表"""
    rows = []
    for state in etf_states:
        bi = state.get("basic_info", {})
        sc = state.get("score", {})

        rows.append({
            "代码": bi.get("code", ""),
            "名称": bi.get("name", ""),
            "行业": bi.get("industry", ""),
            "量化(70%)": sc.get("quant_factor_score"),
            "Agent(20%)": sc.get("agent_opinion_score"),
            "情绪(10%)": sc.get("sentiment_adjust"),
            "综合评分": sc.get("final_score"),
            "信号": {"buy": "🟢 买入", "sell": "🔴 卖出"}.get(sc.get("recommendation", "hold"), "🟡 持有"),
        })

    df = pd.DataFrame(rows)
    if df.empty:
        return

    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True,
        column_config={
            "综合评分": st.column_config.ProgressColumn(min_value=1, max_value=5, format="%.2f"),
            "量化(70%)": st.column_config.ProgressColumn(min_value=1, max_value=5, format="%.2f"),
            "Agent(20%)": st.column_config.ProgressColumn(min_value=1, max_value=5, format="%.2f"),
            "情绪(10%)": st.column_config.ProgressColumn(min_value=1, max_value=5, format="%.2f"),
        },
    )


def _render_score_distribution(etf_states):
    """评分分布直方图"""
    scores = [s.get("score", {}).get("final_score", 0) or 0 for s in etf_states]
    if not scores:
        return

    fig = go.Figure()
    fig.add_trace(go.Histogram(
        x=scores,
        nbinsx=20,
        marker_color="#2d3142",
        opacity=0.75,
        marker_line=dict(color="#fafaf8", width=1),
        hovertemplate="评分: %{x:.1f}<br>数量: %{y}<extra></extra>",
    ))
    fig.update_layout(
        title=dict(text="评分分布", font=dict(family="Inter", color="#2d3748", size=14)),
        xaxis_title="评分", yaxis_title="ETF 数量",
        height=380, showlegend=False,
        **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_industry_avg_scores(etf_states):
    """行业平均评分柱状图"""
    industry_scores = {}
    for s in etf_states:
        ind = s.get("basic_info", {}).get("industry", "")
        score = s.get("score", {}).get("final_score", 0) or 0
        if ind:
            industry_scores.setdefault(ind, []).append(score)

    if not industry_scores:
        return

    industries = list(industry_scores.keys())
    avgs = [sum(v) / len(v) for v in industry_scores.values()]
    counts = [len(v) for v in industry_scores.values()]
    colors = [_INDUSTRY_COLOR.get(ind, "#718096") for ind in industries]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=industries, y=avgs,
        marker_color=colors,
        marker_line=dict(color=[_hex_to_rgba(c, 0.4) for c in colors], width=1),
        text=[f"{a:.2f} ({c}只)" for a, c in zip(avgs, counts)],
        textposition="outside",
        textfont=dict(family="JetBrains Mono", color="#4a5568", size=10),
    ))
    fig.update_layout(
        title=dict(text="行业平均评分", font=dict(family="Inter", color="#2d3748", size=14)),
        yaxis=dict(range=[0, 5.5], title="平均评分"),
        height=380, showlegend=False,
        **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)
