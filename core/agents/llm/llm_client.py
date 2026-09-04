"""LLM 客户端封装

兼容 OpenAI / Anthropic / DeepSeek / Ollama 本地部署
"""

import json
import asyncio
import hashlib
from typing import Optional
from loguru import logger

from app.config.settings import llm_config
from app.config.credentials import mask_key, sanitize_error

# LLM调用超时时间（秒）
LLM_TIMEOUT = 30


class LLMClient:
    """LLM 客户端

    统一封装不同 LLM 后端的调用接口。

    安全设计:
        API Key 不在实例中长期固化, 而是在每次获取客户端时动态解析
        （优先级: 显式传入 > 运行时注入 > 环境变量[默认禁用]）。
        .env 文件不再是凭证来源，详见 app.config.credentials。
        通过"凭证指纹"机制检测凭证变更, 一旦变化即重建底层客户端,
        从而支持使用者在运行时随时更换密钥并立即生效。
    """

    def __init__(self, provider: Optional[str] = None, api_key: Optional[str] = None):
        """
        Args:
            provider: LLM provider 名称, 默认取全局配置
            api_key: 显式指定的 API Key（最高优先级, 不落盘）
        """
        self.config = llm_config
        self.provider = provider or self.config.provider
        self._explicit_api_key = api_key
        self._client = None
        self._fingerprint: Optional[str] = None

    # ------------------------------------------------------------------
    # 凭证解析
    # ------------------------------------------------------------------

    def resolve_api_key(self) -> Optional[str]:
        """解析当前生效的 API Key

        优先级: 显式传入 > 运行时注入 > 环境变量（默认禁用）
        注意: .env 文件不再作为凭证来源。
        """
        if self._explicit_api_key and str(self._explicit_api_key).strip():
            return self._explicit_api_key
        try:
            cfg = self.config.get_llm_config()
            return cfg.get("api_key")
        except Exception:
            return self._explicit_api_key

    def _credential_fingerprint(self) -> str:
        """生成凭证指纹, 用于判断是否需要重建底层客户端

        指纹只包含脱敏信息与长度, 不含明文密钥, 可安全用于日志。
        """
        key = self.resolve_api_key() or ""
        key_digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:12] if key else "none"
        base = getattr(self.config, f"{self.provider}_api_base", None) or ""
        model = getattr(self.config, f"{self.provider}_model", None) or ""
        return f"{self.provider}|{base}|{model}|{key_digest}"

    def invalidate(self) -> None:
        """主动失效底层客户端（凭证变更后调用）"""
        self._client = None
        self._fingerprint = None

    # ------------------------------------------------------------------
    # 客户端构建
    # ------------------------------------------------------------------

    def _get_client(self):
        """延迟初始化 LLM 客户端

        凭证发生变化时自动重建, 避免沿用旧密钥的客户端实例。
        """
        fingerprint = self._credential_fingerprint()
        if self._client is not None and self._fingerprint == fingerprint:
            return self._client

        # 指纹不一致 -> 丢弃旧客户端, 用新凭证重建
        if self._client is not None:
            logger.info("检测到 LLM 凭证或模型配置变更, 重建客户端")
        self._client = None

        api_key = self.resolve_api_key()

        if not api_key and self.provider != "ollama":
            logger.warning(
                f"LLM provider '{self.provider}' 未配置 API Key, "
                f"请在「模型设置」中输入密钥后再使用 AI 增强功能"
            )
            return None

        try:
            if self.provider == "openai":
                from langchain_openai import ChatOpenAI
                self._client = ChatOpenAI(
                    api_key=api_key,
                    base_url=self.config.openai_api_base,
                    model=self.config.openai_model,
                    temperature=0.1,
                    # 不设置max_tokens，让模型自由输出
                )
            elif self.provider == "anthropic":
                from langchain_anthropic import ChatAnthropic
                self._client = ChatAnthropic(
                    api_key=api_key,
                    model=self.config.anthropic_model,
                    temperature=0.1,
                    # 不设置max_tokens，让模型自由输出
                )
            elif self.provider == "deepseek":
                from langchain_openai import ChatOpenAI
                self._client = ChatOpenAI(
                    api_key=api_key,
                    base_url=self.config.deepseek_api_base,
                    model=self.config.deepseek_model,
                    temperature=0.1,
                    # 不设置max_tokens，让模型自由输出
                )
            elif self.provider == "ollama":
                from langchain_community.chat_models import ChatOllama
                self._client = ChatOllama(
                    base_url=self.config.ollama_base_url,
                    model=self.config.ollama_model,
                    temperature=0.1,
                )
            elif self.provider == "mimo":
                from langchain_openai import ChatOpenAI
                self._client = ChatOpenAI(
                    api_key=api_key,
                    base_url=self.config.mimo_api_base,
                    model=self.config.mimo_model,
                    temperature=0.1,
                    # 不设置max_tokens，让模型自由输出
                )
            else:
                raise ValueError(f"Unsupported LLM provider: {self.provider}")
        except ImportError as e:
            logger.error(f"LLM 依赖包未安装: {e}")
            # 降级为 mock 模式
            self._client = None
        except Exception as e:
            # 注意: 异常信息可能包含密钥片段, 一律脱敏后再记录
            logger.error(f"LLM 客户端初始化失败: {sanitize_error(e)}")
            self._client = None

        if self._client is not None:
            self._fingerprint = fingerprint

        return self._client

    def is_available(self) -> bool:
        """客户端是否可用（已配置凭证且构建成功）"""
        return self._get_client() is not None

    async def ainvoke(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """异步调用 LLM

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词

        Returns:
            LLM 响应文本
        """
        client = self._get_client()
        if client is None:
            logger.warning("LLM 客户端不可用，跳过 LLM 调用")
            return None

        try:
            from langchain_core.messages import SystemMessage, HumanMessage
            messages = [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_prompt),
            ]
            # 添加超时控制
            response = await asyncio.wait_for(
                client.ainvoke(messages),
                timeout=LLM_TIMEOUT
            )
            return response.content
        except asyncio.TimeoutError:
            logger.error(f"LLM 调用超时（{LLM_TIMEOUT}秒）")
            return None
        except Exception as e:
            # 异常信息可能回显含密钥的请求 URL, 必须脱敏后再落日志
            logger.error(f"LLM 调用失败: {sanitize_error(e)}")
            return None

    def invoke(self, system_prompt: str, user_prompt: str) -> Optional[str]:
        """同步调用 LLM"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # 在已有事件循环中，创建 task
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as pool:
                    future = pool.submit(asyncio.run, self.ainvoke(system_prompt, user_prompt))
                    return future.result(timeout=30)
            else:
                return loop.run_until_complete(self.ainvoke(system_prompt, user_prompt))
        except RuntimeError:
            return asyncio.run(self.ainvoke(system_prompt, user_prompt))


# 全局实例
_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    """获取全局 LLM 客户端

    provider 发生切换时重建实例; 凭证变更由 LLMClient 内部的
    凭证指纹机制自动处理, 无需在此重建。
    """
    global _llm_client
    current_provider = llm_config.provider
    if _llm_client is None or _llm_client.provider != current_provider:
        _llm_client = LLMClient(provider=current_provider)
    return _llm_client


def reset_llm_client() -> None:
    """重置全局 LLM 客户端（凭证清除后调用, 确保立即失效）"""
    global _llm_client
    if _llm_client is not None:
        _llm_client.invalidate()
    _llm_client = None
