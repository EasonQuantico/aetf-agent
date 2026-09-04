"""凭证安全策略回归测试

验证新的凭证规则:
    运行时用户输入  >  环境变量（默认禁用）  >  .env（永久禁用）

这些用例刻意不依赖任何真实凭证, 可随时重复运行。
一旦有人把 .env 重新接回凭证链, 或放宽环境变量默认策略, 测试即失败。
"""

import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from app.config.credentials import (  # noqa: E402
    credential_store,
    env_credentials_allowed,
    get_key_source,
    mask_key,
    resolve_api_key,
    sanitize_error,
)

# 注意: 这里刻意写成 "tp-xxxx..." 占位形态。
# 长度足够（可验证脱敏保留首尾的逻辑），但会被 pre-commit 扫描器
# 识别为占位符而放行 —— 否则本文件会把自己拦在提交门外。
FAKE_KEY = "tp-xxxx00000000000000000000000000000000001234"
PASSED, FAILED = [], []


def check(name: str, condition: bool, detail: str = "") -> None:
    if condition:
        PASSED.append(name)
        print(f"  [PASS] {name}")
    else:
        FAILED.append(f"{name} {detail}")
        print(f"  [FAIL] {name} {detail}")


def reset() -> None:
    """清空内存凭证与相关环境变量, 保证用例互不污染"""
    credential_store.clear()
    for var in ("MIMO_API_KEY", "OPENAI_API_KEY", "AETF_ALLOW_ENV_CREDENTIALS"):
        os.environ.pop(var, None)


def main() -> int:
    print("=" * 60)
    print("凭证安全策略回归测试")
    print("=" * 60)

    # --- 1. .env 不再是凭证来源 ---
    print("\n[1] .env 凭证通道已永久禁用")
    reset()
    from app.config.settings import llm_config

    # 直接向 resolve_api_key 传入一个"来自 .env 的值", 它必须被忽略
    out = resolve_api_key("mimo", env_file_value=FAKE_KEY)
    check(
        "传入 .env 值时仍返回 None（.env 通道已封死）",
        out is None,
        f"-> {mask_key(out)}",
    )
    check(
        "get_key_source 不返回 env_file",
        get_key_source("mimo", FAKE_KEY) == "none",
        f"-> {get_key_source('mimo', FAKE_KEY)}",
    )
    # 全局配置快照也不得携带可用凭证
    snap = llm_config.get_safe_snapshot()
    snap_key = snap.get("api_key")
    check(
        "配置快照不含明文凭证",
        snap_key is None or "*" in str(snap_key) or snap_key == "",
        f"-> {snap_key}",
    )

    # --- 2. 运行时输入是唯一默认来源 ---
    print("\n[2] 运行时用户输入为唯一默认来源")
    reset()
    credential_store.set("mimo", FAKE_KEY)
    out = resolve_api_key("mimo")
    check("运行时注入后能解析到凭证", out == FAKE_KEY)
    check("来源标记为 runtime", get_key_source("mimo") == "runtime")

    # --- 3. 环境变量默认禁用 ---
    print("\n[3] 环境变量通道默认关闭")
    reset()
    os.environ["MIMO_API_KEY"] = FAKE_KEY
    check("默认不允许环境变量凭证", env_credentials_allowed() is False)
    out = resolve_api_key("mimo")
    check("默认下环境变量不被采纳", out is None, f"-> {mask_key(out)}")

    # --- 4. 逃生舱开关按需启用 ---
    print("\n[4] 显式开启后环境变量方可生效")
    os.environ["AETF_ALLOW_ENV_CREDENTIALS"] = "true"
    check("开关打开后允许环境变量", env_credentials_allowed() is True)
    out = resolve_api_key("mimo")
    check("开启后环境变量生效", out == FAKE_KEY)
    check("来源标记为 env", get_key_source("mimo") == "env")

    # --- 5. 运行时输入优先于环境变量 ---
    print("\n[5] 运行时输入优先级高于环境变量")
    os.environ["MIMO_API_KEY"] = FAKE_KEY
    runtime_key = "tp-runtime-xxxx"
    credential_store.set("mimo", runtime_key)
    out = resolve_api_key("mimo")
    check("运行时输入覆盖环境变量", out == runtime_key)

    # --- 6. 脱敏与清洗 ---
    print("\n[6] 输出脱敏")
    reset()
    masked = mask_key(FAKE_KEY)
    check("脱敏结果不含可复原片段", "0000000000000000" not in masked, f"-> {masked}")
    check("脱敏保留首尾少量字符", masked.startswith("tp-x") and masked.endswith("34"), f"-> {masked}")

    dirty = "HTTPError: 401 Client Error for url: https://api.x.com/v1?api_key=" + FAKE_KEY
    cleaned = sanitize_error(dirty)
    check("异常信息中的密钥被清洗", FAKE_KEY not in cleaned, f"-> {cleaned}")

    short = mask_key("abc")
    check("短串整体遮蔽", short == "***", f"-> {short}")
    check("None 安全处理", mask_key(None) is None)

    # --- 7. 本地部署无需凭证 ---
    print("\n[7] 本地部署 provider")
    check("ollama 不要求凭证", resolve_api_key("ollama") is None)
    check("ollama 来源标记为 none", get_key_source("ollama") == "none")

    reset()

    # --- 汇总 ---
    print("\n" + "=" * 60)
    print(f"通过 {len(PASSED)} 项, 失败 {len(FAILED)} 项")
    if FAILED:
        print("失败明细:")
        for f in FAILED:
            print(f"  - {f}")
    print("=" * 60)
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
