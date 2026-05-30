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
# Editorial 杂志风格 · 全局 CSS (优化版)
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
    --text-primary: #1a1a2e;
    --text-secondary: #4a4a5a;
    --text-muted: #8a8a9a;
    --text-caption: #a5a5b5;
    --accent: #c0392b;
    --accent-dark: #96281b;
    --accent-light: #e74c3c;
    --up: #c0392b;       /* A股: 红涨 */
    --up-bg: rgba(192,57,43,0.08);
    --down: #27ae60;     /* A股: 绿跌 */
    --down-bg: rgba(39,174,96,0.08);
    --neutral: #d4a017;
    --neutral-bg: rgba(212,160,23,0.08);
    --info: #2c3e50;
    --serif: 'Noto Serif SC', 'Georgia', 'Times New Roman', serif;
    --sans: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    --mono: 'JetBrains Mono', 'Fira Code', monospace;
    --radius: 4px;
    --radius-lg: 8px;
    --shadow-subtle: 0 1px 3px rgba(0,0,0,0.04);
    --shadow-card: 0 2px 8px rgba(0,0,0,0.06);
    --shadow-hover: 0 4px 16px rgba(0,0,0,0.1);
    --transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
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
    transition: var(--transition);
    position: relative;
    box-shadow: var(--shadow-subtle);
}
.editorial-card:hover {
    border-color: var(--text-muted);
    box-shadow: var(--shadow-card);
    transform: translateY(-1px);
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
    border-radius: 0 var(--radius) var(--radius) 0;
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
}
[data-testid="stMetricDelta"] > div {
    color: var(--text-primary) !important;
}

/* ===== 6. 评分徽章 ===== */
.score-badge {
    display: inline-block;
    padding: 4px 14px;
    border-radius: var(--radius);
    font-family: var(--mono);
    font-size: 0.75rem;
    font-weight: 600;
    letter-spacing: 0.05em;
    transition: var(--transition);
}
.score-badge:hover {
    transform: scale(1.05);
}
.score-badge-high {
    background: var(--down-bg);
    color: var(--down);
    border: 1px solid rgba(39,174,96,0.3);
}
.score-badge-mid {
    background: var(--neutral-bg);
    color: #8b6914;
    border: 1px solid rgba(212,160,23,0.3);
}
.score-badge-low {
    background: var(--up-bg);
    color: var(--up);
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
    padding: 3px 12px;
    border-radius: var(--radius);
    font-family: var(--sans);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 0.08em;
    text-transform: uppercase;
    margin: 0 4px;
    transition: var(--transition);
}
.tag:hover {
    transform: translateY(-1px);
}
.tag-buy {
    background: var(--up-bg);
    color: var(--up);
    border: 1px solid rgba(192,57,43,0.25);
}
.tag-sell {
    background: var(--down-bg);
    color: var(--down);
    border: 1px solid rgba(39,174,96,0.25);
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
    padding: 10px 28px !important;
    transition: var(--transition) !important;
    box-shadow: var(--shadow-subtle) !important;
}
.stButton > button:hover {
    background: var(--accent) !important;
    border-color: var(--accent) !important;
    box-shadow: var(--shadow-card) !important;
    transform: translateY(-1px) !important;
}
.stButton > button:active {
    transform: translateY(0) !important;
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
    background: var(--bg-alt) !important;
}

