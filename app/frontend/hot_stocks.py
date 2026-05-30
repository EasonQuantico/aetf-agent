# -*- coding: utf-8 -*-
"""热门选股 - ETF 持仓穿透分析

核心逻辑:
1. 按行业/赛道/全ETF筛选，按最近交易日收益排行取 Top N ETF
2. 穿透 ETF 持仓，统计个股跨 ETF 重复出现频次
3. 按频次 + 30/15/7/当日收益排行个股
4. 分析行业、赛道占比
5. 绘制前20个股近30日收益曲线 + 资金流向图
"""

import sys
from pathlib import Path

_PROJECT_ROOT = str(Path(__file__).resolve().parent.parent.parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import streamlit as st
import pandas as pd
import numpy as np
from loguru import logger
from collections import Counter, defaultdict
from datetime import datetime

from core.data.etf_pool.classifier import INDUSTRIES, INDUSTRY_CATEGORIES, classify_etf
from core.data.astock.provider import get_data_provider, _BUILTIN_ETF_POOL


# ===== 格式化 =====

# ===== 行标注颜色 =====
_T0_KEYWORDS = ["T+0", "t+0", "债券", "债", "货基", "货币", "添益", "理财",
                 "黄金", "恒生", "港股通", "跨境", "H股",
                 "恒指", "纳指", "标普", "日经", "德国",
                 "短债", "国债", "地债", "政金", "美股"]
_ST_KEYWORDS = ["ST", "*ST", "S*ST", "SST"]

def _row_style(code, name):
    """返回行背景色 CSS: ST红/科创绿/港股黄/T+0蓝"""
    code = str(code).strip()
    name = str(name).upper()
    if any(kw in name for kw in _ST_KEYWORDS):
        return "background:rgba(192,57,43,0.12);"
    if code.startswith("688"):
        return "background:rgba(39,174,96,0.12);"
    if len(code) == 5:
        return "background:rgba(212,160,23,0.12);"
    if any(kw in name for kw in _T0_KEYWORDS):
        return "background:rgba(52,100,180,0.12);"
    return ""

def _row_tag(code, name):
    """返回标签文字"""
    code = str(code).strip()
    name_up = str(name).upper()
    tags = []
    if any(kw in name_up for kw in _ST_KEYWORDS):
        tags.append("ST")
    if code.startswith("688"):
        tags.append("科创")
    if len(code) == 5:
        tags.append("港")
    if any(kw in name for kw in _T0_KEYWORDS):
        tags.append("T+0")
    return "/".join(tags) if tags else ""

def _tag_color(code, name):
    code = str(code).strip()
    name_up = str(name).upper()
    if any(kw in name_up for kw in _ST_KEYWORDS):
        return "#c0392b"
    if code.startswith("688"):
        return "#27ae60"
    if len(code) == 5:
        return "#d4a017"
    if any(kw in name for kw in _T0_KEYWORDS):
        return "#3464b4"
    return "#8a8a9a"


def _f(v, fmt="pct"):
    if v is None: return "\u2014"
    try:
        v = float(v)
        if fmt == "pct": return f"{v:+.2f}%"
        if fmt == "money":
            if abs(v) >= 1e8: return f"{v/1e8:.2f}\u4ebf"
            if abs(v) >= 1e4: return f"{v/1e4:.0f}\u4e07"
            return f"{v:.0f}"
        if fmt == "price": return f"{v:.3f}" if v > 0 else "\u2014"
        return f"{v:.2f}"
    except: return "\u2014"


def _score_color(s):
    if s >= 70: return "#27ae60"
    if s >= 55: return "#27ae60"
    if s >= 45: return "#8a8a9a"
    if s >= 35: return "#d4a017"
    return "#c0392b"


def _calc_stock_score(freq, ret7, ret30, main_net):
    s = 40 + freq * 8
    if ret7 is not None:
        try:
            v = float(ret7)
            s += 12 if v > 5 else 6 if v > 0 else -4 if v > -5 else -10
        except: pass
    if ret30 is not None:
        try:
            v = float(ret30)
            s += 10 if v > 10 else 5 if v > 0 else -5 if v > -10 else -8
        except: pass
    if main_net is not None:
        try:
            v = float(main_net)
            s += 8 if v > 1e8 else 3 if v > 0 else -3 if v > -1e8 else -6
        except: pass
    return max(0, min(100, s))



def _calculate_stock_score(stock: dict) -> float:
    "计算个股综合评分 (0-100)"
    freq = stock.get("freq", 0) or 0
    ret7 = stock.get("return_7d")
    ret30 = stock.get("return_30d")
    main_net = stock.get("main_net_inflow")
    pe = stock.get("pe_ttm")
    pb = stock.get("pb")
    s = 40 + min(freq, 10) * 4
    if ret7 is not None:
        try:
            v = float(ret7)
            s += 12 if v > 5 else 6 if v > 0 else -4 if v > -5 else -10
        except (ValueError, TypeError): pass
    if ret30 is not None:
        try:
            v = float(ret30)
            s += 10 if v > 10 else 5 if v > 0 else -5 if v > -10 else -8
        except (ValueError, TypeError): pass
    if main_net is not None:
        try:
            v = float(main_net)
            s += 8 if v > 1e8 else 3 if v > 0 else -3 if v > -1e8 else -6
        except (ValueError, TypeError): pass
    if pe is not None:
        try:
            pe_v = float(pe)
            if pe_v > 200 or pe_v < 0: s -= 5
            elif pe_v > 100: s -= 3
        except (ValueError, TypeError): pass
    if pb is not None:
        try:
            pb_v = float(pb)
            if pb_v > 10: s -= 3
        except (ValueError, TypeError): pass
    return max(0, min(100, round(s, 1)))


def _calculate_sentiment(stock: dict) -> str:
    "计算情绪: 看多/看空/中性"
    score = 0
    net = stock.get("main_net_inflow")
    if net is not None:
        try:
            v = float(net)
            if v > 5e7: score += 2
            elif v > 0: score += 1
            elif v < -5e7: score -= 2
            elif v < 0: score -= 1
        except (ValueError, TypeError): pass
    chg = stock.get("change_pct")
    if chg is not None:
        try:
            v = float(chg)
            if v > 3: score += 2
            elif v > 0: score += 1
            elif v < -3: score -= 2
            elif v < 0: score -= 1
        except (ValueError, TypeError): pass
    ret7 = stock.get("return_7d")
    if ret7 is not None:
        try:
            v = float(ret7)
            if v > 5: score += 2
            elif v > 0: score += 1
            elif v < -5: score -= 2
            elif v < 0: score -= 1
        except (ValueError, TypeError): pass
    if score >= 4: return "\u770b\u591a"
    elif score <= -3: return "\u770b\u7a7a"
    return "\u4e2d\u6027"


def _sentiment_color(sentiment: str) -> str:
    "返回情绪对应颜色"
    if sentiment == "\u770b\u591a": return "#38a169"
    elif sentiment == "\u770b\u7a7a": return "#e53e3e"
    elif sentiment == "\u4e2d\u6027": return "#d69e2e"
    return "#718096"

# ===== 主入口 =====

def _fetch_hist_em(code):
    """东财历史K线"""
    import akshare as ak
    end_d = datetime.now().strftime("%Y%m%d")
    start_d = (datetime.now() - __import__("datetime").timedelta(days=60)).strftime("%Y%m%d")
    df = ak.stock_zh_a_hist(symbol=code, period="daily", start_date=start_d, end_date=end_d, adjust="qfq")
    if df is not None and not df.empty:
        col_map = {"日期": "date", "收盘": "close", "开盘": "open", "最高": "high", "最低": "low", "成交额": "amount"}
        df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df = df.dropna(subset=["date"]).sort_values("date").tail(30)
        return df
    return None

def _fetch_hist_sina(code):
    """新浪历史K线 (备用)"""
    import akshare as ak
    symbol = f"sh{code}" if code.startswith(("6", "5")) else f"sz{code}"
    end_d = datetime.now().strftime("%Y%m%d")
    start_d = (datetime.now() - __import__("datetime").timedelta(days=60)).strftime("%Y%m%d")
    df = ak.stock_zh_a_hist_tx(symbol=symbol, start_date=start_d, end_date=end_d, adjust="qfq")
    if df is not None and not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date"]).sort_values("date").tail(30)
        return df
    return None


def render_hot_stocks():
    st.markdown("""
    <h1 style="font-family:'Noto Serif SC',serif;font-weight:900;font-size:2.2rem;
        border-bottom:3px solid #1a1a2e;padding-bottom:12px;margin-bottom:8px;">
        热门选股
    </h1>
    <p style="font-family:'Inter',sans-serif;font-size:0.82rem;color:#8a8a9a;margin-bottom:24px;">
        ETF 持仓穿透 - 筛选行业/赛道ETF - 按收益排行 - 穿透持仓统计个股频次 - 缺失数据标注 "\u2014"
    </p>
    """, unsafe_allow_html=True)

    provider = get_data_provider()

    # ===== 侧边栏 =====
    with st.sidebar:
        st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">选股范围</h3>', unsafe_allow_html=True)

        scope = st.radio("筛选模式", ["\U0001f4ca 行业板块", "\U0001f310 全ETF"], key="hs_scope", label_visibility="collapsed")

        sectors = []
        sub_sectors = []
        if "行业" in scope:
            sectors = st.multiselect("行业板块", INDUSTRIES, default=INDUSTRIES[:4], key="hs_sectors")
            avail_subs = []
            for sec in sectors:
                avail_subs.extend(INDUSTRY_CATEGORIES.get(sec, []))
            sub_sectors = st.multiselect("细分赛道 (可选)", avail_subs, default=[], key="hs_subs",
                                          help="不选则显示该行业下所有赛道")

        st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;margin-top:16px;">分析参数</h3>', unsafe_allow_html=True)

        etf_top_n = st.slider("ETF Top N (按当日收益)", 10, 100, 30, step=5, key="hs_etf_n")
        stock_top_n = st.slider("个股显示数", 10, 100, 30, step=5, key="hs_stock_n")
        min_freq = st.slider("最低频次", 1, 10, 2, key="hs_min_freq")

        st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)
        run_btn = st.button("\u25b6 开始分析", type="primary", use_container_width=True, key="hs_run")

    # ===== 欢迎 =====
    if not run_btn and "hs_result" not in st.session_state:
        st.markdown("""
        <div style="background:#f5f3ef;border-left:4px solid #c0392b;padding:20px 24px;margin:16px 0;">
            <strong style="font-family:'Noto Serif SC',serif;font-size:1.05rem;">操作流程</strong><br><br>
            <span style="font-family:Inter;font-size:0.85rem;line-height:2;">
                1. 选择行业板块 或 全ETF模式<br>
                2. 设置 ETF Top N (按最近交易日收益筛选前N只ETF)<br>
                3. 系统穿透这些ETF的持仓，统计个股出现频次<br>
                4. 按频次 + 30/15/7/当日收益排行个股<br>
                5. 绘制前20个股近30日收益曲线及资金流向图
            </span>
        </div>
        """, unsafe_allow_html=True)
        return

    # ===== 执行分析 =====
    if run_btn:
        _run_analysis(provider, scope, sectors, sub_sectors, etf_top_n, stock_top_n, min_freq)

    if "hs_result" in st.session_state:
        _render_all(st.session_state["hs_result"])


