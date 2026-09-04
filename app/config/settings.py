"""AETF-Agent 全局配置管理"""

import os
from pathlib import Path
from typing import Optional

from pydantic_settings import BaseSettings
from pydantic import Field

from app.config.credentials import get_key_source, resolve_api_key

# 项目根目录
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class LLMConfig(BaseSettings):
    """LLM 配置"""
    provider: str = Field(default="openai", alias="LLM_PROVIDER")
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")
    openai_api_base: str = Field(default="https://api.openai.com/v1", alias="OPENAI_API_BASE")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    anthropic_api_key: Optional[str] = Field(default=None, alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-3-haiku-20240307", alias="ANTHROPIC_MODEL")
    deepseek_api_key: Optional[str] = Field(default=None, alias="DEEPSEEK_API_KEY")
    deepseek_api_base: str = Field(default="https://api.deepseek.com/v1", alias="DEEPSEEK_API_BASE")
    deepseek_model: str = Field(default="deepseek-chat", alias="DEEPSEEK_MODEL")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="qwen2.5:7b", alias="OLLAMA_MODEL")
    # MIMO (小米)
    mimo_api_key: Optional[str] = Field(default=None, alias="MIMO_API_KEY")
    mimo_api_base: str = Field(default="https://token-plan-cn.xiaomimimo.com/v1", alias="MIMO_API_BASE")
    mimo_model: str = Field(default="mimo-chat", alias="MIMO_MODEL")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}

    def get_llm_config(self) -> dict:
        """根据 provider 返回对应 LLM 配置

        安全策略: API Key 不在配置对象中固化, 而是每次调用时经
        `resolve_api_key` 动态解析, 以保证运行时注入的凭证能够立即生效。

        优先级: 运行时用户输入 > 环境变量（默认禁用）
        注意: .env 文件中的 *_API_KEY 字段已不再作为凭证来源，
              仅用于兼容读取，实际解析时被忽略。
        """
        if self.provider == "openai":
            return {
                "provider": "openai",
                "api_key": resolve_api_key("openai", self.openai_api_key),
                "api_base": self.openai_api_base,
                "model": self.openai_model,
                "api_key_source": get_key_source("openai", self.openai_api_key),
            }
        elif self.provider == "anthropic":
            return {
                "provider": "anthropic",
                "api_key": resolve_api_key("anthropic", self.anthropic_api_key),
                "model": self.anthropic_model,
                "api_key_source": get_key_source("anthropic", self.anthropic_api_key),
            }
        elif self.provider == "deepseek":
            return {
                "provider": "deepseek",
                "api_key": resolve_api_key("deepseek", self.deepseek_api_key),
                "api_base": self.deepseek_api_base,
                "model": self.deepseek_model,
                "api_key_source": get_key_source("deepseek", self.deepseek_api_key),
            }
        elif self.provider == "ollama":
            return {
                "provider": "ollama",
                "base_url": self.ollama_base_url,
                "model": self.ollama_model,
                "api_key_source": "none",  # 本地部署无需凭证
            }
        elif self.provider == "mimo":
            return {
                "provider": "mimo",
                "api_key": resolve_api_key("mimo", self.mimo_api_key),
                "api_base": self.mimo_api_base,
                "model": self.mimo_model,
                "api_key_source": get_key_source("mimo", self.mimo_api_key),
            }
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")

    def get_safe_snapshot(self) -> dict:
        """返回可安全对外输出的配置快照（凭证已脱敏）

        用于健康检查、测试报告、前端展示等场景。
        严禁在本方法返回值中出现可用凭证。
        """
        from app.config.credentials import mask_key

        cfg = self.get_llm_config()
        if "api_key" in cfg:
            cfg["api_key"] = mask_key(cfg["api_key"])
        return cfg


class RedisConfig(BaseSettings):
    """Redis 配置"""
    url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    ttl_realtime: int = Field(default=300, alias="CACHE_TTL_REALTIME")
    ttl_daily: int = Field(default=3600, alias="CACHE_TTL_DAILY")
    ttl_history: int = Field(default=86400, alias="CACHE_TTL_HISTORY")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


class DatabaseConfig(BaseSettings):
    """数据库配置"""
    duckdb_path: str = Field(
        default=str(PROJECT_ROOT / "database" / "duckdb" / "aetf.duckdb"),
        alias="DUCKDB_PATH",
    )
    postgres_host: str = Field(default="localhost", alias="POSTGRES_HOST")
    postgres_port: int = Field(default=5432, alias="POSTGRES_PORT")
    postgres_user: str = Field(default="aetf", alias="POSTGRES_USER")
    postgres_password: str = Field(default="aetf123", alias="POSTGRES_PASSWORD")
    postgres_db: str = Field(default="aetf_agent", alias="POSTGRES_DB")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}

    @property
    def postgres_url(self) -> str:
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )


class CeleryConfig(BaseSettings):
    """Celery 配置"""
    broker_url: str = Field(
        default="redis://localhost:6379/1", alias="CELERY_BROKER_URL"
    )
    result_backend: str = Field(
        default="redis://localhost:6379/2", alias="CELERY_RESULT_BACKEND"
    )

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


class ETFFilterConfig(BaseSettings):
    """ETF 筛选配置"""
    min_market_cap: float = Field(default=0, alias="ETF_MIN_MARKET_CAP")
    max_market_cap: float = Field(default=10, alias="ETF_MAX_MARKET_CAP")
    top_n_per_sector: int = Field(default=5, alias="ETF_TOP_N_PER_SECTOR")
    momentum_period: int = Field(default=20, alias="ETF_MOMENTUM_PERIOD")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


class ScoringConfig(BaseSettings):
    """评分配置"""
    quant_factor_weight: float = Field(default=0.70, alias="QUANT_FACTOR_WEIGHT")
    agent_opinion_weight: float = Field(default=0.20, alias="AGENT_OPINION_WEIGHT")
    sentiment_adjust_weight: float = Field(default=0.10, alias="SENTIMENT_ADJUST_WEIGHT")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


class BacktestConfig(BaseSettings):
    """回测配置

    ETF 交易费率标准（2025年）：
    - 佣金：买卖双边，万1~万3（主流万2.5 = 0.025%），最低5元
    - 印花税：ETF免征（股票卖出0.05%）
    - 过户费：沪市ETF买卖双边万0.1（0.001%），深市ETF免征，本系统按沪市标准统一收取
    - 滑点：非实际费用，ETF流动性好，通常万1（0.01%）
    """
    initial_capital: float = Field(default=1000000, alias="INITIAL_CAPITAL")
    commission_rate: float = Field(default=0.00025, alias="COMMISSION_RATE")     # 万2.5（0.025%），ETF标准佣金
    transfer_fee_rate: float = Field(default=0.00001, alias="TRANSFER_FEE_RATE") # 万0.1（0.001%），沪市ETF过户费
    slippage_rate: float = Field(default=0.0001, alias="SLIPPAGE_RATE")          # 万1（0.01%），ETF流动性好
    risk_free_rate: float = Field(default=0.03, alias="RISK_FREE_RATE")

    model_config = {"env_file": str(PROJECT_ROOT / ".env"), "extra": "ignore"}


# 全局配置实例
llm_config = LLMConfig()
redis_config = RedisConfig()
db_config = DatabaseConfig()
celery_config = CeleryConfig()
etf_filter_config = ETFFilterConfig()
scoring_config = ScoringConfig()
backtest_config = BacktestConfig()