/* ===== 11. 输入框 ===== */
.stTextInput > div > div > input {
    font-family: var(--mono) !important;
    font-size: 0.9rem !important;
    border-radius: var(--radius) !important;
    border: 1px solid var(--border) !important;
    background: var(--bg-card) !important;
    transition: var(--transition) !important;
}
.stTextInput > div > div > input:focus {
    border-color: var(--accent) !important;
    box-shadow: 0 0 0 2px rgba(192,57,43,0.1) !important;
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
    transition: var(--transition) !important;
}
.stTabs [data-baseweb="tab"]:hover {
    color: var(--text-secondary) !important;
    background: var(--bg-alt) !important;
}
.stTabs [aria-selected="true"] {
    color: var(--accent) !important;
    border-bottom-color: var(--accent) !important;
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
    padding: 10px 16px !important;
    border-radius: 0 !important;
    border-left: 3px solid transparent !important;
    font-family: var(--sans) !important;
    font-size: 0.82rem !important;
    font-weight: 500 !important;
    transition: var(--transition);
}
.stRadio > div > label:hover {
    background: var(--bg-alt) !important;
    border-left-color: var(--border) !important;
}
.stRadio > div > label[data-checked="true"] {
    background: linear-gradient(90deg, rgba(192,57,43,0.05) 0%, transparent 100%) !important;
    border-left-color: var(--accent) !important;
    font-weight: 600 !important;
    color: var(--accent) !important;
}

/* ===== 16. 通用文字强制覆盖 ===== */
p, span, div:not(.stPlotlyChart *):not(svg *):not(.stButton *):not(.stDownloadButton *):not([data-baseweb]) label, li, strong, em, b, small {
    color: var(--text-primary);
}
code, pre {
    color: var(--text-secondary);
    background: var(--bg-alt);
    border-radius: var(--radius);
}
a {
    color: var(--accent) !important;
    text-decoration: none;
    border-bottom: 1px solid rgba(192,57,43,0.3);
    transition: var(--transition);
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
    border-radius: var(--radius) !important;
    box-shadow: var(--shadow-card) !important;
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
    border-radius: var(--radius) !important;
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
    border-left: 4px solid var(--down) !important;
    background: var(--down-bg) !important;
}
.stWarning {
    border-left: 4px solid var(--neutral) !important;
    background: var(--neutral-bg) !important;
}
.stError {
    border-left: 4px solid var(--up) !important;
    background: var(--up-bg) !important;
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
    transition: var(--transition);
}
.metric-editorial:hover {
    background: var(--bg-alt);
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
    color: var(--neutral);
}

/* ===== 27. 涨跌颜色 (A股习惯: 红涨绿跌) ===== */
.val-up {
    color: var(--up) !important;
    font-weight: 600;
}
.val-down {
    color: var(--down) !important;
    font-weight: 600;
}
.val-neutral {
    color: var(--text-muted) !important;
}

/* ===== 28. 加载动画 ===== */
@keyframes fadeIn {
    from { opacity: 0; transform: translateY(8px); }
    to { opacity: 1; transform: translateY(0); }
}
.fade-in {
    animation: fadeIn 0.3s ease-out;
}

@keyframes pulse {
    0%, 100% { opacity: 1; }
    50% { opacity: 0.5; }
}
.loading-pulse {
    animation: pulse 1.5s ease-in-out infinite;
}

/* ===== 29. 状态指示器 ===== */
.status-dot {
    display: inline-block;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    margin-right: 6px;
}
.status-dot-online {
    background: var(--down);
    box-shadow: 0 0 6px rgba(39,174,96,0.4);
}
.status-dot-warning {
    background: var(--neutral);
    box-shadow: 0 0 6px rgba(212,160,23,0.4);
}
.status-dot-offline {
    background: var(--up);
    box-shadow: 0 0 6px rgba(192,57,43,0.4);
}