def _run_analysis(provider, scope, sectors, sub_sectors, etf_top_n, stock_top_n, min_freq):
    import time as _time
    from concurrent.futures import ThreadPoolExecutor, as_completed

    # ===== Step 1: 获取ETF行情 =====
    with st.spinner("Step 1/4: 获取ETF行情数据..."):
        spot_df = None
        try:
            spot_df = provider.get_etf_spot()
        except Exception as e:
            logger.error(f"get_etf_spot failed: {e}")

        if spot_df is None or spot_df.empty:
            st.error("无法获取ETF行情数据，请检查网络。数据源(新浪/东财/同花顺)均不可用。")
            return

    # ===== Step 2: 筛选 + 按收益排行取 Top N =====
    with st.spinner("Step 2/4: 筛选ETF并按收益排行..."):
        spot_df["code"] = spot_df["code"].astype(str).str.strip()
        spot_df["change_pct"] = pd.to_numeric(spot_df.get("change_pct"), errors="coerce")

        if "行业" in scope and sectors:
            builtin_pool = _BUILTIN_ETF_POOL if _BUILTIN_ETF_POOL else getattr(provider, '_BUILTIN_ETF_POOL', [])
            target_codes = set()
            etf_meta = {}
            for etf in builtin_pool:
                if etf.get("industry") not in sectors:
                    continue
                if sub_sectors and etf.get("sub_industry") not in sub_sectors:
                    continue
                target_codes.add(etf["code"])
                etf_meta[etf["code"]] = etf

            matched = spot_df[spot_df["code"].isin(target_codes)].copy()

            if len(matched) < 5:
                for _, row in spot_df.iterrows():
                    code = str(row.get("code", ""))
                    name = str(row.get("name", ""))
                    ind, sub = classify_etf(name, code)
                    if ind not in sectors:
                        continue
                    if sub_sectors and sub not in sub_sectors:
                        continue
                    if code not in target_codes:
                        target_codes.add(code)
                        etf_meta[code] = {"code": code, "name": name, "industry": ind, "sub_industry": sub}
                matched = spot_df[spot_df["code"].isin(target_codes)].copy()
        else:
            matched = spot_df.copy()
            etf_meta = {}
            for _, row in matched.iterrows():
                code = str(row.get("code", ""))
                name = str(row.get("name", ""))
                ind, sub = classify_etf(name, code)
                etf_meta[code] = {"code": code, "name": name, "industry": ind, "sub_industry": sub}

        matched = matched.dropna(subset=["change_pct"])
        matched = matched.sort_values("change_pct", ascending=False).head(etf_top_n)
        selected_etfs = matched.to_dict("records")

        if not selected_etfs:
            st.warning("未找到符合条件的ETF")
            return

    # 显示筛选结果
    st.success(f"Step 2/4 完成: 已筛选 {len(selected_etfs)} 只ETF，开始穿透持仓...")

    # ===== Step 3: 穿透持仓 (并行 + 超时) =====
    stock_freq = Counter()
    stock_from_etf = defaultdict(list)
    stock_basic = {}

    progress_bar = st.progress(0)
    status_text = st.empty()
    holdings_ok = 0
    holdings_fail = 0
    total_etfs = len(selected_etfs)

    def _fetch_one_holdings(etf_row):
        """单个ETF持仓获取(线程内执行)"""
        etf_code = str(etf_row.get("code", ""))
        etf_name = str(etf_row.get("name", ""))
        try:
            df = provider.get_etf_holdings(etf_code)
            if df is not None and not df.empty:
                return {"code": etf_code, "name": etf_name, "holdings": df, "ok": True}
        except Exception as e:
            logger.debug(f"holdings failed {etf_code}: {e}")
        return {"code": etf_code, "name": etf_name, "holdings": None, "ok": False}

    t0 = _time.time()
    completed = 0

    # 并行获取持仓 (最多4线程, 单个超时30s)
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_fetch_one_holdings, etf): etf for etf in selected_etfs}
        for future in as_completed(futures, timeout=300):
            completed += 1
            elapsed = _time.time() - t0
            eta = (elapsed / completed) * (total_etfs - completed) if completed > 0 else 0
            pct = completed / total_etfs

            try:
                res = future.result(timeout=1)
                etf_name = res.get("name", "")
                if res["ok"]:
                    holdings_ok += 1
                    h_df = res["holdings"]
                    etf_code = res["code"]
                    for _, h_row in h_df.iterrows():
                        scode = str(h_row.get("stock_code", "")).strip()
                        sname = str(h_row.get("stock_name", "")).strip()
                        if not scode or scode == "nan":
                            continue
                        stock_freq[scode] += 1
                        stock_from_etf[scode].append(etf_code)
                        if scode not in stock_basic:
                            stock_basic[scode] = {"stock_code": scode, "stock_name": sname, "from_etfs": []}
                    status_text.markdown(
                        f"<small style='color:#8a8a9a;'>📊 Step 3/4: {etf_name} ({completed}/{total_etfs}) | "
                        f"成功 {holdings_ok} | 已发现 {len(stock_freq)} 只个股 | "
                        f"耗时 {elapsed:.0f}s | 预计剩余 {eta:.0f}s</small>",
                        unsafe_allow_html=True
                    )
                else:
                    holdings_fail += 1
                    status_text.markdown(
                        f"<small style='color:#d4a017;'>⚠️ Step 3/4: {etf_name} 持仓获取失败 ({completed}/{total_etfs}) | "
                        f"成功 {holdings_ok} 失败 {holdings_fail} | "
                        f"耗时 {elapsed:.0f}s | 剩余 {eta:.0f}s</small>",
                        unsafe_allow_html=True
                    )
            except Exception as e:
                holdings_fail += 1
                logger.debug(f"holdings result error: {e}")

            progress_bar.progress(pct)

    progress_bar.progress(1.0)
    status_text.empty()

    # 持仓全部失败时的降级: 使用内置ETF池的行业分类推断
    if not stock_freq:
        st.warning(f"持仓穿透失败 ({holdings_ok}成功/{holdings_fail}失败)。将使用ETF行情数据直接排行。")
        # 降级模式: 直接用ETF本身的行情数据生成结果
        results = []
        for idx, etf_row in enumerate(selected_etfs):
            etf_code = str(etf_row.get("code", ""))
            etf_name = str(etf_row.get("name", ""))
            meta = etf_meta.get(etf_code, {})
            results.append({
                "stock_code": etf_code,
                "stock_name": etf_name,
                "freq": 1,
                "from_etfs": [etf_code],
                "return_30d": None,
                "return_15d": None,
                "return_7d": None,
                "return_today": _safe_float_val(etf_row.get("change_pct")),
                "last_close": _safe_float_val(etf_row.get("current_price")),
                "last_trade_date": None,
                "main_net_inflow": None,
                "inflow": None,
                "outflow": None,
                "industry": meta.get("industry", ""),
                "sub_industry": meta.get("sub_industry", ""),
                "score": 50,
            })
        results = results[:stock_top_n]
        st.session_state["hot_results"] = {"stocks": results, "total_etf": len(selected_etfs)}
        st.session_state["hs_result"] = {
            "results": results,
            "selected_etfs": selected_etfs,
            "etf_meta": etf_meta,
            "stock_freq": {},
            "holdings_ok": holdings_ok,
            "holdings_fail": holdings_fail,
            "data_ok": 0,
            "data_fail": 0,
            "total_stocks_found": len(selected_etfs),
            "scope": scope,
        }
        return

    # ===== Step 4: 获取个股收益 + 资金流 (并行 + 超时) =====
    top_stocks_codes = [code for code, freq in stock_freq.most_common() if freq >= min_freq]
    top_stocks_codes = top_stocks_codes[:200]

    results = []
    data_ok = 0
    data_fail = 0
    total_stocks = len(top_stocks_codes)

    progress_bar2 = st.progress(0)
    status_text2 = st.empty()
    completed2 = 0
    t1 = _time.time()

    # 预加载批量资金流向数据（避免并行时重复调用）
    st.info(f"Step 4/4: 正在获取 {total_stocks} 只个股数据...")
    with st.spinner("预加载资金流向数据（首次约15秒）..."):
        try:
            provider.get_stock_fund_flow_summary("600036")  # 触发批量数据加载
        except Exception:
            pass

    def _fetch_one_stock(scode):
        """单个股票数据获取(线程内执行)"""
        item = {
            "stock_code": scode,
            "stock_name": stock_basic.get(scode, {}).get("stock_name", scode),
            "freq": stock_freq[scode],
            "from_etfs": stock_from_etf.get(scode, []),
            "return_30d": None, "return_15d": None, "return_7d": None, "return_today": None,
            "last_close": None, "last_trade_date": None,
            "main_net_inflow": None, "inflow": None, "outflow": None,
            "industry": "", "sub_industry": "",
        }
        # 行业分类(从来源ETF推断)
        from_etfs = item["from_etfs"]
        if from_etfs:
            m = etf_meta.get(from_etfs[0], {})
            item["industry"] = m.get("industry", "")
            item["sub_industry"] = m.get("sub_industry", "")
        # 获取收益
        try:
            ret = provider.get_stock_period_returns(scode)
            if ret:
                item["return_30d"] = ret.get("return_30d")
                item["return_15d"] = ret.get("return_15d")
                item["return_7d"] = ret.get("return_7d")
                item["return_today"] = ret.get("return_today")
                item["last_close"] = ret.get("last_close")
                item["last_trade_date"] = ret.get("last_trade_date")
        except Exception as e:
            logger.debug(f"returns failed {scode}: {e}")
        # 获取资金流
        try:
            fund = provider.get_stock_fund_flow_summary(scode)
            if fund:
                item["main_net_inflow"] = fund.get("main_net")
                item["inflow"] = fund.get("inflow")
                item["outflow"] = fund.get("outflow")
        except Exception:
            pass
        item["score"] = _calc_stock_score(item["freq"], item["return_7d"], item["return_30d"], item["main_net_inflow"])
        return item

    # 并行获取个股数据 (最多6线程)
    with ThreadPoolExecutor(max_workers=6) as pool:
        futures = {pool.submit(_fetch_one_stock, code): code for code in top_stocks_codes}
        for future in as_completed(futures, timeout=600):
            completed2 += 1
            elapsed = _time.time() - t1
            eta = (elapsed / completed2) * (total_stocks - completed2) if completed2 > 0 else 0
            pct = completed2 / total_stocks

            try:
                item = future.result(timeout=1)
                has_data = item.get("return_30d") is not None or item.get("last_close") is not None
                if has_data:
                    data_ok += 1
                else:
                    data_fail += 1
                results.append(item)

                scode = item["stock_code"]
                sname = item.get("stock_name", "")[:6]
                status_text2.markdown(
                    f"<small style='color:#8a8a9a;'>📊 Step 4/4: {sname}({scode}) | "
                    f"收益{'✓' if item.get('return_30d') is not None else '—'} | "
                    f"资金{'✓' if item.get('main_net_inflow') is not None else '—'} | "
                    f"({completed2}/{total_stocks}) 有效{data_ok} 缺失{data_fail} | "
                    f"耗时{elapsed:.0f}s 剩余{eta:.0f}s</small>",
                    unsafe_allow_html=True
                )
            except Exception as e:
                data_fail += 1
                scode = futures[future]
                results.append({
                    "stock_code": scode, "stock_name": stock_basic.get(scode, {}).get("stock_name", scode),
                    "freq": stock_freq.get(scode, 0), "from_etfs": stock_from_etf.get(scode, []),
                    "return_30d": None, "return_15d": None, "return_7d": None, "return_today": None,
                    "last_close": None, "last_trade_date": None,
                    "main_net_inflow": None, "inflow": None, "outflow": None,
                    "industry": "", "sub_industry": "", "score": 0,
                })

            progress_bar2.progress(pct)

    progress_bar2.progress(1.0)
    status_text2.empty()

    # 排序: 先按频次降序，同频次按30日收益降序
    results.sort(key=lambda x: (x["freq"], x.get("return_30d") or -999), reverse=True)
    results = results[:stock_top_n]

    # 保存结果
    st.session_state["hot_results"] = {"stocks": results, "total_etf": len(selected_etfs)}
    st.session_state["hs_result"] = {
        "results": results,
        "selected_etfs": selected_etfs,
        "etf_meta": etf_meta,
        "stock_freq": dict(stock_freq),
        "holdings_ok": holdings_ok,
        "holdings_fail": holdings_fail,
        "data_ok": data_ok,
        "data_fail": data_fail,
        "total_stocks_found": len(stock_freq),
        "scope": scope,
    }


