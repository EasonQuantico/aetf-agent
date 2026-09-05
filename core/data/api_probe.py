"""金融数据 API 主动探测与使用限制清单

为监控看板提供两类信息:
1. 主动探测(probe): 对每个外部数据源发一次最小请求(单次, 硬超时),
   返回 ok / degraded / down / not_configured 与延迟。
2. 限制清单(limits): 各数据源的使用限制(频率/反爬/认证要求),
   来源为公开资料与社区实测(2026-09 调研), 供看板展示与容量规划。

安全说明: 除悟道 MCP(凭证 WUDAO_API_KEY, 仅走 Header)外, 全部为
无凭证公开端点; 探测不携带任何密钥, 错误信息经截断清洗。
"""

import os
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests
from loguru import logger

# 与 provider.py 一致: 绕过系统/环境代理直连, 探测真实可达性
# (否则 Windows 注册表代理会让探测误报 ProxyError)
os.environ["NO_PROXY"] = "*"

# 单个探测的硬超时(秒)
PROBE_TIMEOUT = 6.0
# 全部探测的总预算(秒)
TOTAL_BUDGET = 12.0
# 探测结果缓存(秒) — 避免看板频繁刷新时打外部接口
CACHE_TTL = 30.0

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# ---------------------------------------------------------------------------
# 使用限制清单(静态, 随探测结果一并返回)
# key 需与探测函数一一对应
# ---------------------------------------------------------------------------
API_LIMITS: Dict[str, Dict[str, str]] = {
    "tencent_quote": {
        "auth": "无需凭证",
        "limits": "批量行情单次约 ≤60 只；无官方 QPS 承诺，社区建议温和频率",
        "detail": "返回 GBK 文本，~ 分隔字段；含市盈率/市值等扩展字段",
    },
    "tencent_kline": {
        "auth": "无需凭证",
        "limits": "连续 5000+ 次后返回空响应（限流非封禁，降速即可恢复）",
        "detail": "支持前复权 qfq；被限时可切新浪 K 线（不复权）",
    },
    "tencent_search": {
        "auth": "无需凭证",
        "limits": "免费接口，无公开量化配额，建议常规频率使用",
        "detail": "智能搜索（代码/名称联想），GBK 编码",
    },
    "eastmoney": {
        "auth": "无需凭证（需 Referer: quote.eastmoney.com）",
        "limits": "必须串行，间隔 ≥1s+抖动（QPS≤2），批量建议 1.5~2s；高频并发触发 rc:102/RemoteDisconnected，极端高频（数万次/小时）可 IP 封禁 20+ 小时",
        "detail": "不同子域独立 WAF（push2 被封不影响 datacenter-web）；本项目已配 push2his/push2/82.push2 多端点 fallback",
    },
    "sina": {
        "auth": "无需凭证（2022 起必须 Referer: finance.sina.com.cn，否则 403）",
        "limits": "实测单 IP >50 次/分钟可能临时封禁（5 分钟~24 小时）；竞价(9:15-9:25)与尾盘(14:30-15:00)阈值更低",
        "detail": "GBK 编码需手动指定；批量单次可数百只代码",
    },
    "akshare": {
        "auth": "无需凭证",
        "limits": "无官方配额；限制取决于上游站点（东财/新浪/同花顺），继承其反爬策略",
        "detail": "开源爬虫库，升级可能随上游页面改版失效",
    },
    "wudao": {
        "auth": "Bearer Token（WUDAO_API_KEY，仅 Header 传输）",
        "limits": "商业 MCP 服务，按套餐配额；客户端已内置 429 限流识别与重试",
        "detail": "未配置凭证时功能自动禁用（不算故障）",
    },
}

# 项目侧统一节流（展示用）
PROJECT_THROTTLE = {
    "pool_rate_limit": "数据池层 1.0s/次 + 批间 5s（PoolConfig）",
    "prefetch_backoff": "预取层调用间随机退避",
    "quick_fail": "快速失败护栏：120s 全局预算 + 连续 5 次失败熔断",
    "stock_quotes": "行情补齐 150s 预算 + 连续 8 次熔断",
}


