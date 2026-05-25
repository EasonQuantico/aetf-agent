"""学术风格 HTML 报告生成器

生成自包含 HTML 报告，内联 CSS/JS（ECharts），可直接在浏览器打开。
排版：学术期刊风格，严谨专业，关键数据高亮。
"""

import json
import html as html_lib
from datetime import datetime
from typing import Optional


# ========== 学术风格 CSS ==========
_ACADEMIC_CSS = """
/* cc-design: GitHub-inspired clean report style */
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+SC:wght@400;600;700;900&family=Inter:wght@300;400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --bg: #ffffff;
    --bg-alt: #f6f8fa;
    --text: #1f2328;
    --text-sec: #656d76;
    --text-muted: #8b949e;
    --border: #d0d7de;
    --accent: #cf222e;
    --accent-bg: #ffebe9;
    --green: #1a7f37;
    --green-bg: #dafbe1;
    --blue: #0969da;
    --blue-bg: #ddf4ff;
    --yellow: #9a6700;
    --yellow-bg: #fff8c5;
    --serif: 'Noto Serif SC', Georgia, serif;
    --sans: 'Inter', -apple-system, sans-serif;
    --mono: 'JetBrains Mono', monospace;
}

* { margin: 0; padding: 0; box-sizing: border-box; }
body {
    font-family: var(--sans);
    color: var(--text);
    background: var(--bg);
    line-height: 1.6;
    max-width: 1100px;
    margin: 0 auto;
    padding: 40px 32px;
}

/* Cover */
.cover {
    text-align: center;
    padding: 80px 0 60px;
    border-bottom: 3px solid var(--text);
    margin-bottom: 48px;
}
.cover-title {
    font-family: var(--serif);
    font-size: 2.8rem;
    font-weight: 900;
    color: var(--text);
    letter-spacing: -0.03em;
    line-height: 1.2;
}
.cover-divider {
    width: 80px;
    height: 3px;
    background: var(--accent);
    margin: 24px auto;
}
.cover-subtitle {
    font-size: 1.1rem;
    color: var(--text-sec);
    margin-bottom: 16px;
}
.cover-meta {
    font-size: 0.82rem;
    color: var(--text-muted);
    line-height: 1.8;
}

/* TOC */
.toc {
    background: var(--bg-alt);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 24px 32px;
    margin-bottom: 40px;
}
.toc-title {
    font-family: var(--serif);
    font-size: 1.2rem;
    font-weight: 700;
    margin-bottom: 12px;
}
.toc a {
    color: var(--blue);
    text-decoration: none;
    font-size: 0.9rem;
    line-height: 2;
}
.toc a:hover { text-decoration: underline; }

/* Sections */
.section {
    margin-bottom: 48px;
    padding-bottom: 32px;
    border-bottom: 1px solid var(--border);
}
.section-title {
    font-family: var(--serif);
    font-size: 1.6rem;
    font-weight: 700;
    color: var(--text);
    margin-bottom: 20px;
    padding-bottom: 8px;
    border-bottom: 2px solid var(--text);
}

/* Tables */
table {
    width: 100%;
    border-collapse: collapse;
    margin: 16px 0;
    font-size: 0.85rem;
}
th {
    font-family: var(--sans);
    font-weight: 600;
    font-size: 0.72rem;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    color: var(--text-muted);
    background: var(--bg-alt);
    border-bottom: 2px solid var(--border);
    padding: 10px 12px;
    text-align: left;
}
td {
    font-family: var(--mono);
    font-size: 0.82rem;
    padding: 8px 12px;
    border-bottom: 1px solid #eee;
    vertical-align: middle;
}
tr:hover { background: var(--bg-alt); }

/* Row color coding */
.row-st { background: var(--accent-bg) !important; }
.row-st td:first-child { border-left: 3px solid var(--accent); }
.row-kcb { background: var(--green-bg) !important; }
.row-kcb td:first-child { border-left: 3px solid var(--green); }
.row-hk { background: var(--yellow-bg) !important; }
.row-hk td:first-child { border-left: 3px solid var(--yellow); }
.row-t0 { background: var(--blue-bg) !important; }
.row-t0 td:first-child { border-left: 3px solid var(--blue); }

/* Tags */
.tag {
    display: inline-block;
    padding: 1px 8px;
    border-radius: 999px;
    font-family: var(--sans);
    font-size: 0.65rem;
    font-weight: 600;
    letter-spacing: 0.04em;
}
.tag-st { background: var(--accent-bg); color: var(--accent); border: 1px solid rgba(207,34,46,0.3); }
.tag-kcb { background: var(--green-bg); color: var(--green); border: 1px solid rgba(26,127,55,0.3); }
.tag-hk { background: var(--yellow-bg); color: var(--yellow); border: 1px solid rgba(154,103,0,0.3); }
.tag-t0 { background: var(--blue-bg); color: var(--blue); border: 1px solid rgba(9,105,218,0.3); }
.tag-buy { background: var(--green-bg); color: var(--green); }
.tag-sell { background: var(--accent-bg); color: var(--accent); }
.tag-hold { background: var(--bg-alt); color: var(--text-sec); }

/* Metrics */
.metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
    gap: 12px;
    margin: 16px 0;
}
.metric-card {
    background: var(--bg-alt);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 16px;
    text-align: center;
}
.metric-label {
    font-size: 0.65rem;
    font-weight: 600;
    color: var(--text-muted);
    letter-spacing: 0.1em;
    text-transform: uppercase;
    margin-bottom: 4px;
}
.metric-value {
    font-family: var(--mono);
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--text);
}
.metric-sub {
    font-size: 0.72rem;
    color: var(--text-muted);
    margin-top: 2px;
}

/* Values */
.val-pos { color: var(--accent); font-weight: 600; }
.val-neg { color: var(--green); font-weight: 600; }
.val-na { color: var(--text-muted); font-style: italic; }

/* Abstract */
.abstract {
    background: var(--bg-alt);
    border-left: 4px solid var(--accent);
    padding: 20px 24px;
    margin: 16px 0;
    font-size: 0.9rem;
    line-height: 1.7;
}

/* Charts */
.chart-container {
    margin: 20px 0;
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 16px;
}

/* Footnote */
.footnote {
    margin-top: 60px;
    padding-top: 24px;
    border-top: 3px solid var(--text);
    font-size: 0.78rem;
    color: var(--text-muted);
    line-height: 1.8;
}
.footnote strong { color: var(--text); }

/* Print */
@media print {
    body { padding: 20px; }
    .cover { padding: 40px 0 30px; }
    .section { page-break-inside: avoid; }
}
"""