def _safe_float_val(val):
    """安全转浮点"""
    if val is None:
        return None
    try:
        v = float(val)
        return v if not pd.isna(v) else None
    except (ValueError, TypeError):
        return None
def _render_all(data):
    results = data["results"]
    selected_etfs = data["selected_etfs"]
    holdings_ok = data["holdings_ok"]
    holdings_fail = data["holdings_fail"]
    data_ok = data["data_ok"]
    data_fail = data["data_fail"]

    # ===== 概览 =====
    st.markdown('<h2 style="font-family:Noto Serif SC,serif;font-weight:700;font-size:1.5rem;border-bottom:1px solid #e8e5df;padding-bottom:8px;">分析结果</h2>', unsafe_allow_html=True)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("筛选ETF", f"{len(selected_etfs)}")
    c2.metric("穿透成功", f"{holdings_ok}", f"失败{holdings_fail}")
    c3.metric("发现个股", f"{data['total_stocks_found']}")
    c4.metric("入选个股", f"{len(results)}")
    c5.metric("收益数据", f"{data_ok}", f"缺失{data_fail}")

    # 数据完整性
    _render_completeness(results)

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    # ===== Tab布局 =====
    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "\U0001f4ca 个股排名",
        "\U0001f4c8 30日收益曲线",
        "\U0001f4b0 资金流向",
        "\U0001f3ed 行业赛道分布",
        "\U0001f4cb 筛选ETF明细",
    ])

    with tab1:
        _render_ranking(results)
    with tab2:
        _render_return_curves(results, data)
    with tab3:
        _render_fund_flow(results)
    with tab4:
        _render_distribution(results)
    with tab5:
        _render_etf_detail(selected_etfs, data["etf_meta"])

    # History + HTML Export
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    from app.frontend.inline_export import render_inline_export_buttons
    from core.export.report_generator import HTMLReportGenerator
    gen = HTMLReportGenerator()
    gen.add_section("热门选股", HTMLReportGenerator.build_hot_stocks_section(results))
    render_inline_export_buttons(
        module="hot_stocks",
        data={"stocks": results, "selected_etfs": selected_etfs, "etf_meta": data.get("etf_meta", {})},
        html_generator=gen,
        key_prefix="hs",
    )