def _clean_error(exc: BaseException) -> str:
    """错误信息清洗: 截断 + 去除潜在敏感查询串"""
    msg = f"{type(exc).__name__}: {exc}"
    msg = re.sub(r"[?&](token|api_key|key|sig)=[^&\s]+", r"\1=***", msg, flags=re.I)
    return msg[:160]


def _classify(latency_ms: float) -> str:
    if latency_ms < 2500:
        return "ok"
    return "degraded"


# ---------------------------------------------------------------------------
# 各数据源探测函数 — 每个只发一次最小请求
# ---------------------------------------------------------------------------

def _probe_tencent_quote() -> Dict[str, Any]:
    r = requests.get("https://qt.gtimg.cn/q=sh600036",
                     timeout=PROBE_TIMEOUT, headers={"User-Agent": _UA})
    r.encoding = "gbk"
    ok = r.status_code == 200 and "v_sh600036=" in r.text and '"' in r.text.split("=", 1)[1]
    if not ok:
        raise RuntimeError(f"HTTP {r.status_code} 或响应体异常")
    return {"sample": "sh600036 实时行情"}


def _probe_tencent_kline() -> Dict[str, Any]:
    r = requests.get(
        "https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh600036,day,,,5,qfq",
        timeout=PROBE_TIMEOUT, headers={"User-Agent": _UA})
    data = r.json()
    node = data.get("data", {}).get("sh600036", {})
    bars = node.get("qfqday") or node.get("day") or []
    if r.status_code != 200 or data.get("code") != 0 or not bars:
        raise RuntimeError(f"HTTP {r.status_code} 或 K 线数据为空")
    return {"sample": f"sh600036 日K {len(bars)} 根"}


def _probe_tencent_search() -> Dict[str, Any]:
    r = requests.get("https://smartbox.gtimg.cn/s3/",
                     params={"v": 2, "q": "600036", "t": "all"},
                     timeout=PROBE_TIMEOUT, headers={"User-Agent": _UA})
    r.encoding = "gbk"
    if r.status_code != 200 or not r.text.strip():
        raise RuntimeError(f"HTTP {r.status_code} 或响应体为空")
    return {"sample": "证券智能搜索"}


def _probe_eastmoney() -> Dict[str, Any]:
    # 与项目 provider.py 相同端点族 + 多端点 fallback, 最小参数单根 K 线
    last_err: Optional[Exception] = None
    for host in ("push2his.eastmoney.com", "push2.eastmoney.com",
                 "82.push2.eastmoney.com"):
        try:
            r = requests.get(
                f"https://{host}/api/qt/stock/kline/get",
                params={
                    "secid": "1.600036", "klt": 101, "fqt": 1, "lmt": 1,
                    "end": "20500101",
                    "fields1": "f1,f2,f3", "fields2": "f51,f52,f53",
                },
                timeout=4.0,
                headers={"User-Agent": _UA,
                         "Referer": "https://quote.eastmoney.com/"})
            data = r.json()
            klines = (data.get("data") or {}).get("klines") or []
            if r.status_code == 200 and klines:
                return {"sample": f"600036 日K {len(klines)} 根 ({host.split('.')[0]})"}
            last_err = RuntimeError(f"{host}: HTTP {r.status_code} klines 空(疑似限流)")
        except Exception as e:  # noqa: BLE001 — 尝试下一个端点
            last_err = e
    raise last_err or RuntimeError("全部东财端点失败")


def _probe_sina() -> Dict[str, Any]:
    r = requests.get("https://hq.sinajs.cn/list=sh600036",
                     timeout=PROBE_TIMEOUT,
                     headers={"User-Agent": _UA,
                              "Referer": "https://finance.sina.com.cn/"})
    r.encoding = "gbk"
    body = r.text
    # 新浪变量名格式: var hq_str_sh600036="..." (注意不是腾讯的 v_sh600036)
    if r.status_code != 200 or "hq_str_sh600036" not in body:
        raise RuntimeError(f"HTTP {r.status_code} 或缺少 Referer 被拒")
    quote = body.split('"', 2)[1] if body.count('"') >= 2 else ""
    if not quote.strip():
        raise RuntimeError("行情字段为空")
    return {"sample": "sh600036 实时行情"}


