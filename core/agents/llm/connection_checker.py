"""LLM 连接检查

在正式调用模型之前, 探测目标 provider 是否可达、凭证是否有效,
把"调用到一半才发现密钥填错"的试错成本前移。

设计原则
--------
1. **轻量**: 优先探测 `/models` 列表端点, 不消耗对话 token。
2. **快速失败**: 默认 10 秒超时, 短于正式调用, 保证界面响应。
3. **全程脱敏**: 返回值与日志中绝不出现明文凭证。
4. **不落盘**: 探测结果仅存在于内存, 不写入任何文件。

状态机
------
    missing_key   未配置凭证（本地部署的 ollama 除外）
    ok            连通且鉴权通过
    auth_failed   服务可达但凭证无效（401/403）
    unreachable   网络不可达 / DNS 失败 / 连接被拒
    timeout       探测超时
    error         其他异常（响应解析失败等）
"""

import time
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

from app.config.credentials import mask_key, resolve_api_key, sanitize_error
from app.config.settings import llm_config

# 探测超时（秒）: 短于正式调用, 保证前端快速得到反馈
PROBE_TIMEOUT = 10.0

# 各 provider 默认 API Base
_DEFAULT_BASE = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "mimo": "https://token-plan-cn.xiaomimimo.com/v1",
    "ollama": "http://localhost:11434",
}

# 使用 OpenAI 兼容协议（/models + Bearer 鉴权）的 provider
_OPENAI_COMPATIBLE = frozenset({"openai", "deepseek", "mimo"})


def _resolve_target(
    provider: Optional[str],
    api_key: Optional[str],
    api_base: Optional[str],
    model: Optional[str],
):
    """补全缺省参数, 得到完整的探测目标

    凭证来源遵循统一优先级: 显式传入 > 运行时注入 > 环境变量（默认禁用）
    注意: .env 文件不再是凭证来源, 未注入凭证时此处返回 None。
    """
    provider = provider or llm_config.provider

    if api_base is None:
        api_base = getattr(llm_config, f"{provider}_api_base", None) or _DEFAULT_BASE.get(provider, "")
    if model is None:
        model = getattr(llm_config, f"{provider}_model", None) or ""

    if api_key is None:
        # 不再从 llm_config(.env) 取凭证, 统一交由 resolve_api_key 按
        # 「运行时注入 > 环境变量(默认禁用)」解析
        api_key = resolve_api_key(provider)

    return provider, api_key, api_base, model


def _build_probe(provider: str, api_key: Optional[str], api_base: str):
    """构造探测请求（URL 与请求头）

    Returns:
        (url, headers)
    """
    base = (api_base or "").rstrip("/")

    if provider == "anthropic":
        return f"{base}/models", {
            "x-api-key": api_key or "",
            "anthropic-version": "2023-06-01",
        }

    if provider == "ollama":
        # 本地部署, 无需鉴权
        return f"{base}/api/tags", {}

    # OpenAI 兼容协议
    return f"{base}/models", {"Authorization": f"Bearer {api_key or ''}"}