def _render_completeness(results):
    total = len(results)
    if not total: return
    has_ret = sum(1 for r in results if r.get("return_30d") is not None)
    has_fund = sum(1 for r in results if r.get("main_net_inflow") is not None)
    has_close = sum(1 for r in results if r.get("last_close") is not None)
    st.markdown(f"""
    <div style="font-family:Inter;font-size:0.7rem;color:#8a8a9a;padding:8px 0;border-top:1px solid #e8e5df;display:flex;gap:20px;flex-wrap:wrap;">
        <span>\U0001f4cb 数据完整性</span>
        <span>价格 {has_close}/{total}</span>
        <span>收益 {has_ret}/{total}</span>
        <span>资金流 {has_fund}/{total}</span>
        <span style="color:#c0392b;font-style:italic;">缺失数据标记 "\u2014"</span>
    </div>
    """, unsafe_allow_html=True)



    # Color legend
    st.markdown("""
    <div style="font-family:Inter;font-size:0.72rem;color:#8a8a9a;padding:8px 0;display:flex;gap:16px;flex-wrap:wrap;">
        <span style="color:#c0392b;">● ST股 红色</span>
        <span style="color:#27ae60;">● 科创板 绿色</span>
        <span style="color:#d4a017;">● 港股 黄色</span>
        <span style="color:#3464b4;">● T+0 ETF 蓝色</span>
    </div>
    """, unsafe_allow_html=True)
