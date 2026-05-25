"""AETF-Agent Streamlit 主入口

AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台
Editorial 杂志风格 · 优雅排版 · 清晰层次 · 数据优先
"""

import sys
import os
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st

# 页面配置
st.set_page_config(
    page_title="AETF-Agent | AI ETF 研究平台",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ============================================================
# Editorial 杂志风格 · 全局 CSS
# ============================================================
st.markdown("""
<style>
/* ===== 0. 字体 ===== */
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;500;600;700;900&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

/* ===== 1. 全局变量 ===== */
:root {
    --bg: #fafaf8;
    --bg-alt: #f5f3ef;
    --bg-card: #ffffff;
    --border: #e8e5df;
    --border-light: #f0ede8;
    --text-primary: #2d3142;
    --text-secondary: #555770;
    --text-muted: #8a8a9a;
    --text-caption: #a5a5b5;
    --accent: #c0392b;
    --accent-dark: #96281b;
    --accent-light: #e74c3c;
    --success: #27ae60;
    --success-dark: #1e8449;
    --warning: #d4a017;
    --danger: #c0392b;
    --info: #2c3e50;
    --serif: 'Noto Serif SC', 'Georgia', 'Times New Roman', serif;
    --sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    --mono: 'JetBrains Mono', 'Fira Code', monospace;
    --radius: 2px;
    --radius-sm: 2px;
    --shadow-subtle: 0 1px 3px rgba(0,0,0,0.04);
    --shadow-card: 0 1px 4px rgba(0,0,0,0.06);
}

/* ===== 2. 全局背景和文字 ===== */
.stApp,
section[data-testid="stAppViewContainer"],
section[data-testid="stAppViewContainer"] > div,
[data-testid="stSidebar"],
[data-testid="stSidebar"] > div,
[data-testid="stSidebarContent"],
.main .block-container,
.stMarkdown, .stText, .stCaption, .stHeader, .stSubheader, .stTitle,
[data-testid="stToolbar"],
[data-testid="stDecoration"],
header[data-testid="stHeader"] {
    background: var(--bg) !important;
    color: var(--text-primary) !important;
}

.stApp p, .stApp span:not(.stPlotlyChart *):not(svg *),
.stApp li, .stApp td, .stApp th,
.stApp label, .stApp a, .stApp strong, .stApp em, .stApp b,
.stApp h1, .stApp h2, .stApp h3, .stApp h4, .stApp h5, .stApp h6 {
    color: var(--text-primary) !important;
}

[data-testid="stSidebar"] * {
    color: var(--text-primary) !important;
}

header[data-testid="stHeader"] {
    background: var(--bg) !important;
    border-bottom: 1px solid var(--border) !important;
}
header[data-testid="stHeader"] * {
    color: var(--text-primary) !important;
}

/* ===== 3. Editorial 排版 ===== */
h1, h2, h3, h4, h5, h6 {
    font-family: var(--serif) !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.02em;
    line-height: 1.3;
}
h1 {
    font-weight: 900 !important;
    font-size: 2.2rem !important;
    border-bottom: 3px solid var(--text-primary);
    padding-bottom: 12px;
    margin-bottom: 24px !important;
}
h2 {
    font-weight: 700 !important;
    font-size: 1.5rem !important;
    margin-top: 2rem !important;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border);
}
h3 {
    font-weight: 600 !important;
    font-size: 1.15rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    font-family: var(--sans) !important;
    color: var(--text-secondary) !important;
}

/* ===== 4. Editorial 卡片 ===== */
.editorial-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 24px 28px;
    margin: 12px 0;
    transition: border-color 0.2s ease;
    position: relative;
}
.editorial-card:hover {
    border-color: var(--text-muted);
}
.editorial-card-accent {
    border-left: 4px solid var(--accent);
}

.editorial-highlight {
    background: var(--bg-alt);
    border-left: 4px solid var(--accent);
    padding: 20px 24px;
    margin: 16px 0;
    font-family: var(--serif);
    font-size: 1.05rem;
    line-height: 1.7;
    color: var(--text-secondary);
}

.editorial-quote {
    font-family: var(--serif);
    font-size: 1.3rem;
    font-style: italic;
    color: var(--text-secondary);
    border-left: 3px solid var(--accent);
    padding: 16px 24px;
    margin: 20px 0;
    line-height: 1.6;
}

.editorial-divider {
    border: none;
    border-top: 1px solid var(--border);
    margin: 32px 0;
}
.editorial-divider-thick {
    border: none;
    border-top: 3px solid var(--text-primary);
    margin: 32px 0;
}

/* ===== 5. Metric 卡片 ===== */
[data-testid="stMetricValue"] {
    font-family: var(--mono) !important;
    font-size: 1.8rem !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.02em;
}
[data-testid="stMetricLabel"] {
    font-family: var(--sans) !important;
    font-size: 0.7rem !important;
    color: var(--text-muted) !important;
    font-weight: 600 !important;
    letter-spacing: 0.12em;
    text-transform: uppercase;
}
[data-testid="stMetricDelta"] {
    font-family: var(--mono) !important;
    color: var(--text-primary) !important;
}
[data-testid="stMetricDelta"] > div {
    color: var(--text-primary) !important;
}

/* ===== 6. 评分徽章 ===== */
.score-badge {
    display: inline-block;
    padding: 3px 12px;
    border-radius: 2px;
    font-family: var(--mono);
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.05em;
}
.score-badge-high {
    background: rgba(39,174,96,0.1);
    color: var(--success-dark);
    border: 1px solid rgba(39,174,96,0.3);
}
.score-badge-mid {
    background: rgba(212,160,23,0.1);
    color: #8b6914;
    border: 1px solid rgba(212,160,23,0.3);
}
.score-badge-low {
    background: rgba(192,57,43,0.1);
    color: var(--danger);
    border: 1px solid rgba(192,57,43,0.3);
}

/* ===== 7. 数据表格 ===== */
.stDataFrame, [data-testid="stDataFrame"] {
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
    overflow: hidden;
}
.stDataFrame table {
    font-family: var(--sans) !important;
    font-size: 0.82rem !important;
}
.stDataFrame th {
    font-family: var(--sans) !important;
    font-weight: 600 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.06em !important;
    font-size: 0.7rem !important;
    color: var(--text-muted) !important;
    background: var(--bg-alt) !important;
    border-bottom: 2px solid var(--border) !important;
}
.stDataFrame td {
    font-family: var(--mono) !important;
    font-size: 0.8rem !important;
    border-bottom: 1px solid var(--border-light) !important;
}

/* ===== 8. 标签 ===== */
.tag {
    display: inline-block;
    padding: 2px 10px;
    border-radius: 2px;
    font-family: var(--sans);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin: 0 4px;
}
.tag-buy {
    background: rgba(39,174,96,0.1);
    color: var(--success-dark);
    border: 1px solid rgba(39,174,96,0.25);
}
.tag-sell {
    background: rgba(192,57,43,0.1);
    color: var(--danger);
    border: 1px solid rgba(192,57,43,0.25);
}
.tag-hold {
    background: rgba(74,74,90,0.08);
    color: var(--text-secondary);
    border: 1px solid rgba(74,74,90,0.2);
}
.tag-etf {
    background: rgba(44,62,80,0.08);
    color: var(--info);
    border: 1px solid rgba(44,62,80,0.2);
}

/* ===== 9. Sidebar ===== */
[data-testid="stSidebar"] {
    background: var(--bg-card) !important;
    border-right: 1px solid var(--border) !important;
}
[data-testid="stSidebarContent"] {
    background: var(--bg-card) !important;
}

/* ===== 10. 按钮 ===== */
.stButton > button {
    font-family: var(--sans) !important;
    font-weight: 600 !important;
    font-size: 0.8rem !important;
    letter-spacing: 0.04em;
    border-radius: var(--radius) !important;
    border: 1px solid var(--text-primary) !important;
    background: var(--text-primary) !important;
    color: var(--bg) !important;
    padding: 8px 24px !important;
    transition: all 0.2s ease !important;
}
.stButton > button:hover {
    background: var(--bg) !important;
    color: var(--text-primary) !important;
}
.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"] {
    background: transparent !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
}
.stButton > button[kind="secondary"]:hover,
.stButton > button[data-testid="stBaseButton-secondary"]:hover {
    border-color: var(--text-primary) !important;
}

/* ===== 11. 输入框 ===== */
.stTextInput > div > div > input {
    font-family: var(--mono) !important;
    font-size: 0.9rem !important;
    border-radius: var(--radius) !important;
    border: 1px solid var(--border) !important;
    background: var(--bg-card) !important;
}
.stTextInput > div > div > input:focus {
    border-color: var(--text-primary) !important;
    box-shadow: none !important;
}

/* ===== 12. Tabs ===== */
.stTabs [data-baseweb="tab-list"] {
    gap: 0;
    border-bottom: 2px solid var(--border);
}
.stTabs [data-baseweb="tab"] {
    font-family: var(--sans) !important;
    font-weight: 600 !important;
    font-size: 0.78rem !important;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted) !important;
    padding: 12px 20px !important;
    border-bottom: 2px solid transparent !important;
    margin-bottom: -2px;
}
.stTabs [aria-selected="true"] {
    color: var(--text-primary) !important;
    border-bottom-color: var(--text-primary) !important;
}

/* ===== 13. Expander ===== */
.streamlit-expanderHeader {
    font-family: var(--sans) !important;
    font-weight: 600 !important;
    font-size: 0.85rem !important;
    letter-spacing: 0.04em;
    color: var(--text-secondary) !important;
}
.streamlit-expander {
    border: 1px solid var(--border) !important;
    border-radius: var(--radius) !important;
}

/* ===== 14. 分割线 ===== */
hr {
    border: none !important;
    border-top: 1px solid var(--border) !important;
    margin: 24px 0 !important;
}

/* ===== 15. 侧边栏导航样式 ===== */
.stRadio > div {
    gap: 0;
}
.stRadio > div > label {
    padding: 8px 16px !important;
    border-radius: 0 !important;
    border-left: 3px solid transparent !important;
    font-family: var(--sans) !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    transition: all 0.15s ease;
}
.stRadio > div > label:hover {
    background: var(--bg-alt) !important;
    border-left-color: var(--border) !important;
}
.stRadio > div > label[data-checked="true"] {
    background: var(--bg-alt) !important;
    border-left-color: var(--accent) !important;
    font-weight: 600 !important;
}

/* ===== 16. 通用文字强制覆盖 ===== */
p, span, div:not(.stPlotlyChart *):not(svg *):not(.stButton *):not(.stDownloadButton *):not([data-baseweb]) label, li, strong, em, b, small {
    color: var(--text-primary);
}
code, pre {
    color: var(--text-secondary);
    background: var(--bg-alt);
}
a {
    color: var(--accent) !important;
    text-decoration: none;
    border-bottom: 1px solid rgba(192,57,43,0.3);
}
a:hover {
    color: var(--accent-dark) !important;
    border-bottom-color: var(--accent);
}
p {
    color: var(--text-primary) !important;
    font-family: var(--sans) !important;
    line-height: 1.7;
}

/* ===== 17. Tooltip ===== */
[data-baseweb="tooltip"] {
    font-family: var(--sans) !important;
    font-size: 0.78rem !important;
}

/* ===== 18. Selectbox / Dropdown ===== */
[data-baseweb="popover"] {
    background: var(--bg-card) !important;
    border: 1px solid var(--border) !important;
    color: var(--text-primary) !important;
}
[data-baseweb="popover"] * {
    color: var(--text-primary) !important;
}
[data-baseweb="popover"] li:hover {
    background: var(--bg-alt) !important;
}

/* ===== 19. Checkbox / Radio / MultiSelect ===== */
.stCheckbox label, .stCheckbox label p {
    color: var(--text-primary) !important;
}
.stRadio label p {
    color: var(--text-primary) !important;
}
.stMultiSelect label {
    color: var(--text-primary) !important;
}
[data-baseweb="tag"] {
    background: var(--bg-alt) !important;
    color: var(--text-primary) !important;
    border: 1px solid var(--border) !important;
    border-radius: 2px !important;
}

/* ===== 20. Number input ===== */
.stNumberInput > div > div > input {
    font-family: var(--mono) !important;
    border-radius: var(--radius) !important;
}

/* ===== 21. Date input ===== */
.stDateInput > div > div > input {
    font-family: var(--mono) !important;
    border-radius: var(--radius) !important;
}

/* ===== 22. Alert boxes ===== */
.stAlert {
    border-radius: var(--radius) !important;
    font-family: var(--sans) !important;
    font-size: 0.85rem !important;
}
.stSuccess {
    border-left: 4px solid var(--success) !important;
    background: rgba(39,174,96,0.06) !important;
}
.stWarning {
    border-left: 4px solid var(--warning) !important;
    background: rgba(212,160,23,0.06) !important;
}
.stError {
    border-left: 4px solid var(--danger) !important;
    background: rgba(192,57,43,0.06) !important;
}
.stInfo {
    border-left: 4px solid var(--info) !important;
    background: rgba(44,62,80,0.06) !important;
}

/* ===== 23. Footer ===== */
.app-footer {
    margin-top: 48px;
    padding: 24px 0;
    border-top: 3px solid var(--text-primary);
    text-align: center;
    font-family: var(--sans);
    font-size: 0.68rem;
    color: var(--text-caption);
    letter-spacing: 0.1em;
    text-transform: uppercase;
}

/* ===== 24. Editorial 数据标注 ===== */
.data-note {
    font-family: var(--sans);
    font-size: 0.72rem;
    color: var(--text-caption);
    font-style: italic;
    margin-top: 4px;
}
.data-source {
    font-family: var(--mono);
    font-size: 0.65rem;
    color: var(--text-caption);
    letter-spacing: 0.06em;
    text-transform: uppercase;
}

/* ===== 25. Editorial 指标卡片 ===== */
.metric-editorial {
    text-align: center;
    padding: 20px 16px;
    border-bottom: 1px solid var(--border-light);
}
.metric-editorial:last-child {
    border-bottom: none;
}
.metric-editorial-label {
    font-family: var(--sans);
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-caption);
    letter-spacing: 0.12em;
    text-transform: uppercase;
    margin-bottom: 6px;
}
.metric-editorial-value {
    font-family: var(--mono);
    font-size: 1.6rem;
    font-weight: 700;
    color: var(--text-primary);
    letter-spacing: -0.02em;
}
.metric-editorial-sub {
    font-family: var(--mono);
    font-size: 0.68rem;
    color: var(--text-muted);
    margin-top: 4px;
}

/* ===== 26. 不可用数据标注 ===== */
.data-unavailable {
    color: var(--text-caption) !important;
    font-style: italic;
}
.data-unavailable::after {
    content: " ⚠";
    font-style: normal;
    color: var(--warning);
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# 侧边栏导航
# ============================================================
with st.sidebar:
    st.markdown("""
    <div style="text-align:center;padding:20px 0 12px 0;border-bottom:3px solid var(--accent);">
        <div style="font-family:'Noto Serif SC',serif;font-size:1.8rem;font-weight:900;
            color:#1a1a2e;letter-spacing:-0.03em;line-height:1;">AETF</div>
        <div style="font-family:'Inter',sans-serif;font-size:0.55rem;font-weight:600;
            color:#8a8a9a;letter-spacing:0.2em;margin-top:4px;text-transform:uppercase;">Agent System</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    page = st.radio(
        "NAV",
        ["🔥 热门选股", "📊 评分汇总", "📉 图表可视化", "🔍 分析详情", "📈 回测报告", "📁 历史记录"],
        label_visibility="collapsed",
        key="nav_radio",
    )

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    st.markdown("<hr style='border:none;border-top:1px solid #e8e5df;margin:8px 0;'>", unsafe_allow_html=True)

    # 系统状态
    from app.config.settings import llm_config
    llm_provider = llm_config.provider
    has_key = bool(getattr(llm_config, f"{llm_provider}_api_key", None))
    llm_status = "Connected" if has_key else "Key Missing"
    llm_color = "#27ae60" if has_key else "#d4a017"

    st.markdown(f"""
    <div style="font-family:'Inter',sans-serif;font-size:0.68rem;
        color:#8a8a9a;line-height:2;letter-spacing:0.02em;">
        <div style="border-bottom:1px solid #f0ede8;padding:4px 0;">
            LLM <span style="color:{llm_color};font-weight:600;">{llm_provider.upper()}</span>
            <span style="color:{llm_color};">●</span> {llm_status}
        </div>
        <div style="border-bottom:1px solid #f0ede8;padding:4px 0;">
            DATA <span style="color:#1a1a2e;font-weight:500;">Sina + EastMoney</span>
        </div>
        <div style="padding:4px 0;">
            SCORE <span style="color:#1a1a2e;font-weight:500;">三层加权系统</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)

    st.markdown("""
    <div style="font-family:'Noto Serif SC',serif;font-size:0.72rem;
        color:#c0392b;font-style:italic;line-height:1.6;border-top:1px solid #e8e5df;
        padding-top:12px;">
        ⚠ 仅供参考，不构成投资建议
    </div>
    """, unsafe_allow_html=True)

# ============================================================
# 页面路由
# ============================================================
if page == "🔥 热门选股":
    from app.frontend.hot_stocks import render_hot_stocks
    render_hot_stocks()

elif page == "📊 评分汇总":
    from app.frontend.score_table import render_score_table
    results = st.session_state.get("scan_results", [])
    render_score_table(results)

elif page == "📉 图表可视化":
    from app.frontend.charts import render_charts_page
    render_charts_page()

elif page == "🔍 分析详情":
    from app.frontend.detail import render_stock_analysis
    render_stock_analysis()

elif page == "📈 回测报告":
    from app.frontend.backtest import render_backtest
    render_backtest()

elif page == "📁 历史记录":
    from app.frontend.inline_export import render_history_panel
    show_module = st.session_state.pop("show_history_module", None)
    render_history_panel(module=show_module)

# ============================================================
# 页脚
# ============================================================
st.markdown("""
<div class="app-footer">
    AETF-Agent v3.0 &nbsp;·&nbsp; Editorial Design &nbsp;·&nbsp; Multi-Agent AI &nbsp;·&nbsp; © 2026
</div>
""", unsafe_allow_html=True)