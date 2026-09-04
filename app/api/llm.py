"""LLM 凭证与连接检查 API

对外提供四组能力:
    GET    /llm/providers        支持的模型服务商清单
    GET    /llm/status           当前凭证配置状态（脱敏）
    POST   /llm/credentials      注入 / 更新凭证（仅内存）
    DELETE /llm/credentials      清除凭证
    POST   /llm/check            连接检查（可"先测后存"）

安全约定
--------
1. 凭证仅保存在服务端进程内存, 不写入任何文件或数据库。
2. 所有响应中的凭证字段一律脱敏, 绝不回传明文。
3. 请求体中的密钥不写入日志。
4. 进程重启后凭证失效, 需重新输入。
"""

from typing import Optional

from fastapi import APIRouter, Body, HTTPException
from loguru import logger
from pydantic import BaseModel, Field

from app.config.credentials import (
    SUPPORTED_PROVIDERS,
    credential_store,
)
from app.config.settings import llm_config
from core.agents.llm.connection_checker import acheck_llm_connection

router = APIRouter(prefix="/llm", tags=["模型设置"])


# ==================================================================
# 请求 / 响应模型
# ==================================================================

class CredentialPayload(BaseModel):
    """凭证注入请求"""
    provider: str = Field(..., description="模型服务商, 如 mimo / openai / deepseek")
    api_key: str = Field(..., description="API Key（仅存内存, 不落盘）")


class CheckPayload(BaseModel):
    """连接检查请求

    支持两种用法:
      - 携带 api_key 且 save=True  : 先连通性验证, 通过后再保存
      - 不携带 api_key             : 用当前已保存的凭证做检查
    """
    provider: Optional[str] = Field(None, description="模型服务商, 默认使用全局配置")
    api_key: Optional[str] = Field(None, description="待验证的 API Key（可选）")
    api_base: Optional[str] = Field(None, description="API Base URL（可选, 覆盖默认）")
    model: Optional[str] = Field(None, description="模型名（可选, 覆盖默认）")
    timeout: float = Field(10.0, ge=1.0, le=60.0, description="探测超时（秒）")
    save: bool = Field(False, description="检查通过后是否保存该凭证")


# ==================================================================
# 接口实现
# ==================================================================

@router.get("/providers")
async def list_providers():
    """列出支持的模型服务商及其默认参数（不含任何凭证）"""
    providers = []
    for p in SUPPORTED_PROVIDERS:
        providers.append({
            "id": p,
            "requires_key": p != "ollama",
            "default_base": getattr(llm_config, f"{p}_api_base", None),
            "default_model": getattr(llm_config, f"{p}_model", None),
        })
    return {
        "current_provider": llm_config.provider,
        "providers": providers,
    }


@router.get("/status")
async def get_status():
    """查询各 provider 的凭证配置状态（已脱敏, 可安全展示）"""
    return {
        "current_provider": llm_config.provider,
        "safe_config": llm_config.get_safe_snapshot(),
        "credentials": credential_store.status(),
    }


@router.post("/credentials")
async def set_credential(payload: CredentialPayload):
    """注入凭证到内存

    注意: 凭证不会写入磁盘, 服务重启后需重新输入。
    """
    provider = (payload.provider or "").strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的 provider: {provider}, 可选: {', '.join(SUPPORTED_PROVIDERS)}",
        )

    api_key = (payload.api_key or "").strip()
    if not api_key:
        raise HTTPException(status_code=400, detail="API Key 不能为空")

    credential_store.set(provider, api_key)

    # 凭证变更 -> 让全局 LLM 客户端立即失效重建
    try:
        from core.agents.llm.llm_client import reset_llm_client
        reset_llm_client()
    except Exception:  # pragma: no cover
        pass

    # 日志只记录 provider 与脱敏形态
    logger.info(f"已更新 {provider} 凭证（运行时内存态）")

    return {
        "message": f"{provider} 凭证已生效（仅保存在内存, 重启后失效）",
        "provider": provider,
        "status": credential_store.status().get(provider),
    }


@router.delete("/credentials")
async def clear_credential(provider: Optional[str] = None):
    """清除凭证（不传 provider 则清空全部）"""
    if provider is not None:
        provider = provider.strip().lower()
        if provider not in SUPPORTED_PROVIDERS:
            raise HTTPException(status_code=400, detail=f"不支持的 provider: {provider}")
        if not credential_store.has(provider):
            raise HTTPException(status_code=404, detail=f"{provider} 未配置凭证")
        credential_store.clear(provider)
        message = f"已清除 {provider} 凭证"
    else:
        credential_store.clear()
        message = "已清除全部凭证"

    try:
        from core.agents.llm.llm_client import reset_llm_client
        reset_llm_client()
    except Exception:  # pragma: no cover
        pass

    logger.info(message)
    return {"message": message, "credentials": credential_store.status()}


@router.post("/check")
async def check_connection(payload: CheckPayload = Body(...)):
    """连接检查

    向目标 provider 发起轻量探测, 返回连通性、鉴权状态与响应延迟。
    当 `save=True` 且检查通过时, 顺带把凭证存入内存。
    """
    provider = (payload.provider or llm_config.provider).strip().lower()
    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的 provider: {provider}, 可选: {', '.join(SUPPORTED_PROVIDERS)}",
        )

    result = await acheck_llm_connection(
        provider=provider,
        api_key=payload.api_key,
        api_base=payload.api_base,
        model=payload.model,
        timeout=payload.timeout,
    )

    # 检查通过且要求保存 -> 写入内存
    if result.get("ok") and payload.save and payload.api_key:
        credential_store.set(provider, payload.api_key.strip())
        try:
            from core.agents.llm.llm_client import reset_llm_client
            reset_llm_client()
        except Exception:  # pragma: no cover
            pass
        result["saved"] = True
        result["message"] += "；凭证已保存至内存"
    else:
        result["saved"] = False

    return result
