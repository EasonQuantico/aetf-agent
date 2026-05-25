"""分析详情页 · Editorial 杂志风格

LLM 深度分析增强 · 可解释性表达 · 原始数据对比
"""

import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import plotly.graph_objects as go
from loguru import logger

_COLORS = {
    "primary": "#2d3142", "success": "#27ae60", "warning": "#d4a017",
    "danger": "#c0392b", "info": "#2c3e50", "neutral": "#8a8a9a",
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


def _run_async(coro):
    import asyncio
    import concurrent.futures
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if loop and loop.is_running():
        with concurrent.futures.ThreadPoolExecutor() as pool:
            future = pool.submit(asyncio.run, coro)
            return future.result(timeout=60)
    else:
        return asyncio.run(coro)


def render_stock_analysis():
    st.markdown("""
    <h1 style="font-family:'Noto Serif SC',serif;font-weight:900;font-size:2.2rem;
        border-bottom:3px solid #2d3142;padding-bottom:12px;margin-bottom:8px;">
        个股深度分析
    </h1>
    <p style="font-family:'Inter',sans-serif;font-size:0.82rem;color:#8a8a9a;
        margin-bottom:24px;letter-spacing:0.02em;">
        输入股票代码或名称，进行独立的深度分析 · 支持 A 股、港股、ETF · 缺失数据以 "—" 标注
    </p>
    """, unsafe_allow_html=True)

    col1, col2 = st.columns([3, 1])
    with col1:
        stock_input = st.text_input(
            "输入股票代码或名称",
            placeholder="例如: 600036(招商银行)、688981(中芯国际)、01810(小米港股)、510300(沪深300ETF)",
            key="stock_analysis_input",
        )
    with col2:
        st.markdown("<div style='height:26px'></div>", unsafe_allow_html=True)
        analyze_btn = st.button("▶ 开始分析", type="primary", use_container_width=True)

    if analyze_btn and stock_input:
        _perform_analysis(stock_input)


def _perform_analysis(stock_input: str):
    with st.spinner(f"正在获取 {stock_input} 的数据..."):
        try:
            from core.data.astock.provider import get_data_provider, _clean_code
            from core.data.preprocess.transformer import get_preprocessor
            from core.scoring.quick_scorer import get_quick_scorer

            provider = get_data_provider()
            preprocessor = get_preprocessor()

            raw_code = stock_input.strip()
            clean_input = _clean_code(raw_code)

            quote = provider.get_stock_quote(stock_input)
            is_etf = False
            is_hk = False

            if not quote:
                try:
                    etf_df = provider.get_etf_spot()
                    if etf_df is not None and not etf_df.empty:
                        matched = etf_df[etf_df["code"] == clean_input]
                        if matched.empty and stock_input:
                            name_mask = etf_df["name"].str.contains(stock_input, na=False)
                            matched = etf_df[name_mask]
                        if not matched.empty:
                            r = matched.iloc[0]
                            quote = {
                                "code": r.get("code", ""),
                                "name": r.get("name", ""),
                                "current_price": r.get("current_price"),
                                "change_pct": r.get("change_pct"),
                                "change_amt": r.get("change_amt"),
                                "volume": r.get("volume"),
                                "amount": r.get("amount"),
                                "high": r.get("high"),
                                "low": r.get("low"),
                                "open": r.get("open"),
                                "close": r.get("close"),
                                "turn_over_rate": r.get("turn_over_rate"),
                                "volume_ratio": r.get("volume_ratio"),
                            }
                            is_etf = True
                except Exception:
                    pass

            if not quote:
                st.error(f"未找到 {stock_input} 的数据，请检查代码或名称是否正确")
                return

            code = quote.get("code", "")
            name = quote.get("name", "")
            is_hk = len(code.strip()) == 5

            state = preprocessor.build_etf_state_from_spot(code, name, quote)
            state = preprocessor.enrich_etf_state(state)

            scorer = get_quick_scorer()
            state = scorer.score(state)

            _render_detail_page(state, quote, is_etf, is_hk)

        except Exception as e:
            logger.error(f"分析 {stock_input} 失败: {e}")
            st.error(f"分析失败: {str(e)}")


def _render_detail_page(state, quote, is_etf, is_hk):
    bi = state.basic_info
    md = state.market_data
    val = state.valuation_data
    tech = state.technical_indicators
    risk = state.risk_metrics
    cf = state.capital_flow
    score = state.score
    news = state.news_data
    errors = state.errors

    stock_type = "ETF" if is_etf else ("港股" if is_hk else "A股")
    st.markdown(f"""
    <div style="border-bottom:3px solid #2d3142;padding-bottom:16px;margin-bottom:24px;">
        <div style="display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;">
            <h1 style="font-family:'Noto Serif SC',serif;font-weight:900;font-size:2rem;
                border:none;padding:0;margin:0;">{bi.name}</h1>
            <span style="font-family:'JetBrains Mono',monospace;font-size:0.85rem;
                color:#8a8a9a;">{bi.code}</span>
            <span class="tag tag-etf">{stock_type}</span>
            <span class="tag tag-etf">{bi.industry}</span>
        </div>
        <div style="font-family:'Inter',sans-serif;font-size:0.75rem;color:#8a8a9a;
            margin-top:4px;">{bi.sub_industry} · 更新: {state.updated_at or '—'}</div>
    </div>
    """, unsafe_allow_html=True)

    if errors:
        with st.expander(f"⚠ 数据获取报告 ({len(errors)} 项)", expanded=False):
            for err in errors:
                st.markdown(f'<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;padding:4px 0;font-style:italic;">⚠ {err}</div>', unsafe_allow_html=True)

    _render_market_overview(md, val, score)
    _render_score_detail(state)
    _render_technical(tech)
    _render_risk(risk, bi)
    _render_capital_flow(cf, md)
    _render_llm_deep_analysis(state)
    _render_news(news, bi.code, bi.name)

    # History + HTML Export
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    from app.frontend.inline_export import render_inline_export_buttons
    from core.export.report_generator import HTMLReportGenerator
    gen = HTMLReportGenerator()
    gen.add_section(f"{bi.name}分析", HTMLReportGenerator.build_detail_section({
        "basic_info": {"code": bi.code, "name": bi.name, "industry": bi.industry},
        "market_data": md.model_dump() if hasattr(md, "model_dump") else {},
        "score": score.model_dump() if hasattr(score, "model_dump") else {},
        "technical_indicators": tech.model_dump() if hasattr(tech, "model_dump") else {},
        "risk_metrics": risk.model_dump() if hasattr(risk, "model_dump") else {},
        "capital_flow": cf.model_dump() if hasattr(cf, "model_dump") else {},
    }))
    render_inline_export_buttons(
        module="detail",
        data={"code": bi.code, "name": bi.name, "state": state.model_dump() if hasattr(state, "model_dump") else {}},
        html_generator=gen,
        key_prefix="detail",
    )


def _render_market_overview(md, val, score):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;">行情概览</h2>', unsafe_allow_html=True)
    cols = st.columns(6)
    with cols[0]:
        st.metric("当前价", f"{md.current_price:.2f}" if md.current_price else "—")
    with cols[1]:
        pct = f"{md.change_pct:+.2f}%" if md.change_pct is not None else "—"
        st.metric("涨跌幅", pct)
    with cols[2]:
        st.metric("今开", f"{md.open:.2f}" if md.open else "—")
    with cols[3]:
        st.metric("最高", f"{md.high:.2f}" if md.high else "—")
    with cols[4]:
        st.metric("最低", f"{md.low:.2f}" if md.low else "—")
    with cols[5]:
        st.metric("昨收", f"{md.close:.2f}" if md.close else "—")

    cols2 = st.columns(4)
    with cols2[0]:
        vol = md.volume
        st.metric("成交量", f"{vol/1e4:.0f}万手" if vol and vol >= 1e4 else (f"{vol:.0f}" if vol else "—"))
    with cols2[1]:
        amt = md.amount
        st.metric("成交额", f"{amt/1e8:.2f}亿" if amt and amt >= 1e8 else (f"{amt/1e4:.0f}万" if amt else "—"))
    with cols2[2]:
        st.metric("换手率", f"{md.turn_over_rate:.2f}%" if md.turn_over_rate else "—")
    with cols2[3]:
        st.metric("量比", f"{md.volume_ratio:.2f}" if md.volume_ratio else "—")


def _render_score_detail(state):
    score = state.score
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">综合评分</h2>', unsafe_allow_html=True)
    if score.final_score is not None:
        final = score.final_score
        if final >= 4.0:
            rec_text, rec_color, rec_bg = "买入", "#27ae60", "rgba(39,174,96,0.08)"
        elif final >= 3.0:
            rec_text, rec_color, rec_bg = "持有", "#8a8a9a", "rgba(138,138,154,0.08)"
        else:
            rec_text, rec_color, rec_bg = "卖出", "#c0392b", "rgba(192,57,43,0.08)"
        st.markdown(f"""
        <div style="display:flex;align-items:center;gap:24px;padding:20px 0;border-bottom:1px solid #f0ede8;">
            <div style="font-family:'JetBrains Mono',monospace;font-size:3rem;font-weight:700;color:{rec_color};">{final:.2f}</div>
            <div>
                <div style="font-family:'Inter',sans-serif;font-size:0.65rem;font-weight:600;color:#8a8a9a;letter-spacing:0.12em;text-transform:uppercase;">综合评分 · 1-5</div>
                <div style="display:inline-block;margin-top:8px;padding:4px 16px;background:{rec_bg};border:1px solid {rec_color};border-radius:2px;font-family:'Inter',sans-serif;font-size:0.78rem;font-weight:600;color:{rec_color};letter-spacing:0.06em;">{rec_text}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)
    cols = st.columns(3)
    with cols[0]:
        st.metric("量化因子 (70%)", f"{score.quant_factor_score:.2f}" if score.quant_factor_score else "—")
    with cols[1]:
        st.metric("Agent 意见 (20%)", f"{score.agent_opinion_score:.2f}" if score.agent_opinion_score else "—")
    with cols[2]:
        st.metric("情绪微调 (10%)", f"{score.sentiment_adjust:.2f}" if score.sentiment_adjust else "—")


def _render_technical(tech):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">技术指标</h2>', unsafe_allow_html=True)
    cols = st.columns(4)
    cols[0].metric("MA5", f"{tech.ma5:.2f}" if tech.ma5 else "—")
    cols[1].metric("MA10", f"{tech.ma10:.2f}" if tech.ma10 else "—")
    cols[2].metric("MA20", f"{tech.ma20:.2f}" if tech.ma20 else "—")
    cols[3].metric("MA60", f"{tech.ma60:.2f}" if tech.ma60 else "—")
    cols = st.columns(4)
    cols[0].metric("RSI(14)", f"{tech.rsi_14:.1f}" if tech.rsi_14 else "—")
    cols[1].metric("MACD", tech.macd if tech.macd else "—")
    cols[2].metric("ADX", f"{tech.adx:.1f}" if tech.adx else "—")
    cols[3].metric("ATR", f"{tech.atr:.4f}" if tech.atr else "—")
    cols = st.columns(3)
    cols[0].metric("布林上轨", f"{tech.boll_upper:.2f}" if tech.boll_upper else "—")
    cols[1].metric("布林下轨", f"{tech.boll_lower:.2f}" if tech.boll_lower else "—")
    cols[2].metric("KDJ", f"K:{tech.kdj_k:.1f} D:{tech.kdj_d:.1f}" if tech.kdj_k else "—")

    rsi = tech.rsi_14
    if rsi is not None:
        fig = go.Figure(go.Indicator(
            mode="gauge+number", value=rsi,
            domain=dict(x=[0, 1], y=[0, 1]),
            title=dict(text="RSI(14)", font=dict(family="Inter", color="#4a4a5a", size=14)),
            number=dict(font=dict(family="JetBrains Mono", color="#2d3142")),
            gauge=dict(
                axis=dict(range=[0, 100], tickcolor="#e8e5df"),
                bar=dict(color="#2d3142"),
                steps=[
                    dict(range=[0, 30], color="rgba(39,174,96,0.12)"),
                    dict(range=[30, 70], color="rgba(26,26,46,0.04)"),
                    dict(range=[70, 100], color="rgba(192,57,43,0.12)"),
                ],
                threshold=dict(line=dict(color="#c0392b", width=2), value=rsi),
            ),
        ))
        fig.update_layout(height=250, **_PLOTLY_THEME)
        st.plotly_chart(fig, use_container_width=True)


def _render_risk(risk, bi):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">风险指标</h2>', unsafe_allow_html=True)
    cols = st.columns(4)
    cols[0].metric("30日波动率", f"{risk.volatility_30d:.4f}" if risk.volatility_30d else "—")
    cols[1].metric("最大回撤", f"{risk.max_drawdown_1y:.4f}" if risk.max_drawdown_1y else "—")
    cols[2].metric("流动性评分", f"{risk.liquidity_score:.2f}" if risk.liquidity_score else "—")
    delisting = risk.delisting_risk or "low"
    cols[3].metric("清盘风险", {"high": "🔴 高", "moderate": "🟡 中"}.get(delisting, "🟢 低"))
    if bi.market_cap and bi.market_cap < 1:
        st.error(f"⚠ 总市值 {bi.market_cap:.1f} 亿 < 1 亿，存在清盘风险！")


def _render_capital_flow(cf, md):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">资金流向</h2>', unsafe_allow_html=True)
    cols = st.columns(4)
    cols[0].metric("主力净流入", _format_amount(cf.main_net_inflow))
    cols[1].metric("超大单净流入", _format_amount(cf.super_large_net))
    cols[2].metric("大单净流入", _format_amount(cf.large_net))
    cols[3].metric("北向资金", _format_amount(cf.northbound_net))
    cols = st.columns(3)
    cols[0].metric("中单净流入", _format_amount(cf.medium_net))
    cols[1].metric("小单净流入", _format_amount(cf.small_net))
    cols[2].metric("融资融券余额", _format_amount(cf.margin_balance))
    main_net = cf.main_net_inflow
    if main_net is not None:
        if main_net > 0:
            st.success(f"📈 主力资金净流入 {_format_amount(main_net)}，资金面偏多")
        elif main_net < 0:
            st.warning(f"📉 主力资金净流出 {_format_amount(main_net)}，资金面偏空")
    else:
        st.markdown('<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:4px 0;">⚠ 资金流向数据不可用</div>', unsafe_allow_html=True)


def _render_llm_deep_analysis(state):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">LLM 深度分析</h2>', unsafe_allow_html=True)

    # 原始数据摘要表
    _render_raw_data_summary(state)

    # Agent 信号
    _render_agent_signals(state)

    # LLM 解读
    _render_llm_explanation(state)


def _render_raw_data_summary(state):
    st.markdown('<h3 style="font-family:Inter,sans-serif;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #2d3142;padding-bottom:6px;">原始数据摘要 · 用于对比 LLM 分析结论</h3>', unsafe_allow_html=True)

    import pandas as pd
    bi, md, val, tech, risk, cf, score = state.basic_info, state.market_data, state.valuation_data, state.technical_indicators, state.risk_metrics, state.capital_flow, state.score

    rows = [
        {"类别": "基本信息", "指标": "行业分类", "原始值": f"{bi.industry}/{bi.sub_industry}", "来源": "ETF分类器"},
        {"类别": "行情", "指标": "当前价格", "原始值": f"{md.current_price:.2f}" if md.current_price else "不可用", "来源": "Sina/东财"},
        {"类别": "行情", "指标": "涨跌幅", "原始值": f"{md.change_pct:+.2f}%" if md.change_pct is not None else "不可用", "来源": "Sina/东财"},
        {"类别": "估值", "指标": "PE(TTM)", "原始值": f"{val.pe_ttm:.1f}" if val.pe_ttm else "不可用", "来源": "Sina/东财"},
        {"类别": "估值", "指标": "PB", "原始值": f"{val.pb:.2f}" if val.pb else "不可用", "来源": "Sina/东财"},
        {"类别": "估值", "指标": "总市值", "原始值": f"{val.total_mv:.1f}亿" if val.total_mv else "不可用", "来源": "Sina/东财"},
        {"类别": "技术", "指标": "RSI(14)", "原始值": f"{tech.rsi_14:.1f}" if tech.rsi_14 else "不可用", "来源": "K线计算"},
        {"类别": "技术", "指标": "MACD信号", "原始值": tech.macd if tech.macd else "不可用", "来源": "K线计算"},
        {"类别": "技术", "指标": "ADX", "原始值": f"{tech.adx:.1f}" if tech.adx else "不可用", "来源": "K线计算"},
        {"类别": "风险", "指标": "30日波动率", "原始值": f"{risk.volatility_30d:.4f}" if risk.volatility_30d else "不可用", "来源": "K线计算"},
        {"类别": "风险", "指标": "最大回撤", "原始值": f"{risk.max_drawdown_1y:.4f}" if risk.max_drawdown_1y else "不可用", "来源": "K线计算"},
        {"类别": "资金", "指标": "主力净流入", "原始值": _format_amount(cf.main_net_inflow) if cf.main_net_inflow is not None else "不可用", "来源": "东财资金流"},
        {"类别": "资金", "指标": "北向资金", "原始值": _format_amount(cf.northbound_net) if cf.northbound_net is not None else "不可用", "来源": "东财资金流"},
        {"类别": "评分", "指标": "量化因子分", "原始值": f"{score.quant_factor_score:.2f}" if score.quant_factor_score else "不可用", "来源": "量化模型"},
        {"类别": "评分", "指标": "Agent意见分", "原始值": f"{score.agent_opinion_score:.2f}" if score.agent_opinion_score else "不可用", "来源": "规则Agent"},
        {"类别": "评分", "指标": "综合评分", "原始值": f"{score.final_score:.2f}" if score.final_score else "不可用", "来源": "三层加权"},
    ]

    df = pd.DataFrame(rows)
    def highlight_unavailable(row):
        if row["原始值"] == "不可用":
            return ['color: #d4a017; font-style: italic'] * len(row)
        return [''] * len(row)

    st.dataframe(df.style.apply(highlight_unavailable, axis=1), use_container_width=True, hide_index=True, height=400)

    unavail = sum(1 for r in rows if r["原始值"] == "不可用")
    if unavail > 0:
        st.markdown(f'<div style="font-family:Inter;font-size:0.72rem;color:#d4a017;font-style:italic;padding:8px 0;">⚠ {unavail}/{len(rows)} 项指标数据不可用。缺失数据以斜体标注，LLM 分析基于可用数据进行。</div>', unsafe_allow_html=True)


def _render_agent_signals(state):
    st.markdown('<h3 style="font-family:Inter,sans-serif;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #2d3142;padding-bottom:6px;margin-top:1.5rem;">Agent 信号矩阵</h3>', unsafe_allow_html=True)
    asig = state.agent_signals
    if not asig:
        st.info("暂无 Agent 信号数据")
        return

    agents = [
        ("buffett", "巴菲特", "价值投资核心", 0.25),
        ("munger", "芒格", "逆向思维检验", 0.20),
        ("graham", "格雷厄姆", "安全边际分析", 0.15),
        ("lynch", "林奇", "成长投资分析", 0.10),
    ]
    cols = st.columns(4)
    for i, (key, name, desc, weight) in enumerate(agents):
        sig = getattr(asig, key, None)
        if sig and hasattr(sig, "signal"):
            signal = sig.signal.value if hasattr(sig.signal, "value") else str(sig.signal)
            confidence = sig.confidence or 0
            reasoning = sig.reasoning or ""
            sig_map = {"buy": ("买入", "#27ae60"), "sell": ("卖出", "#c0392b")}
            sig_text, sig_color = sig_map.get(signal, ("持有", "#8a8a9a"))
            with cols[i]:
                st.markdown(f"""
                <div style="border:1px solid #e8e5df;padding:16px;border-radius:2px;text-align:center;">
                    <div style="font-family:'Noto Serif SC',serif;font-size:0.95rem;font-weight:700;color:#2d3142;">{name}</div>
                    <div style="font-family:'Inter',sans-serif;font-size:0.65rem;color:#8a8a9a;margin:4px 0;">{desc} ({weight:.0%})</div>
                    <div style="font-family:'JetBrains Mono',monospace;font-size:1.3rem;font-weight:700;color:{sig_color};margin:8px 0;">{sig_text}</div>
                    <div style="font-family:'Inter',sans-serif;font-size:0.68rem;color:#8a8a9a;">置信度 {confidence:.0%}</div>
                    <div style="font-family:'Inter',sans-serif;font-size:0.72rem;color:#4a4a5a;margin-top:8px;line-height:1.5;border-top:1px solid #f0ede8;padding-top:8px;">{reasoning[:120]}</div>
                </div>
                """ + "", unsafe_allow_html=True)


def _render_llm_explanation(state):
    st.markdown('<h3 style="font-family:Inter,sans-serif;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #2d3142;padding-bottom:6px;margin-top:1.5rem;">LLM 深度解读</h3>', unsafe_allow_html=True)
    try:
        from core.explain.enhancer import BuffettSkillEnhancer, MungerSkillEnhancer
        with st.spinner("正在进行 LLM 深度分析..."):
            buffett_result = _run_async(BuffettSkillEnhancer().enhance(state))
            munger_result = _run_async(MungerSkillEnhancer().enhance(state))

        if buffett_result:
            st.markdown('<div style="font-family:Noto Serif SC,serif;font-size:0.95rem;font-weight:600;color:#2d3142;margin:16px 0 8px 0;">🏛 巴菲特视角 · 护城河分析</div>', unsafe_allow_html=True)
            moat = buffett_result.get("moat_analysis", {})
            if moat:
                ms = moat.get("moat_score", 0)
                ml = moat.get("moat_level", "unknown")
                lm = {"strong": "强", "moderate": "中", "weak": "弱"}
                lc = {"strong": "#27ae60", "moderate": "#d4a017", "weak": "#c0392b"}
                st.markdown(f"""
                <div style="display:flex;gap:24px;padding:16px 0;border-bottom:1px solid #f0ede8;">
                    <div>
                        <div style="font-family:Inter;font-size:0.65rem;font-weight:600;color:#8a8a9a;letter-spacing:0.12em;text-transform:uppercase;">护城河评分</div>
                        <div style="font-family:'JetBrains Mono';font-size:2rem;font-weight:700;color:{lc.get(ml,'#8a8a9a')};">{ms:.2f}</div>
                    </div>
                    <div>
                        <div style="font-family:Inter;font-size:0.65rem;font-weight:600;color:#8a8a9a;letter-spacing:0.12em;text-transform:uppercase;">护城河等级</div>
                        <div style="font-family:Inter;font-size:1.2rem;font-weight:600;color:{lc.get(ml,'#8a8a9a')};margin-top:8px;">{lm.get(ml,ml)}</div>
                    </div>
                    <div>
                        <div style="font-family:Inter;font-size:0.65rem;font-weight:600;color:#8a8a9a;letter-spacing:0.12em;text-transform:uppercase;">行业类型</div>
                        <div style="font-family:Inter;font-size:1rem;color:#2d3142;margin-top:8px;">{moat.get('industry_type','—')}</div>
                    </div>
                </div>
                """ + "", unsafe_allow_html=True)
            llm_exp = buffett_result.get("llm_explanation")
            if llm_exp:
                st.markdown(f'<div class="editorial-quote">{llm_exp}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:8px 0;">⚠ LLM 解读不可用（API Key 缺失或调用失败）。以上分析基于量化模型计算。</div>', unsafe_allow_html=True)

        if munger_result:
            st.markdown('<div style="font-family:Noto Serif SC,serif;font-size:0.95rem;font-weight:600;color:#2d3142;margin:24px 0 8px 0;">🔄 芒格视角 · 逆向检验</div>', unsafe_allow_html=True)
            reverse = munger_result.get("reverse_thinking", {})
            cross = munger_result.get("cross_validation", {})
            if reverse:
                counter_args = reverse.get("counter_arguments", [])
                conclusion = reverse.get("conclusion", "—")
                if counter_args:
                    for arg in counter_args:
                        st.markdown(f'<div style="font-family:Inter;font-size:0.82rem;color:#c0392b;padding:4px 0 4px 16px;border-left:3px solid #c0392b;margin:4px 0;">⚠ {arg}</div>', unsafe_allow_html=True)
                else:
                    st.markdown(f'<div style="font-family:Inter;font-size:0.82rem;color:#27ae60;padding:4px 0 4px 16px;border-left:3px solid #27ae60;">✓ 逆向检验通过：{conclusion}</div>', unsafe_allow_html=True)
            if cross:
                consistency = cross.get("consistency", 0)
                cross_conclusion = cross.get("conclusion", "—")
                directions = cross.get("directions", [])
                st.markdown(f"""
                <div style="padding:12px 0;border-bottom:1px solid #f0ede8;">
                    <div style="font-family:Inter;font-size:0.72rem;font-weight:600;color:#8a8a9a;letter-spacing:0.06em;">Agent 一致性: {consistency:.0%} · {cross_conclusion}</div>
                    <div style="font-family:Inter;font-size:0.78rem;color:#4a4a5a;margin-top:4px;">信号分布: {', '.join(directions) if directions else '无数据'}</div>
                </div>
                """ + "", unsafe_allow_html=True)
            llm_exp = munger_result.get("llm_explanation")
            if llm_exp:
                st.markdown(f'<div class="editorial-quote">{llm_exp}</div>', unsafe_allow_html=True)
            else:
                st.markdown('<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:8px 0;">⚠ LLM 逆向解读不可用。以上分析基于规则引擎。</div>', unsafe_allow_html=True)
    except Exception as e:
        logger.error(f"LLM 深度分析失败: {e}")
        st.markdown(f'<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:8px 0;">⚠ LLM 分析模块加载失败: {str(e)}。请检查 LLM 配置。</div>', unsafe_allow_html=True)


def _render_news(news_data, code="", name=""):
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;margin-top:2rem;">相关新闻</h2>', unsafe_allow_html=True)
    if not news_data:
        if code:
            with st.spinner("正在获取新闻数据..."):
                news_data = _fetch_news_on_demand(code, name)
        if not news_data:
            st.markdown('<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:8px 0;">⚠ 暂无相关新闻数据</div>', unsafe_allow_html=True)
            return
    for news in news_data[:10]:
        title = news.get("title", "")
        time_ = news.get("time", "")
        source = news.get("source", "")
        sentiment = news.get("sentiment", "")
        emoji = {"positive": "🟢", "negative": "🔴", "neutral": "⚪"}.get(sentiment, "")
        st.markdown(f"""
        <div style="padding:12px 0;border-bottom:1px solid #f0ede8;">
            <div style="font-family:'Noto Serif SC',serif;font-size:0.92rem;font-weight:600;color:#2d3142;line-height:1.5;">{emoji} {title}</div>
            <div style="font-family:Inter;font-size:0.7rem;color:#8a8a9a;margin-top:4px;">{source} · {time_}</div>
        </div>
        """ + "", unsafe_allow_html=True)


def _fetch_news_on_demand(code, name):
    try:
        from core.data.preprocess.transformer import DataPreprocessor
        dp = DataPreprocessor()
        news_items = dp._fetch_news_with_cache(code, name, fetch_stock_news=True)
        return [n.model_dump() if hasattr(n, "model_dump") else n for n in news_items]
    except Exception as e:
        logger.debug(f"按需获取新闻失败 {code}: {e}")
        return []


def _format_amount(val):
    if val is None:
        return "—"
    try:
        v = float(val)
        if abs(v) >= 1e8:
            return f"{v/1e8:.2f}亿"
        elif abs(v) >= 1e4:
            return f"{v/1e4:.0f}万"
        else:
            return f"{v:.0f}"
    except (ValueError, TypeError):
        return str(val)