def _render_ranking(results):
    st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">个股排名 - 按频次 + 收益</h3>', unsafe_allow_html=True)

    rows = []
    for r in results:
        s = r["score"]
        rows.append({
            "\u4ee3\u7801": r["stock_code"],
            "\u540d\u79f0": r["stock_name"],
            "ETF\u9891\u6b21": r["freq"],
            "\u8bc4\u5206": s,
            "\u73b0\u4ef7": _f(r.get("last_close"), "price"),
            "\u5f53\u65e5": _f(r.get("return_today"), "pct"),
            "7\u65e5": _f(r.get("return_7d"), "pct"),
            "15\u65e5": _f(r.get("return_15d"), "pct"),
            "30\u65e5": _f(r.get("return_30d"), "pct"),
            "\u4e3b\u529b\u51c0\u6d41\u5165": _f(r.get("main_net_inflow"), "money"),
            "\u884c\u4e1a": r.get("industry", ""),
            "\u8d5b\u9053": r.get("sub_industry", ""),
        })

    df = pd.DataFrame(rows)
    if not df.empty:
        def _rc(row):
            cd = str(row.get("代码","")); nm = str(row.get("名称",""))
            bg = _row_style(cd, nm)
            if bg: return [bg]*len(row)
            return [""]*len(row)
        styled = df.style.apply(_rc, axis=1)
        st.dataframe(styled, use_container_width=True, hide_index=True,
                     column_config={
                         "ETF频次": st.column_config.NumberColumn(format="%d"),
                         "评分": st.column_config.ProgressColumn(min_value=0, max_value=100, format="%d"),
                     })