def _build_chat_probe(provider: str, api_key: Optional[str], api_base: str, model: str):
    """构造极简对话探测（用于 /models 不可用时的降级判定）

    仅请求 1 个 token, 几乎不产生费用。
    """
    base = (api_base or "").rstrip("/")
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "hi"}],
        "max_tokens": 1,
    }
    if provider == "anthropic":
        return f"{base}/messages", {
            "x-api-key": api_key or "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }, payload
    return f"{base}/chat/completions", {
        "Authorization": f"Bearer {api_key or ''}",
        "content-type": "application/json",
    }, payload


def _skeleton(provider: str, model: str, api_base: str, api_key: Optional[str]) -> Dict[str, Any]:
    """构造结果骨架（所有字段均已脱敏）"""
    return {
        "ok": False,
        "status": "error",
        "provider": provider,
        "model": model,
        "base_url": api_base,
        "masked_key": mask_key(api_key) if api_key else None,
        "key_configured": bool(api_key),
        "latency_ms": 0,
        "message": "",
        "models": [],
        "checked_at": datetime.now().isoformat(timespec="seconds"),
    }


def _extract_models(data: Any) -> List[str]:
    """从响应体中提取模型列表（兼容多种返回格式）"""
    if not isinstance(data, dict):
        return []
    raw = data.get("data")
    if isinstance(raw, list):
        return [str(m.get("id")) for m in raw if isinstance(m, dict) and m.get("id")][:20]
    # Ollama 格式: {"models": [{"name": ...}]}
    raw = data.get("models")
    if isinstance(raw, list):
        return [str(m.get("name")) for m in raw if isinstance(m, dict) and m.get("name")][:20]
    return []


# ==================================================================
# 异步探测（FastAPI 场景）
# ==================================================================

async def acheck_llm_connection(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = PROBE_TIMEOUT,
    list_models: bool = True,
) -> Dict[str, Any]:
    """异步检查 LLM 连接

    Args:
        provider: provider 名称, 默认取全局配置
        api_key: 显式传入的凭证（最高优先级, 不落盘）
        api_base: API Base URL, 默认取全局配置
        model: 模型名, 默认取全局配置
        timeout: 探测超时（秒）
        list_models: 是否在结果中返回可用模型列表

    Returns:
        检查结果字典（所有凭证字段均已脱敏）
    """
    provider, api_key, api_base, model = _resolve_target(provider, api_key, api_base, model)
    result = _skeleton(provider, model, api_base, api_key)

    # 1) 凭证缺失检查（ollama 本地部署除外）
    if not api_key and provider != "ollama":
        result.update({
            "status": "missing_key",
            "message": f"未检测到 {provider} 的 API Key, 请先在「模型设置」中输入",
        })
        return result

    url, headers = _build_probe(provider, api_key, api_base)
    started = time.perf_counter()

    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
        elapsed = int((time.perf_counter() - started) * 1000)
        result["latency_ms"] = elapsed

        if resp.status_code == 200:
            result.update({
                "ok": True,
                "status": "ok",
                "message": f"连接成功（{elapsed}ms）",
            })
            if list_models:
                try:
                    models = _extract_models(resp.json())
                    result["models"] = models
                    # 区分"服务可达"与"模型可用": 连通但目标模型不存在时给出警示
                    if model and models and model not in models:
                        result["warning"] = (
                            f"服务已连通, 但模型 '{model}' 不在可用列表"
                            f"（共 {len(models)} 个）中, 调用可能失败。"
                            f"请确认模型名, 或先在服务端拉取该模型。"
                        )
                    elif model and not models:
                        result["warning"] = (
                            f"服务已连通, 但未检测到任何可用模型, "
                            f"模型 '{model}' 可能尚未拉取。"
                        )
                except Exception:
                    result["models"] = []
            return result

        if resp.status_code in (401, 403):
            result.update({
                "status": "auth_failed",
                "message": f"凭证无效或已过期（HTTP {resp.status_code}）, 请检查 API Key",
            })
            return result

        if resp.status_code == 404:
            # 部分服务不提供 /models, 降级为极简对话探测
            return await _fallback_chat_probe(
                result, provider, api_key, api_base, model, timeout, started
            )

        result.update({
            "status": "error",
            "message": f"服务返回异常状态 HTTP {resp.status_code}",
        })
        return result

    except httpx.TimeoutException:
        result.update({
            "status": "timeout",
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": f"连接超时（>{timeout:.0f}s）, 请检查网络或 API Base 地址",
        })
        return result
    except httpx.ConnectError as e:
        result.update({
            "status": "unreachable",
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": f"无法连接服务: {sanitize_error(e)}",
        })
        return result
    except Exception as e:
        result.update({
            "status": "error",
            "latency_ms": int((time.perf_counter() - started) * 1000),
            "message": sanitize_error(e),
        })
        return result


async def _fallback_chat_probe(
    result: Dict[str, Any],
    provider: str,
    api_key: Optional[str],
    api_base: str,
    model: str,
    timeout: float,
    started: float,
) -> Dict[str, Any]:
    """/models 端点不可用时, 用极简对话探测服务可用性"""
    if provider == "ollama":
        result.update({
            "status": "unreachable",
            "message": "Ollama 服务未响应, 请确认已启动本地服务",
        })
        return result

    url, headers, payload = _build_chat_probe(provider, api_key, api_base, model)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            resp = await client.post(url, headers=headers, json=payload)
        elapsed = int((time.perf_counter() - started) * 1000)
        result["latency_ms"] = elapsed

        if resp.status_code == 200:
            result.update({
                "ok": True,
                "status": "ok",
                "message": f"连接成功, 模型可调用（{elapsed}ms）",
            })
        elif resp.status_code in (401, 403):
            result.update({
                "status": "auth_failed",
                "message": f"凭证无效或已过期（HTTP {resp.status_code}）",
            })
        else:
            result.update({
                "status": "error",
                "message": f"模型调用返回 HTTP {resp.status_code}: {sanitize_error(resp.text)[:200]}",
            })
        return result
    except Exception as e:
        result.update({
            "status": "error",
            "message": f"降级探测失败: {sanitize_error(e)}",
        })
        return result


# ==================================================================
# 同步探测（脚本 / 测试场景）
# ==================================================================

def check_llm_connection(
    provider: Optional[str] = None,
    api_key: Optional[str] = None,
    api_base: Optional[str] = None,
    model: Optional[str] = None,
    timeout: float = PROBE_TIMEOUT,
    list_models: bool = True,
) -> Dict[str, Any]:
    """同步版连接检查（内部转调异步实现）"""
    import asyncio

    coro = acheck_llm_connection(
        provider=provider,
        api_key=api_key,
        api_base=api_base,
        model=model,
        timeout=timeout,
        list_models=list_models,
    )
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return pool.submit(asyncio.run, coro).result(timeout=timeout + 5)
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)
