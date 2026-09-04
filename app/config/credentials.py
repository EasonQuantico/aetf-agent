"""运行时 LLM 凭证管理（内存态）

设计动机
--------
项目曾发生 API Key 泄露: 密钥被写入 `.env` 后, 又在测试报告中被
原样打印, 最终随公开仓库外泄。

本模块确立新的凭证规则（2026-09 安全策略调整）:

    运行时用户输入  >  环境变量（默认禁用）

`.env` 文件已被永久移出凭证来源链 —— 即使文件中残留旧密钥也不会被采纳,
从机制上杜绝"密钥躺在文件里、被日志或测试报告原样打印"的泄露路径。

安全性质
--------
1. **不落盘**: 凭证仅存于进程内存, 不写入任何文件、数据库或缓存。
2. **随进程消亡**: 进程重启后凭证自动失效, 需重新输入。
3. **单一来源**: 默认只有使用者运行时输入这一条通道; 环境变量通道
   默认关闭, 需显式设置 `AETF_ALLOW_ENV_CREDENTIALS=true` 才启用。
4. **输出即脱敏**: 对外暴露状态一律经 `mask_key` 处理, 日志与
   测试报告中不会出现可复原的密钥片段。
5. **线程安全**: 用 RLock 保护, 适配 FastAPI 多线程/线程池场景。

调用前请先用「连接检查」验证凭证有效性与服务可达性, 参见
`core.agents.llm.connection_checker`。

使用示例
--------
    from app.config.credentials import credential_store

    credential_store.set("mimo", "tp-xxxx")   # 运行时注入
    credential_store.get("mimo")              # -> "tp-xxxx"
    credential_store.status()                 # -> 脱敏状态
"""

import os
import re
import threading
from typing import Any, Dict, Optional

# ------------------------------------------------------------------
# 凭证识别与脱敏
# ------------------------------------------------------------------

# 已知厂商凭证前缀
_SECRET_PREFIX_PATTERN = re.compile(
    r"(sk-[A-Za-z0-9]{6,}"             # OpenAI / DeepSeek
    r"|tp-[A-Za-z0-9]{6,}"             # 小米 MIMO
    r"|ghp_[A-Za-z0-9]{6,}"            # GitHub PAT
    r"|gho_[A-Za-z0-9]{6,}"
    r"|xox[baprs]-[A-Za-z0-9-]{6,}"    # Slack
    r"|AKID[A-Za-z0-9]{8,}"            # 腾讯云
    r"|Bearer\s+\S+)"
)

# 紧凑字符集（凭证典型形态）
_COMPACT_PATTERN = re.compile(r"^[A-Za-z0-9_\-]+$")

# 受支持的 LLM provider
SUPPORTED_PROVIDERS = ("openai", "anthropic", "deepseek", "ollama", "mimo")

# 无需 API Key 的 provider（本地部署）
NO_KEY_PROVIDERS = frozenset({"ollama"})

# provider -> 环境变量名
_ENV_VAR_MAP = {
    "openai": "OPENAI_API_KEY",
    "anthropic": "ANTHROPIC_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "mimo": "MIMO_API_KEY",
}


def mask_key(api_key: Optional[str]) -> Optional[str]:
    """凭证脱敏: 仅保留前 4 位与后 2 位

    用于日志、测试报告、前端展示等一切对外输出场景。
    无论输入形态如何, 输出均不包含可复原的完整密钥。
    """
    if api_key is None:
        return None
    s = str(api_key)
    if not s:
        return s
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:4]}{'*' * 8}{s[-2:]}"


def sanitize_error(error: Any) -> str:
    """清洗异常/错误信息中的凭证片段, 使其可安全写入日志

    典型场景: HTTP 401 异常会把请求 URL（含 ?api_key=xxx）回显出来,
    直接 logger.error(e) 就会把密钥写进日志文件。
    """
    s = str(error) if error is not None else ""
    if not s:
        return s
    # 已知凭证形态 -> 脱敏
    s = _SECRET_PREFIX_PATTERN.sub(lambda m: mask_key(m.group(0)) or "", s)
    # key=value 形态（如 api_key=xxx&other=1）
    s = re.sub(
        r"((?:api[_-]?key|token|secret|password|access[_-]?key)=)([^&\s\"']+)",
        lambda m: m.group(1) + (mask_key(m.group(2)) or ""),
        s,
        flags=re.I,
    )
    return s