def _render_return_curves(results, data):
    """绘制前20个股近30日收益曲线"""
    st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">前20个股近30日收益曲线</h3>', unsafe_allow_html=True)

    top20 = [r for r in results[:20] if r.get("return_30d") is not None]
    if not top20:
        st.info("暂无收益数据可供绘图")
        return

    import plotly.graph_objects as go
    provider = get_data_provider()

    fig = go.Figure()
    colors = ["#2d3142", "#c0392b", "#27ae60", "#d4a017", "#3464b4",
              "#8e44ad", "#e74c3c", "#3498db", "#e67e22", "#9b59b6",
              "#1abc9c", "#34495e", "#f39c12", "#d35400", "#2980b9",
              "#8b4513", "#556b2f", "#4a4a4a", "#708090", "#2e4053"]

    progress = st.progress(0)
    plotted = 0
    curve_errors = []

    for idx, stock in enumerate(top20):
        scode = stock["stock_code"]
        sname = stock["stock_name"][:6]
        progress.progress((idx + 1) / len(top20), text=f"绘制 {sname} 收益曲线...")

        hist = None
        # 多源尝试获取历史K线
        for src_name, fetch_fn in [
            ("东财", lambda: _fetch_hist_em(scode)),
            ("新浪", lambda: _fetch_hist_sina(scode)),
        ]:
            try:
                hist = fetch_fn()
                if hist is not None and len(hist) >= 5:
                    break
            except Exception as e:
                logger.debug(f"{src_name}获取失败 {scode}: {e}")
                hist = None

        if hist is not None and len(hist) >= 5:
            try:
                close = pd.to_numeric(hist["close"], errors="coerce").dropna()
                if len(close) >= 5:
                    base = close.iloc[0]
                    relative = ((close / base) - 1) * 100
                    fig.add_trace(go.Scatter(
                        x=list(range(len(relative))),
                        y=relative.values,
                        mode="lines",
                        name=f"{sname}({scode}) F{stock['freq']}",
                        line=dict(color=colors[plotted % len(colors)], width=1.5),
                    ))
                    plotted += 1
            except Exception as e:
                curve_errors.append(f"{scode}: {e}")
        else:
            curve_errors.append(f"{scode} 无法获取历史数据")

    progress.empty()

    if plotted == 0:
        st.markdown('<div style="font-family:Inter;font-size:0.82rem;color:#d4a017;font-style:italic;padding:12px 0;">⚠ 无法获取历史K线数据。可能原因: akshare 接口暂不可用或网络问题。</div>', unsafe_allow_html=True)
        if curve_errors:
            with st.expander("查看详细错误", expanded=False):
                for e in curve_errors[:10]:
                    st.text(e)
        return

    fig.add_hline(y=0, line_dash="dash", line_color="#8a8a9a", line_width=1)
    fig.update_layout(
        title=f"前{plotted}个股近30日相对收益曲线 (%)",
        xaxis_title="\u65e5\u671f", yaxis_title="\u76f8\u5bf9\u6536\u76ca(%)",
        height=550,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", color="#4a4a5a", size=11),
        legend=dict(font=dict(size=9), orientation="v", yanchor="top", y=1, xanchor="left", x=1.02),
    )
    st.plotly_chart(fig, use_container_width=True)