# ========== ECharts CDN ==========
_ECHARTS_CDN = "https://cdn.jsdelivr.net/npm/echarts@5.5.0/dist/echarts.min.js"



# HTML report helpers
def _h(v):
    if v is None: return '<span class="val-na">--</span>'
    try: return f"{float(v):.2f}"
    except: return str(v)

def _hp(v):
    if v is None: return '<span class="val-na">--</span>'
    try:
        fv = float(v)
        return f"{fv:+.2f}%"
    except: return str(v)

def _hm(v):
    if v is None: return '<span class="val-na">--</span>'
    try:
        fv = float(v)
        if abs(fv) >= 1e8: return f"{fv/1e8:.2f}\u4ebf"
        if abs(fv) >= 1e4: return f"{fv/1e4:.0f}\u4e07"
        return f"{fv:.0f}"
    except: return str(v)

def _sv(v):
    try: return float(v) if v is not None else 0
    except: return 0


class HTMLReportGenerator:
    """学术风格 HTML 报告生成器"""

    def __init__(self, title: str = "AETF-Agent 研究报告"):
        self.title = title
        self.sections: list[dict] = []
        self.toc_items: list[tuple[str, str]] = []  # (num, title)
        self._section_counter = 0

    def add_section(self, title: str, content_html: str) -> "HTMLReportGenerator":
        """添加一个章节"""
        self._section_counter += 1
        num = f"{self._section_counter}"
        anchor = f"sec-{num}"
        self.toc_items.append((num, title))
        self.sections.append({
            "num": num, "title": title, "anchor": anchor, "content": content_html
        })
        return self

    def add_toc_section(self, title: str = "目录") -> str:
        """生成目录 HTML"""
        items = ""
        for num, t in self.toc_items:
            items += f'<li><a href="#sec-{num}"><span class="toc-num">{num}</span>{html_lib.escape(t)}</a></li>'
        return f"""
        <div class="toc">
            <h2>{html_lib.escape(title)}</h2>
            <ul class="toc-list">{items}</ul>
        </div>
        """

    def render(self, export_date: Optional[str] = None) -> str:
        """渲染完整 HTML 报告"""
        now = export_date or datetime.now().strftime("%Y-%m-%d %H:%M")

        # 封面
        cover = f"""
        <div class="cover">
            <div class="cover-title">{html_lib.escape(self.title)}</div>
            <div class="cover-divider"></div>
            <div class="cover-subtitle">AI 驱动的 A 股行业 ETF 研究与策略验证平台</div>
            <div class="cover-meta">
                报告生成时间：{now}<br>
                数据来源：akshare / 东方财富 / 新浪 / 腾讯<br>
                分析框架：多智能体评分系统
            </div>
        </div>
        """

        # 目录
        toc = self.add_toc_section()

        # 正文
        body = ""
        for sec in self.sections:
            body += f"""
            <div class="section" id="{sec['anchor']}">
                <h2 class="section-title">{sec['num']}. {html_lib.escape(sec['title'])}</h2>
                {sec['content']}
            </div>
            """

        # 脚注
        footnote = f"""
        <div class="footnote">
            <p><strong>免责声明</strong>：本报告由 AI 系统自动生成，数据基于公开市场信息，仅供研究参考，不构成任何投资建议。投资有风险，入市需谨慎。</p>
            <p>报告生成时间：{now} | AETF-Agent v3.0 | Powered by akshare + Multi-Agent Scoring</p>
        </div>
        """

        # ECharts 初始化脚本
        echarts_init = self._build_echarts_init()

        return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{html_lib.escape(self.title)}</title>
    <style>{_ACADEMIC_CSS}</style>
