"""图表可视化 · Editorial 杂志风格

因子雷达图 · 行业分布 · 评分排名 · 回测净值
"""

import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import plotly.graph_objects as go
import pandas as pd

_COLORS = {
    "primary": "#2d3142", "success": "#27ae60", "warning": "#d4a017",
    "danger": "#c0392b", "info": "#3464b4", "neutral": "#8a8a9a",
}

_INDUSTRY_COLOR = {
    "电子科技": "#3464b4", "金融": "#d4a017", "消费": "#8e44ad",
    "医药": "#27ae60", "新能源": "#e74c3c", "周期": "#9b59b6",
    "军工": "#3498db", "制造": "#e67e22",
}

_PLOTLY_THEME = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Inter, sans-serif", color="#4a4a5a", size=12),
)


def _hex_to_rgba(hex_color: str, alpha: float = 0.5) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"


def render_factor_radar(factors: dict, title: str = "因子雷达图"):
    categories = list(factors.keys())
    values = list(factors.values())
    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=values, theta=categories, fill="toself", name="因子评分",
        line_color="#1a1a2e", fillcolor="rgba(26,26,46,0.08)", line=dict(width=2),
    ))
    fig.update_layout(
        polar=dict(
            radialaxis=dict(visible=True, range=[0, 1], gridcolor="rgba(26,26,46,0.1)", linecolor="rgba(26,26,46,0.2)"),
            angularaxis=dict(gridcolor="rgba(26,26,46,0.1)", linecolor="rgba(26,26,46,0.2)", tickfont=dict(color="#8a8a9a")),
        ),
        title=dict(text=title, font=dict(family="Noto Serif SC", color="#1a1a2e", size=16)),
        height=400, **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_industry_distribution(etf_states: list[dict]):
    if not etf_states:
        return
    industry_count = {}
    for state in etf_states:
        ind = state.get("basic_info", {}).get("industry", "未知")
        industry_count[ind] = industry_count.get(ind, 0) + 1

    labels = list(industry_count.keys())
    values = list(industry_count.values())
    colors = [_INDUSTRY_COLOR.get(l, "#8a8a9a") for l in labels]

    fig = go.Figure(data=[go.Pie(
        labels=labels, values=values, hole=0.6,
        marker_colors=colors, textinfo="label+percent",
        textfont=dict(family="Inter", size=11, color="#4a4a5a"),
        marker=dict(line=dict(color="#fafaf8", width=2)),
        hovertemplate="%{label}: %{value} 只ETF (%{percent})<extra></extra>",
    )])
    fig.update_layout(
        title=dict(text="行业分布", font=dict(family="Noto Serif SC", color="#1a1a2e", size=16)),
        height=440, showlegend=True,
        legend=dict(orientation="h", yanchor="bottom", y=-0.15, font=dict(family="Inter", color="#8a8a9a", size=10)),
        **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_score_bar(etf_states: list[dict], top_n: int = 20):
    if not etf_states:
        return
    rows = []
    for state in etf_states:
        bi = state.get("basic_info", {})
        sc = state.get("score", {})
        rows.append({"name": bi.get("name", ""), "industry": bi.get("industry", ""), "score": sc.get("final_score", 0) or 0})

    df = pd.DataFrame(rows).sort_values("score", ascending=True).tail(top_n)
    colors = [_INDUSTRY_COLOR.get(ind, "#8a8a9a") for ind in df["industry"]]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        x=df["score"], y=df["name"], orientation="h",
        marker_color=colors,
        marker_line=dict(color=[_hex_to_rgba(c, 0.4) for c in colors], width=1),
        text=[f"{s:.2f}" for s in df["score"]], textposition="outside",
        textfont=dict(family="JetBrains Mono", color="#4a4a5a", size=10),
    ))
    fig.update_layout(
        title=dict(text=f"评分 TOP {top_n}", font=dict(family="Noto Serif SC", color="#1a1a2e", size=16)),
        xaxis=dict(range=[0, 5.5], title="综合评分"),
        height=max(420, len(df) * 28), showlegend=False, **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_agent_signals(etf_state: dict):
    asig = etf_state.get("agent_signals", {})
    if not asig:
        return
    st.markdown('<h3 style="font-family:Inter,sans-serif;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #1a1a2e;padding-bottom:6px;">Agent 信号矩阵</h3>', unsafe_allow_html=True)
    agents = [("buffett", "巴菲特", "价值投资核心", 0.25), ("munger", "芒格", "逆向思维检验", 0.20), ("graham", "格雷厄姆", "安全边际分析", 0.15), ("lynch", "林奇", "成长投资分析", 0.10)]
    cols = st.columns(4)
    for i, (key, name, desc, weight) in enumerate(agents):
        sig = asig.get(key, {})
        if isinstance(sig, dict):
            signal = sig.get("signal", "N/A")
            confidence = sig.get("confidence", 0)
            reasoning = sig.get("reasoning", "")
            sig_map = {"buy": ("买入", "#27ae60"), "sell": ("卖出", "#c0392b")}
            sig_text, sig_color = sig_map.get(signal, ("持有", "#8a8a9a"))
            with cols[i]:
                st.markdown(f"""<div style="border:1px solid #e8e5df;padding:12px;text-align:center;border-radius:2px;">
                    <div style="font-family:Noto Serif SC,serif;font-weight:700;color:#1a1a2e;">{name}</div>
                    <div style="font-family:Inter;font-size:0.65rem;color:#8a8a9a;">{desc} ({weight:.0%})</div>
                    <div style="font-family:JetBrains Mono;font-size:1.2rem;font-weight:700;color:{sig_color};margin:6px 0;">{sig_text}</div>
                    <div style="font-family:Inter;font-size:0.68rem;color:#8a8a9a;">置信度 {confidence:.0%}</div>
                    <div style="font-family:Inter;font-size:0.7rem;color:#4a4a5a;margin-top:6px;line-height:1.4;">{reasoning[:80]}</div>
                </div>""", unsafe_allow_html=True)


def render_backtest_chart(portfolio_values):
    if portfolio_values is None or portfolio_values.empty:
        return
    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=portfolio_values.index, y=portfolio_values["portfolio_value"],
        mode="lines", name="组合净值",
        line=dict(color="#1a1a2e", width=2),
        fill="tozeroy", fillcolor="rgba(26,26,46,0.04)",
    ))
    fig.update_layout(
        title=dict(text="回测净值曲线", font=dict(family="Noto Serif SC", color="#1a1a2e", size=16)),
        xaxis_title="日期", yaxis_title="净值", height=400, **_PLOTLY_THEME,
    )
    st.plotly_chart(fig, use_container_width=True)