def _render_fund_flow(results):
    """资金流向图"""
    st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">资金流向分析</h3>', unsafe_allow_html=True)

    import plotly.graph_objects as go

    with_fund = [r for r in results if r.get("main_net_inflow") is not None]
    if not with_fund:
        st.markdown('<div style="font-family:Inter;font-size:0.78rem;color:#d4a017;font-style:italic;padding:8px 0;">\u26a0 暂无资金流向数据</div>', unsafe_allow_html=True)
        return

    # 汇总
    c1, c2, c3 = st.columns(3)
    total_net = sum(float(r.get("main_net_inflow", 0)) for r in with_fund)
    c1.metric("\u4e3b\u529b\u51c0\u6d41\u5165\u5408\u8ba1", _f(total_net, "money"))
    inflow_cnt = sum(1 for r in with_fund if float(r.get("main_net_inflow", 0)) > 0)
    c2.metric("\u4e3b\u529b\u51c0\u6d41\u5165\u4e2a\u80a1", f"{inflow_cnt}/{len(with_fund)}")
    avg_net = total_net / len(with_fund) if with_fund else 0
    c3.metric("\u5e73\u5747\u4e3b\u529b\u51c0\u6d41\u5165", _f(avg_net, "money"))

    # Top-20 柱状图
    top_fund = sorted(with_fund, key=lambda x: float(x.get("main_net_inflow", 0)), reverse=True)[:20]
    names = [f"{r['stock_name'][:6]}({r['stock_code']})" for r in top_fund]
    vals = [float(r.get("main_net_inflow", 0)) / 1e8 for r in top_fund]
    colors = ["#27ae60" if v > 0 else "#c0392b" for v in vals]

    fig = go.Figure()
    fig.add_trace(go.Bar(
        y=names, x=vals, orientation="h",
        marker_color=colors,
        text=[f"{v:+.2f}" for v in vals], textposition="auto",
        textfont=dict(family="JetBrains Mono", size=10),
    ))
    fig.update_layout(
        title="\u4e3b\u529b\u51c0\u6d41\u5165 Top-20 (\u4ebf\u5143)",
        height=max(450, len(top_fund) * 25), showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", color="#4a4a5a", size=11),
        margin=dict(l=130),
    )
    st.plotly_chart(fig, use_container_width=True)

    # 频次 vs 资金流散点
    fig2 = go.Figure()
    fig2.add_trace(go.Scatter(
        x=[r["freq"] for r in with_fund],
        y=[float(r.get("main_net_inflow", 0)) / 1e8 for r in with_fund],
        mode="markers+text",
        marker_size=10,
        marker_color=[float(r.get("return_7d") or 0) for r in with_fund],
        marker_colorscale=[[0, "#c0392b"], [0.5, "#8a8a9a"], [1, "#27ae60"]],
        marker_colorbar=dict(title="7\u65e5\u6536\u76ca%"),
        text=[r["stock_name"][:4] for r in with_fund],
        textposition="top center", textfont=dict(size=9),
    ))
    fig2.add_hline(y=0, line_dash="dash", line_color="#8a8a9a", line_width=1)
    fig2.update_layout(
        title="ETF\u9891\u6b21 vs \u4e3b\u529b\u51c0\u6d41\u5165 (\u989c\u8272=7\u65e5\u6536\u76ca)",
        xaxis_title="ETF\u51fa\u73b0\u9891\u6b21", yaxis_title="\u4e3b\u529b\u51c0\u6d41\u5165(\u4ebf\u5143)",
        height=450, showlegend=False,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter", color="#4a4a5a", size=11),
    )
    st.plotly_chart(fig2, use_container_width=True)