</head>
<body>
{cover}
{toc}
<div class="content">
{body}
{footnote}
</div>
<script src="{_ECHARTS_CDN}"></script>
<script>
{echarts_init}
</script>
</body>
</html>"""

    # ========== 静态工具方法：构建各模块内容 ==========

    @staticmethod
    def build_metrics_grid(metrics: list[dict]) -> str:
        """构建指标卡片网格
        metrics: [{"label": "X", "value": "Y", "sub": "Z", "color": "#xxx"}]
        """
        cards = ""
        for m in metrics:
            color = m.get("color", "var(--c-primary)")
            sub = f'<div class="mc-sub">{html_lib.escape(str(m["sub"]))}</div>' if m.get("sub") else ""
            cards += f"""
            <div class="metric-card">
                <div class="mc-label">{html_lib.escape(str(m["label"]))}</div>
                <div class="mc-value" style="color:{color}">{html_lib.escape(str(m["value"]))}</div>
                {sub}
            </div>"""
        return f'<div class="metrics-grid">{cards}</div>'

    @staticmethod
    def build_table(headers: list[str], rows: list[list], 
                    highlight_cols: Optional[dict] = None) -> str:
        """构建学术风格表格
        highlight_cols: {col_index: "up"|"down"|"bold"} — 涨跌色或加粗
        """
        highlight_cols = highlight_cols or {}
        th = "".join(f"<th>{html_lib.escape(str(h))}</th>" for h in headers)
        tbody = ""
        for row in rows:
            tds = ""
            for i, cell in enumerate(row):
                cls = ""
                hl = highlight_cols.get(i)
                if hl == "up":
                    try:
                        v = float(str(cell).replace("%","").replace("+",""))
                        cls = "hl-up" if v > 0 else "hl-down" if v < 0 else ""
                    except (ValueError, TypeError):
                        pass
                elif hl == "bold":
                    cls = "hl-bold"
                cell_str = html_lib.escape(str(cell)) if cell is not None else "—"
                tds += f'<td class="{cls}">{cell_str}</td>' if cls else f"<td>{cell_str}</td>"
            tbody += f"<tr>{tds}</tr>"
        return f"""
        <div class="table-wrap">
            <table><thead><tr>{th}</tr></thead><tbody>{tbody}</tbody></table>
        </div>"""

    @staticmethod
    def build_abstract(text: str) -> str:
        """构建摘要框"""
        return f'<div class="abstract-box">{html_lib.escape(text)}</div>'

    @staticmethod
    def build_chart(container_id: str, option: dict, height: str = "420px") -> str:
        """构建 ECharts 图表占位"""
        option_json = json.dumps(option, ensure_ascii=False, default=str)
        return f"""
        <div class="chart-container" id="{container_id}" style="height:{height}"></div>
        <script data-chart="{container_id}" data-option='{option_json}'></script>
        """

    def _build_echarts_init(self) -> str:
        """生成 ECharts 初始化脚本（遍历所有 data-chart script 标签）"""
        return """
        document.addEventListener('DOMContentLoaded', function() {
            if (typeof echarts === 'undefined') { console.warn('ECharts not loaded'); return; }
            document.querySelectorAll('script[data-chart]').forEach(function(el) {
                var dom = document.getElementById(el.getAttribute('data-chart'));
                if (!dom) return;
                var chart = echarts.init(dom, null, {renderer: 'canvas'});
                var option = JSON.parse(el.getAttribute('data-option'));
                chart.setOption(option);
                window.addEventListener('resize', function() { chart.resize(); });
            });
        });
        """

    # ========== 便捷方法：从数据直接生成各模块章节 ==========

    @classmethod
    def build_hot_stocks_section(cls, stocks: list[dict], trade_date: str = "") -> str:
        """构建热门选股章节"""
        if not stocks:
            return cls.build_abstract("本时段暂无热门选股数据。")

        abstract = f"基于跨 ETF 个股频次统计，筛选出现次数 ≥ 阈值的热门个股，涵盖多维度收益、资金流向与赛道分布。"
        if trade_date:
            abstract += f" 数据日期：{trade_date}。"
        parts = [cls.build_abstract(abstract)]

        # 统计卡片
        up = sum(1 for s in stocks if _safe_pct(s.get("change_pct")) > 0)
        down = sum(1 for s in stocks if _safe_pct(s.get("change_pct")) < 0)
        parts.append(cls.build_metrics_grid([
            {"label": "筛选个股数", "value": str(len(stocks)), "sub": "跨ETF频次筛选"},
            {"label": "上涨", "value": str(up), "color": "var(--c-danger)"},
            {"label": "下跌", "value": str(down), "color": "var(--c-success)"},
            {"label": "数据日期", "value": trade_date or "—", "sub": "最近交易日"},
        ]))

        # 表格
        headers = ["代码", "名称", "当日收益%", "7日收益%", "15日收益%", "30日收益%",
                    "成交额", "主力净流入", "PE(TTM)", "换手率%"]
        rows = []
        for s in stocks:
            rows.append([
                s.get("code", ""), s.get("name", ""),
                _fmt_pct(s.get("change_pct")),
                _fmt_pct(s.get("return_7d")),
                _fmt_pct(s.get("return_15d")),
                _fmt_pct(s.get("return_30d")),
                _fmt_amt(s.get("amount")),
                _fmt_amt(s.get("main_net")),
                _fmt_num(s.get("pe_ttm")),
                _fmt_num(s.get("turnover_rate")),
            ])
        parts.append(cls.build_table(headers, rows, highlight_cols={2: "up", 3: "up", 4: "up", 5: "up", 7: "up"}))

        # 行业分布图
        from collections import Counter
        industries = Counter(s.get("industry", "未知") for s in stocks if s.get("industry"))
        if industries:
            pie_data = [{"name": k, "value": v} for k, v in industries.most_common(10)]
            pie_option = {
                "title": {"text": "行业分布", "left": "center", "textStyle": {"fontSize": 14, "color": "#1a365d"}},
                "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
                "series": [{"type": "pie", "radius": ["35%", "65%"], "label": {"fontSize": 11},
                            "data": pie_data, "emphasis": {"itemStyle": {"shadowBlur": 10}}}]}
            parts.append(cls.build_chart("hot-stocks-pie", pie_option, "380px"))

        return "\n".join(parts)

    @classmethod
    def build_etf_screen_section(cls, etf_list: list[dict], industry: str = "") -> str:
        """构建 ETF 筛选章节"""
        if not etf_list:
            return cls.build_abstract("暂无 ETF 筛选数据。")

        title_suffix = f" — {industry}" if industry else ""
        parts = [cls.build_abstract(f"基于三层评分系统的 ETF 筛选结果{title_suffix}，涵盖量化因子、Agent 意见与情绪微调。")]

        headers = ["代码", "名称", "综合评分", "量化因子", "Agent意见", "情绪", "当日收益%"]
        rows = []
        for e in etf_list[:50]:
            rows.append([
                e.get("code", ""), e.get("name", ""),
                _fmt_num(e.get("total_score"), 1),
                _fmt_num(e.get("quant_score"), 1),
                _fmt_num(e.get("agent_score"), 1),
                _fmt_num(e.get("sentiment_score"), 1),
                _fmt_pct(e.get("change_pct")),
            ])
        parts.append(cls.build_table(headers, rows, highlight_cols={6: "up"}))
        return "\n".join(parts)

    @classmethod
    def build_score_section(cls, etf_states: list[dict]) -> str:
        """构建评分汇总章节"""
        if not etf_states:
            return cls.build_abstract("暂无评分数据。")

        parts = [cls.build_abstract("三层加权评分汇总：量化因子(70%) + Agent意见(20%) + 情绪微调(10%)。")]

        headers = ["代码", "名称", "综合评分", "行业", "当日收益%", "7日收益%", "30日收益%"]
        rows = []
        for s in etf_states[:50]:
            rows.append([
                s.get("code", ""), s.get("name", ""),
                _fmt_num(s.get("total_score"), 1),
                s.get("industry", ""),
                _fmt_pct(s.get("change_pct")),
                _fmt_pct(s.get("return_7d")),
                _fmt_pct(s.get("return_30d")),
            ])
        parts.append(cls.build_table(headers, rows, highlight_cols={4: "up", 5: "up", 6: "up"}))

        # 评分分布柱状图
        if etf_states:
            sorted_states = sorted(etf_states, key=lambda x: float(x.get("total_score", 0) or 0), reverse=True)[:20]
            bar_option = {
                "title": {"text": "TOP 20 ETF 综合评分", "left": "center", "textStyle": {"fontSize": 14, "color": "#1a365d"}},
                "tooltip": {"trigger": "axis"},
                "grid": {"left": "3%", "right": "4%", "bottom": "15%", "containLabel": True},
                "xAxis": {"type": "category", "data": [s.get("name", "")[:8] for s in sorted_states],
                          "axisLabel": {"rotate": 30, "fontSize": 10}},
                "yAxis": {"type": "value", "name": "评分"},
                "series": [{"type": "bar", "data": [float(s.get("total_score", 0) or 0) for s in sorted_states],
                            "itemStyle": {"color": "#2b6cb0"}, "barMaxWidth": 30}]
            }
            parts.append(cls.build_chart("score-bar", bar_option, "360px"))

        return "\n".join(parts)

    @staticmethod
    def build_backtest_section(data: dict) -> str:
        """Build backtest section with performance metrics, trades, and comparison."""
        if not data:
            return "<p>No backtest data</p>"

        html = ""

        # Performance metrics
        metrics = data.get("performance", data.get("metrics", {}))
        if metrics:
            html += '<div class="metrics-grid">'
            items = [
                ("Annual Return", metrics.get("annual_return"), "pct"),
                ("Max Drawdown", metrics.get("max_drawdown"), "pct"),
                ("Sharpe Ratio", metrics.get("sharpe"), "num"),
                ("Sortino", metrics.get("sortino"), "num"),
                ("Win Rate", metrics.get("win_rate"), "pct"),
                ("Alpha", metrics.get("alpha"), "pct"),
                ("Beta", metrics.get("beta"), "num"),
                ("Calmar", metrics.get("calmar"), "num"),
            ]
            for label, val, fmt in items:
                if val is not None:
                    v_str = f"{float(val):.2%}" if fmt == "pct" else f"{float(val):.2f}"
                    cls = "val-pos" if float(val) > 0 else "val-neg" if float(val) < 0 else ""
                    html += f'<div class="metric-card"><div class="metric-label">{label}</div>'
                    html += f'<div class="metric-value {cls}">{v_str}</div></div>'
            html += '</div>'

        # Strategy description
        strategy = data.get("strategy")
        if strategy:
            html += f'<div class="abstract"><strong>Strategy:</strong> {_h(strategy)}</div>'

        # Net value chart data (as table)
        nav = data.get("portfolio_values") or data.get("nav")
        if nav and isinstance(nav, (list, dict)):
            html += '<h3>Portfolio Net Value</h3>'
            if isinstance(nav, list) and len(nav) > 0:
                html += '<table><thead><tr><th>Period</th><th>NAV</th><th>Return</th></tr></thead><tbody>'
                step = max(1, len(nav) // 20)
                for i in range(0, len(nav), step):
                    item = nav[i] if isinstance(nav[i], dict) else {"value": nav[i]}
                    val = item.get("value", item.get("portfolio_value", ""))
                    ret = item.get("return", "")
                    html += f'<tr><td>{i}</td><td>{_h(val)}</td><td class="{"val-pos" if _sv(ret)>0 else "val-neg"}">{_hp(ret)}</td></tr>'
                html += '</tbody></table>'

        # Trade details
        trades = data.get("trades") or data.get("trade_details")
        if trades and isinstance(trades, list) and len(trades) > 0:
            html += f'<h3>Trade Details ({len(trades)} trades)</h3>'
            html += '<table><thead><tr><th>Date</th><th>Direction</th><th>Price</th><th>Qty</th><th>Commission</th></tr></thead><tbody>'
            for t in trades[:100]:
                d = t.get("date", "")
                direction = t.get("direction", "")
                d_cls = "tag-buy" if direction == "buy" else "tag-sell"
                d_text = "BUY" if direction == "buy" else "SELL"
                html += f'<tr><td>{_h(d)}</td><td><span class="tag {d_cls}">{d_text}</span></td>'
                html += f'<td>{_h(t.get("price"))}</td><td>{_h(t.get("quantity"))}</td><td>{_h(t.get("commission"))}</td></tr>'
            if len(trades) > 100:
                html += f'<tr><td colspan="5" style="text-align:center;color:var(--text-muted);">... {len(trades)-100} more trades</td></tr>'
            html += '</tbody></table>'

        # Benchmark comparison
        benchmark = data.get("benchmark") or data.get("benchmark_return")
        if benchmark:
            html += '<h3>Benchmark Comparison (CSI 300)</h3>'
            if isinstance(benchmark, dict):
                html += '<div class="metrics-grid">'
                for k, v in benchmark.items():
                    html += f'<div class="metric-card"><div class="metric-label">{k}</div><div class="metric-value">{_h(v)}</div></div>'
                html += '</div>'
            elif isinstance(benchmark, (int, float)):
                html += f'<p>CSI 300 Return: <strong class="{"val-pos" if _sv(benchmark)>0 else "val-neg"}">{_hp(benchmark)}</strong></p>'

        # Excess return
        excess = data.get("excess_return") or data.get("total_excess")
        if excess is not None:
            html += f'<p>Excess Return vs CSI 300: <strong class="{"val-pos" if _sv(excess)>0 else "val-neg"}">{_hp(excess)}</strong></p>'

        # Parameters
        params = data.get("params")
        if params and isinstance(params, dict):
            html += '<h3>Parameters</h3><table>'
            for k, v in params.items():
                html += f'<tr><td><strong>{k}</strong></td><td>{_h(v)}</td></tr>'
            html += '</table>'

        return html if html else "<p>No backtest data available</p>"

    def build_detail_section(cls, detail: dict) -> str:
        """构建 ETF 详情章节"""
        if not detail:
            return cls.build_abstract("暂无详情数据。")

        name = detail.get("name", detail.get("code", "ETF"))
        parts = [cls.build_abstract(f"{name} 的综合分析详情，涵盖评分因子分解、行业对比与关键指标。")]

        info = detail.get("info", {})
        if info:
            parts.append(cls.build_metrics_grid([
                {"label": "代码", "value": info.get("code", "—")},
                {"label": "名称", "value": info.get("name", "—")},
                {"label": "行业", "value": info.get("industry", "—")},
                {"label": "最新价", "value": _fmt_num(info.get("price"), 3)},
                {"label": "当日收益%", "value": _fmt_pct(info.get("change_pct")), "color": _pct_color(info.get("change_pct"))},
                {"label": "综合评分", "value": _fmt_num(info.get("total_score"), 1)},
            ]))

        # 因子分解雷达图
        factors = detail.get("factors", {})
        if factors:
            radar_names = list(factors.keys())
            radar_values = [float(v) if v is not None else 0 for v in factors.values()]
            radar_option = {
                "title": {"text": "评分因子分解", "left": "center", "textStyle": {"fontSize": 14, "color": "#1a365d"}},
                "tooltip": {},
                "radar": {
                    "indicator": [{"name": n, "max": 100} for n in radar_names],
                    "shape": "polygon", "splitNumber": 5,
                },
                "series": [{
                    "type": "radar",
                    "data": [{"value": radar_values, "name": "因子得分",
                               "areaStyle": {"opacity": 0.2}, "lineStyle": {"width": 2}}]
                }]
            }
            parts.append(cls.build_chart("detail-radar", radar_option, "360px"))

        return "\n".join(parts)

    @classmethod
    def build_fund_flow_section(cls, flow_data: list[dict]) -> str:
        """构建资金流向章节"""
        if not flow_data:
            return cls.build_abstract("暂无资金流向数据。")

        parts = [cls.build_abstract("行业板块资金流向统计，展示主力资金进出态势。")]

        headers = ["行业/板块", "涨跌幅%", "主力净流入", "超大单净流入", "大单净流入"]
        rows = []
        for f in flow_data[:20]:
            rows.append([
                f.get("name", f.get("板块", "")),
                _fmt_pct(f.get("change_pct")),
                _fmt_amt(f.get("main_net")),
                _fmt_amt(f.get("huge_net")),
                _fmt_amt(f.get("big_net")),
            ])
        parts.append(cls.build_table(headers, rows, highlight_cols={1: "up", 2: "up"}))
        return "\n".join(parts)


# ========== 格式化工具函数 ==========

def _safe_pct(v) -> float:
    try:
        return float(str(v).replace("%", "").replace("+", "").replace("—", "0").strip() or 0)
    except (ValueError, TypeError):
        return 0.0


def _fmt_pct(v) -> str:
    if v is None:
        return "—"
    try:
        f = float(v)
        sign = "+" if f > 0 else ""
        return f"{sign}{f:.2f}%"
    except (TypeError, ValueError):
        return "—"


def _fmt_amt(v) -> str:
    if v is None:
        return "—"
    try:
        f = float(v)
        if abs(f) >= 1e8:
            return f"{f/1e8:.2f}亿"
        elif abs(f) >= 1e4:
            return f"{f/1e4:.0f}万"
        else:
            return f"{f:.0f}"
    except (TypeError, ValueError):
        return "—"


def _fmt_num(v, digits: int = 2) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.{digits}f}"
    except (TypeError, ValueError):
        return "—"


def _pct_color(v) -> str:
    try:
        f = float(v)
        return "var(--c-danger)" if f > 0 else "var(--c-success)" if f < 0 else "var(--c-primary)"
    except (TypeError, ValueError):
        return "var(--c-primary)"