def render_charts_page():
    """图表可视化页面 - 汇总展示各类图表"""
    st.markdown("""
    <h1 style="font-family:'Noto Serif SC',serif;font-weight:900;font-size:2.2rem;
        border-bottom:3px solid #1a1a2e;padding-bottom:12px;margin-bottom:8px;">
        图表可视化
    </h1>
    <p style="font-family:'Inter',sans-serif;font-size:0.82rem;color:#8a8a9a;margin-bottom:24px;">
        因子雷达图 · 行业分布 · 评分排名 · 收益曲线
    </p>
    """, unsafe_allow_html=True)

    # 从session_state获取数据
    hot_results = st.session_state.get("hs_result", {})
    results = hot_results.get("results", []) if hot_results else []
    scan_results = st.session_state.get("scan_results", [])

    if not results and not scan_results:
        st.info("暂无可视化数据。请先执行热门选股或ETF扫描。")
        return

    if results:
        st.subheader("热门选股结果可视化")
        import plotly.graph_objects as go

        # 评分分布
        scores = [r.get("score", 0) for r in results]
        fig = go.Figure(data=[go.Histogram(
            x=scores, nbinsx=15,
            marker_color="#2d3142", opacity=0.75,
        )])
        fig.update_layout(
            title="个股评分分布", xaxis_title="评分", yaxis_title="个股数",
            height=380, showlegend=False,
            paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
            font=dict(family="Inter", color="#4a4a5a", size=11),
        )
        st.plotly_chart(fig, use_container_width=True)

        # 行业分布
        ind_count = {}
        for r in results:
            ind = r.get("industry") or "未分类"
            ind_count[ind] = ind_count.get(ind, 0) + 1
        if ind_count:
            colors_map = {
                "电子科技": "#3464b4", "医药医疗": "#27ae60", "高端制造": "#8e44ad",
                "消费领域": "#d4a017", "能源板块": "#e74c3c", "周期板块": "#9b59b6",
                "金融板块": "#3498db", "军工领域": "#e67e22"
            }
            fig2 = go.Figure(data=[go.Pie(
                labels=list(ind_count.keys()), values=list(ind_count.values()),
                hole=0.55, marker_colors=[colors_map.get(l, "#8a8a9a") for l in ind_count.keys()],
                textinfo="label+percent",
            )])
            fig2.update_layout(title="行业分布", height=400,
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2, use_container_width=True)

    if scan_results:
        st.subheader("ETF扫描结果")
        from app.frontend.charts import render_score_bar
        render_score_bar(scan_results, top_n=20)