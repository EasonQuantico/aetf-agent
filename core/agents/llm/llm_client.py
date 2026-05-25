"""LLM 客户端封装

兼容 OpenAI / Anthropic / DeepSeek / Ollama 本地部署
"""

import json
from typing import Optional
from loguru import logger

from app.config.settings import llm_config


class LLMClient:
    """LLM 客户端

    统一封装不同 LLM 后端的调用接口
    """

    def __init__(self, provider: Optional[str] = None):
        self.config = llm_config
        self.provider = provider or self.config.provider
        self._client = None

    def _get_client(self):
        """延迟初始化 LLM 客户端"""
        if self._client is not None:
            return self._client

        try:
            if self.provider == "openai":
                from langchain_openai import ChatOpenAI
                self._client = ChatOpenAI(
                    api_key=self.config.openai_api_key,
                    base_url=self.config.openai_api_base,
                    model=self.config.openai_model,
                    temperature=0.1,
                    max_tokens=500,
                )
            elif self.provider == "anthropic":
                from langchain_anthropic import ChatAnthropic
                self._client = ChatAnthropic(
                    api_key=self.config.anthropic_api_key,
                    model=self.config.anthropic_model,
                    temperature=0.1,
                    max_tokens=500,
                )
            elif self.provider == "deepseek":
                from langchain_openai import ChatOpenAI
                self._client = ChatOpenAI(
                    api_key=self.config.deepseek_api_key,
                    base_url=self.config.deepseek_api_base,
                    model=self.config.deepseek_model,
                    temperature=0.1,
                    max_tokens=500,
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
                    api_key=self.config.mimo_api_key,
                    base_url=self.config.mimo_api_base,
                    model=self.config.mimo_model,
                    temperature=0.1,
                    max_tokens=1500,  # 增加到1500，允许更详细的分析
                )
            else:
                raise ValueError(f"Unsupported LLM provider: {self.provider}")
        except ImportError as e:
            logger.error(f"LLM 依赖包未安装: {e}")
            # 降级为 mock 模式
            self._client = None
        except Exception as e:
            logger.error(f"LLM 客户端初始化失败: {e}")
            self._client = None

        return self._client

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
            response = await client.ainvoke(messages)
            return response.content
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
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
    """获取全局 LLM 客户端"""
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