/* ===== 30. 数据卡片增强 ===== */
.data-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: var(--radius-lg);
    padding: 20px;
    margin: 8px 0;
    box-shadow: var(--shadow-subtle);
    transition: var(--transition);
}
.data-card:hover {
    box-shadow: var(--shadow-card);
    border-color: var(--text-muted);
}
.data-card-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 12px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border-light);
}
.data-card-title {
    font-family: var(--sans);
    font-size: 0.75rem;
    font-weight: 600;
    color: var(--text-muted);
    letter-spacing: 0.08em;
    text-transform: uppercase;
}
.data-card-value {
    font-family: var(--mono);
    font-size: 1.4rem;
    font-weight: 700;
    color: var(--text-primary);
}
</style>
""", unsafe_allow_html=True)

# ============================================================
# 侧边栏导航
# ============================================================
with st.sidebar:
    st.markdown("""
    <div style="text-align:center;padding:24px 0 16px 0;border-bottom:3px solid var(--accent);">
        <div style="font-family:'Noto Serif SC',serif;font-size:2rem;font-weight:900;
            color:var(--text-primary);letter-spacing:-0.04em;line-height:1;
            text-shadow:0 2px 4px rgba(0,0,0,0.05);">AETF</div>
        <div style="font-family:'Inter',sans-serif;font-size:0.55rem;font-weight:600;
            color:var(--text-muted);letter-spacing:0.25em;margin-top:6px;text-transform:uppercase;">
            AI ETF Research Platform</div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)

    # 导航标题
    st.markdown("""
    <div style="font-family:'Inter',sans-serif;font-size:0.6rem;font-weight:600;
        color:var(--text-caption);letter-spacing:0.15em;text-transform:uppercase;
        padding:0 16px 8px 16px;">功能导航</div>
    """, unsafe_allow_html=True)

    page = st.radio(
        "NAV",
        ["🔥 热门选股", "📊 评分汇总", "📉 图表可视化", "🔍 分析详情", "📈 回测报告", "📁 历史记录"],
        label_visibility="collapsed",
        key="nav_radio",
    )

    st.markdown("<div style='height:20px'></div>", unsafe_allow_html=True)
    st.markdown("<hr style='border:none;border-top:1px solid var(--border);margin:8px 0;'>", unsafe_allow_html=True)

    # 系统状态
    st.markdown("""
    <div style="font-family:'Inter',sans-serif;font-size:0.6rem;font-weight:600;
        color:var(--text-caption);letter-spacing:0.15em;text-transform:uppercase;
        padding:0 16px 8px 16px;">系统状态</div>
    """, unsafe_allow_html=True)

    from app.config.settings import llm_config
    llm_provider = llm_config.provider
    has_key = bool(getattr(llm_config, f"{llm_provider}_api_key", None))
    llm_status = "已连接" if has_key else "未配置"
    llm_dot = "status-dot-online" if has_key else "status-dot-warning"

    st.markdown(f"""
    <div style="font-family:'Inter',sans-serif;font-size:0.72rem;
        color:var(--text-secondary);line-height:2.2;letter-spacing:0.02em;
        padding:0 16px;">
        <div style="display:flex;align-items:center;padding:4px 0;">
            <span class="status-dot {llm_dot}"></span>
            LLM <span style="font-weight:600;margin-left:4px;">{llm_provider.upper()}</span>
        </div>
        <div style="display:flex;align-items:center;padding:4px 0;">
            <span class="status-dot status-dot-online"></span>
            DATA <span style="font-weight:500;margin-left:4px;">多源降级</span>
        </div>
        <div style="display:flex;align-items:center;padding:4px 0;">
            <span class="status-dot status-dot-online"></span>
            SCORE <span style="font-weight:500;margin-left:4px;">70+20+10</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<div style='height:24px'></div>", unsafe_allow_html=True)

    st.markdown("""
    <div style="font-family:'Noto Serif SC',serif;font-size:0.72rem;
        color:var(--accent);font-style:italic;line-height:1.6;
        border-top:1px solid var(--border);padding-top:12px;margin:0 8px;">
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
    <div style="margin-bottom:8px;">
        <span style="font-family:'Noto Serif SC',serif;font-weight:700;font-size:0.8rem;
            color:var(--text-primary);letter-spacing:-0.02em;">AETF</span>
        <span style="color:var(--text-caption);margin:0 8px;">·</span>
        <span>AI ETF Research Platform</span>
    </div>
    <div>
        Multi-Agent Analysis &nbsp;·&nbsp; Quantitative Scoring &nbsp;·&nbsp; Backtesting Engine
    </div>
    <div style="margin-top:8px;color:var(--text-caption);">
        © 2026 AETF-Agent &nbsp;·&nbsp; 仅供参考，不构成投资建议
    </div>
</div>
""", unsafe_allow_html=True)