def _probe_wudao() -> Dict[str, Any]:
    import os
    api_key = os.getenv("WUDAO_API_KEY", "").strip()
    if not api_key:
        return {"status": "not_configured", "latency_ms": 0, "error": None,
                "sample": "WUDAO_API_KEY 未配置, 功能禁用"}
    from core.data.wudao.client import WudaoMCPClient
    client = WudaoMCPClient(api_key=api_key, timeout=int(PROBE_TIMEOUT), max_retries=1)
    tools = client.list_tools()
    if not tools:
        raise RuntimeError("tools/list 返回空")
    return {"sample": f"MCP 工具 {len(tools)} 个"}


# 探测注册表: key → (名称, 用途, 函数)
PROBES: List[Dict[str, Any]] = [
    {"key": "tencent_quote", "name": "腾讯行情", "purpose": "A股/港股/美股实时行情",
     "fn": _probe_tencent_quote},
    {"key": "tencent_kline", "name": "腾讯K线", "purpose": "历史K线(前复权)",
     "fn": _probe_tencent_kline},
    {"key": "tencent_search", "name": "腾讯搜索", "purpose": "证券代码/名称智能搜索",
     "fn": _probe_tencent_search},
    {"key": "eastmoney", "name": "东方财富", "purpose": "行情/K线/资金流(主力源)",
     "fn": _probe_eastmoney},
    {"key": "sina", "name": "新浪财经", "purpose": "实时行情(降级备源)",
     "fn": _probe_sina},
    {"key": "akshare", "name": "akshare", "purpose": "ETF行情/持仓/指标(上游封装)",
     "fn": None},  # 无独立端点, 仅被动统计
    {"key": "wudao", "name": "悟道MCP", "purpose": "AI 数据增强(可选)",
     "fn": _probe_wudao},
]


def _run_one(probe: Dict[str, Any]) -> Dict[str, Any]:
    key, name, purpose, fn = probe["key"], probe["name"], probe["purpose"], probe["fn"]
    result: Dict[str, Any] = {
        "key": key, "name": name, "purpose": purpose,
        "status": "unknown", "latency_ms": None, "error": None,
        "sample": None, "auth": API_LIMITS.get(key, {}).get("auth", "无需凭证"),
        "limits": API_LIMITS.get(key, {}).get("limits", ""),
        "detail": API_LIMITS.get(key, {}).get("detail", ""),
    }
    if fn is None:
        result["status"] = "passive_only"
        result["sample"] = "上游封装, 无独立探测端点"
        return result
    started = time.perf_counter()
    try:
        extra = fn()
        latency = (time.perf_counter() - started) * 1000
        result["latency_ms"] = round(latency, 1)
        result["status"] = extra.pop("status", _classify(latency))
        result.update(extra)
    except Exception as e:  # noqa: BLE001
        latency = (time.perf_counter() - started) * 1000
        result["latency_ms"] = round(latency, 1)
        result["status"] = "down"
        result["error"] = _clean_error(e)
    return result


# 模块级缓存
_last_result: Optional[Dict[str, Any]] = None
_last_ts: float = 0.0