def looks_like_secret(value: Optional[str]) -> bool:
    """判断一个字符串是否疑似凭证（保守判定, 宁可多判不可漏判）"""
    if not value:
        return False
    s = str(value)
    if _SECRET_PREFIX_PATTERN.search(s):
        return True
    # 高熵紧凑串: 长度 20~128, 字符集紧凑, 字母数字混排
    if 20 <= len(s) <= 128 and _COMPACT_PATTERN.match(s):
        if re.search(r"[A-Za-z]", s) and re.search(r"\d", s):
            return True
    return False


# ------------------------------------------------------------------
# 凭证存储
# ------------------------------------------------------------------

class CredentialStore:
    """线程安全的内存态凭证存储

    约定: 本类的任何方法都不得把凭证写入磁盘或日志。
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._keys: Dict[str, str] = {}

    # ---------- 写入 ----------

    def set(self, provider: str, api_key: str) -> None:
        """注入凭证（覆盖式）"""
        if not provider:
            raise ValueError("provider 不能为空")
        with self._lock:
            self._keys[provider] = api_key

    def clear(self, provider: Optional[str] = None) -> None:
        """清除指定 provider 的凭证; 不传则清空全部"""
        with self._lock:
            if provider is None:
                self._keys.clear()
            else:
                self._keys.pop(provider, None)

    # ---------- 读取 ----------

    def get(self, provider: str) -> Optional[str]:
        """获取运行时注入的凭证; 未注入则返回 None"""
        with self._lock:
            return self._keys.get(provider)

    def has(self, provider: str) -> bool:
        """是否已注入非空凭证"""
        value = self.get(provider)
        return bool(value and str(value).strip())

    # ---------- 状态（脱敏） ----------

    def status(self, providers=SUPPORTED_PROVIDERS) -> Dict[str, Any]:
        """返回各 provider 的凭证配置状态（已脱敏, 可安全对外输出）"""
        result: Dict[str, Any] = {}
        with self._lock:
            for p in providers:
                key = self._keys.get(p)
                result[p] = {
                    "configured": bool(key and str(key).strip()),
                    "requires_key": p not in NO_KEY_PROVIDERS,
                    "masked_key": mask_key(key) if key else None,
                    "source": "runtime" if key else None,
                }
        return result


# 全局单例
credential_store = CredentialStore()


# ------------------------------------------------------------------
# 凭证解析（优先级仲裁）
# ------------------------------------------------------------------

def env_credentials_allowed() -> bool:
    """是否允许从环境变量读取凭证

    默认关闭。仅在服务器 / 容器等无人值守场景下, 显式设置
    `AETF_ALLOW_ENV_CREDENTIALS=true` 后环境变量来源才会生效。

    关闭时, 凭证的唯一来源就是使用者在运行时输入。
    """
    flag = os.getenv("AETF_ALLOW_ENV_CREDENTIALS", "").strip().lower()
    return flag in ("1", "true", "yes", "on")


def resolve_api_key(provider: str, env_file_value: Optional[str] = None) -> Optional[str]:
    """按优先级解析 API Key

    优先级（2026-09 安全策略调整后）:
        1. 运行时用户输入（内存态, 唯一默认来源）
        2. 进程环境变量（默认禁用, 需 AETF_ALLOW_ENV_CREDENTIALS=true）

    .env 文件【不再作为凭证来源】。该通道是历史泄露事件的直接成因:
    密钥被写入 .env 后又在测试报告中原样打印, 最终随公开仓库外泄。
    因此这里永久禁用该回退路径 —— 即使 .env 中残留旧值也不会被采纳。

    Args:
        provider: provider 名称
        env_file_value: 由 pydantic-settings 从 .env 读入的值（仅作兼容保留, 不参与解析）

    Returns:
        解析到的 API Key, 或 None
    """
    if provider in NO_KEY_PROVIDERS:
        return None

    # 1) 运行时注入（唯一默认来源）
    runtime_key = credential_store.get(provider)
    if runtime_key and str(runtime_key).strip():
        return runtime_key

    # 2) 环境变量（需显式开启逃生舱开关）
    if env_credentials_allowed():
        env_var = _ENV_VAR_MAP.get(provider)
        if env_var:
            env_key = os.getenv(env_var)
            if env_key and env_key.strip():
                return env_key

    # 3) .env 文件 —— 已永久禁用, 不再回退
    return None


def get_key_source(provider: str, env_file_value: Optional[str] = None) -> str:
    """返回当前生效凭证的来源, 便于前端提示与排障

    Returns:
        "runtime" | "env" | "none"
    """
    if provider in NO_KEY_PROVIDERS:
        return "none"
    if credential_store.has(provider):
        return "runtime"
    if env_credentials_allowed():
        env_var = _ENV_VAR_MAP.get(provider)
        if env_var and os.getenv(env_var, "").strip():
            return "env"
    return "none"