def _render_distribution(results):
    """行业赛道分布"""
    import plotly.graph_objects as go

    st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">行业赛道分布</h3>', unsafe_allow_html=True)

    c1, c2 = st.columns(2)

    with c1:
        ind_count = {}
        for r in results:
            ind = r.get("industry") or "\u672a\u5206\u7c7b"
            ind_count[ind] = ind_count.get(ind, 0) + 1
        if ind_count:
            colors_map = {"电子科技": "#3464b4", "医药医疗": "#27ae60", "高端制造": "#8e44ad",
                          "消费领域": "#d4a017", "能源板块": "#e74c3c", "周期板块": "#9b59b6",
                          "金融板块": "#3498db", "军工领域": "#e67e22"}
            fig = go.Figure(data=[go.Pie(
                labels=list(ind_count.keys()), values=list(ind_count.values()),
                hole=0.55, marker_colors=[colors_map.get(l, "#8a8a9a") for l in ind_count.keys()],
                textinfo="label+percent", textfont=dict(family="Inter", size=11),
            )])
            fig.update_layout(title="\u884c\u4e1a\u5206\u5e03", height=400,
                              paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig, use_container_width=True)

    with c2:
        sub_count = {}
        for r in results:
            sub = r.get("sub_industry") or "\u672a\u5206\u7c7b"
            sub_count[sub] = sub_count.get(sub, 0) + 1
        if sub_count:
            sorted_subs = sorted(sub_count.items(), key=lambda x: x[1], reverse=True)[:15]
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(
                x=[s[1] for s in sorted_subs], y=[s[0] for s in sorted_subs],
                orientation="h", marker_color="#1a1a2e",
                text=[s[1] for s in sorted_subs], textposition="auto",
                textfont=dict(family="JetBrains Mono", size=10),
            ))
            fig2.update_layout(title="\u8d5b\u9053\u5206\u5e03 Top-15",
                               height=400, showlegend=False,
                               paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                               font=dict(family="Inter", color="#4a4a5a", size=11),
                               margin=dict(l=120))
            st.plotly_chart(fig2, use_container_width=True)


def _render_etf_detail(selected_etfs, etf_meta):
    """筛选ETF明细"""
    st.markdown('<h3 style="font-family:Inter;font-size:0.7rem;font-weight:600;letter-spacing:0.12em;text-transform:uppercase;color:#8a8a9a;border-bottom:2px solid #c0392b;padding-bottom:6px;">筛选的ETF明细 (按当日收益排行)</h3>', unsafe_allow_html=True)

    rows = []
    for e in selected_etfs:
        code = str(e.get("code", ""))
        meta = etf_meta.get(code, {})
        rows.append({
            "\u4ee3\u7801": code,
            "\u540d\u79f0": e.get("name", ""),
            "标签": _row_tag(code, e.get("name", "")),
            "\u884c\u4e1a": meta.get("industry", ""),
            "\u8d5b\u9053": meta.get("sub_industry", ""),
            "\u73b0\u4ef7": _f(e.get("current_price"), "price"),
            "\u5f53\u65e5\u6da8\u8dcc": _f(e.get("change_pct"), "pct"),
            "\u6210\u4ea4\u989d": _f(e.get("amount"), "money"),
        })

    df = pd.DataFrame(rows)
    if not df.empty:
        def _etf_row_colors(row):
            code = str(row.get("代码", ""))
            name = str(row.get("名称", ""))
            n_up = name.upper()
            if any(k in n_up for k in ["ST"]): return ["background-color:rgba(192,57,43,0.12)"] * len(row)
            if code.startswith("688"): return ["background-color:rgba(39,174,96,0.12)"] * len(row)
            if len(code) == 5: return ["background-color:rgba(212,160,23,0.12)"] * len(row)
            if any(k in name for k in ["债", "货", "黄", "恒", "纳", "标", "跨"]):
                return ["background-color:rgba(52,100,180,0.12)"] * len(row)
            return [""] * len(row)
        def _erc(row):
            cd = str(row.get("代码","")); nm = str(row.get("名称",""))
            bg = _row_style(cd, nm)
            if bg: return [bg]*len(row)
            return [""]*len(row)
        st.dataframe(df.style.apply(_erc, axis=1), use_container_width=True, hide_index=True)