def run_all_probes(force: bool = False) -> Dict[str, Any]:
    """并发执行全部探测(线程池, 总预算保护), 返回看板数据。

    Args:
        force: True 时绕过 30s 结果缓存
    """
    global _last_result, _last_ts
    now = time.time()
    if (not force and _last_result is not None
            and now - _last_ts < CACHE_TTL):
        cached = dict(_last_result)
        cached["cached"] = True
        return cached

    started = time.time()
    results: List[Dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=len(PROBES)) as pool:
        futures = {pool.submit(_run_one, p): p["key"] for p in PROBES}
        pending = dict(futures)
        try:
            for fut in as_completed(futures, timeout=TOTAL_BUDGET):
                key = futures[fut]
                pending.pop(fut, None)
                try:
                    results.append(fut.result())
                except Exception as e:  # noqa: BLE001 — 线程内异常
                    results.append({
                        "key": key, "name": key, "purpose": "",
                        "status": "down", "latency_ms": None,
                        "error": _clean_error(e), "sample": None,
                        "auth": API_LIMITS.get(key, {}).get("auth", ""),
                        "limits": API_LIMITS.get(key, {}).get("limits", ""),
                        "detail": API_LIMITS.get(key, {}).get("detail", ""),
                    })
        except TimeoutError:
            pass
        # 总预算耗尽仍未完成的探测: 标记 down, 不静默丢失
        for fut, key in pending.items():
            fut.cancel()
            results.append({
                "key": key, "name": key, "purpose": "",
                "status": "down", "latency_ms": None,
                "error": f"探测超总预算 {TOTAL_BUDGET}s 未完成", "sample": None,
                "auth": API_LIMITS.get(key, {}).get("auth", ""),
                "limits": API_LIMITS.get(key, {}).get("limits", ""),
                "detail": API_LIMITS.get(key, {}).get("detail", ""),
            })

    # 按 PROBES 注册顺序输出, 便于前端稳定渲染
    order = {p["key"]: i for i, p in enumerate(PROBES)}
    results.sort(key=lambda r: order.get(r["key"], 99))

    elapsed = round(time.time() - started, 2)
    summary = {
        "total": len(results),
        "ok": sum(1 for r in results if r["status"] == "ok"),
        "degraded": sum(1 for r in results if r["status"] == "degraded"),
        "down": sum(1 for r in results if r["status"] == "down"),
        "not_configured": sum(1 for r in results if r["status"] == "not_configured"),
        "passive_only": sum(1 for r in results if r["status"] == "passive_only"),
        "probe_elapsed_s": elapsed,
    }
    payload = {
        "summary": summary,
        "sources": results,
        "project_throttle": PROJECT_THROTTLE,
        "checked_at": datetime.now().isoformat(),
        "cached": False,
    }
    _last_result = payload
    _last_ts = time.time()
    logger.info(f"API 探测完成: {summary} ({elapsed}s)")
    return payload


# 被动统计族映射: probe key → health_monitor 数据源名前缀
_PASSIVE_FAMILY = {
    "tencent_quote": ("tencent",),
    "tencent_kline": ("tencent",),
    "tencent_search": ("tencent",),
    "eastmoney": ("eastmoney",),
    "sina": ("sina",),
    "akshare": ("akshare",),
    "wudao": ("wudao",),
}


def attach_passive_stats(payload: Dict[str, Any]) -> Dict[str, Any]:
    """把 DataHealthMonitor 的被动统计按数据源族聚合, 附加到探测结果。"""
    try:
        from core.data.health_monitor import get_health_monitor
        monitor = get_health_monitor()
        all_stats = monitor.get_all_stats()
        for src in payload["sources"]:
            prefixes = _PASSIVE_FAMILY.get(src["key"], ())
            family = [s for name, s in all_stats.items()
                      if name.startswith(prefixes)]
            total = sum(s.total_requests for s in family)
            ok = sum(s.success_count for s in family)
            fails = sum(s.failure_count for s in family)
            src["passive"] = {
                "total_requests": total,
                "success_rate": round(ok / total * 100, 1) if total else None,
                "failure_count": fails,
                "avg_response_ms": round(
                    sum(s.total_time for s in family) / ok * 1000, 1) if ok else None,
                "last_error": next(
                    (s.last_error for s in family if s.last_error), None),
            }
    except Exception as e:  # noqa: BLE001 — 被动统计失败不影响探测结果
        logger.warning(f"聚合被动统计失败: {e}")
    return payload
