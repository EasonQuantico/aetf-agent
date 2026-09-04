#!/usr/bin/env python
"""凭证泄露扫描器（pre-commit 钩子）

在每次 git commit 之前扫描暂存区文件, 一旦发现疑似凭证就阻断提交。

设计取舍
--------
* **零依赖**: 只用标准库, 不引入 detect-secrets 等外部包,
  保证在离线/受限环境也能运行。
* **低误报优先**: 钩子一旦误报泛滥, 开发者就会用 `--no-verify` 绕过,
  闸门反而形同虚设。因此这里刻意采用"高置信度"策略 ——
  宁可漏掉个别形态, 也要保证报出来的基本是真问题。
* **三层判定**:
    1. 已知厂商凭证前缀（最高置信, 直接拦截）
    2. 凭证赋值形态（api_key = "xxx" 等）
    3. 高熵串 + 香农熵阈值（配合上下文排除, 降低误报）

注意: 运行时的 `app.config.credentials.looks_like_secret` 采用"宁可多判"
策略（用于脱敏输出）, 而本扫描器需要低误报, 两者目标不同,
因此这里不直接复用它, 而是使用更严格的熵阈值判定。

用法
----
    python scripts/scan_secrets.py              # 扫描工作区
    python scripts/scan_secrets.py --staged     # 只扫描 git 暂存区（钩子模式）
    python scripts/scan_secrets.py --verbose    # 显示扫描文件数

退出码
------
    0  未发现疑似凭证
    1  发现疑似凭证（阻断提交）
"""

from __future__ import annotations

import argparse
import math
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Iterable, List, Tuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# ------------------------------------------------------------------
# 扫描范围
# ------------------------------------------------------------------

EXCLUDED_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "env",
    ".pytest_cache", ".mypy_cache", "dist", "build", ".cache",
    ".claude", ".workbuddy", "site-packages",
    # 运行产物: 日志/导出/数据库等, 非源码且已被 .gitignore 排除
    "logs", "output", "exports", "database", "models", "notebooks",
}

EXCLUDED_EXTS = {
    ".pyc", ".pyo", ".so", ".dll", ".exe", ".png", ".jpg", ".jpeg",
    ".gif", ".ico", ".pdf", ".zip", ".gz", ".tar", ".parquet",
    ".duckdb", ".db", ".sqlite", ".woff", ".woff2", ".ttf", ".eot",
    ".map", ".lock", ".min.js", ".svg",
}

# 锁文件: 内含大量 npm/pip 完整性哈希, 是误报的主要来源
EXCLUDED_FILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "uv.lock", "composer.lock", "Gemfile.lock", "Cargo.lock",
    ".secrets.baseline",
}

# 白名单文件: 模板/示例/已脱敏文档
WHITELIST_FILES = {
    ".env.example",
    "security_audit_report.md",   # 已脱敏的审计报告
    "scan_secrets.py",            # 本文件自身含模式串
}

# 占位值: 命中即放行
# 注意: 这里只保留明确的占位写法。不要加入 fake/dummy/sample 等普通英文词,
#       否则形如 "tp-...fakef3..." 的真实凭证会被整条放行。
PLACEHOLDER_PATTERN = re.compile(
    r"(your[_-]?key|xxx+|\*{3,}|placeholder|example|changeme|"
    r"<[^>]+>|\bTODO\b|\bNone\b|\bnull\b|sk-xxxx|tp-xxxx)",
    re.I,
)

# ------------------------------------------------------------------
# 凭证识别模式
# ------------------------------------------------------------------

# 已知厂商凭证前缀（命中即高危）
SECRET_PREFIX = re.compile(
    r"("
    r"sk-[A-Za-z0-9]{20,}"            # OpenAI / DeepSeek
    r"|sk-ant-[A-Za-z0-9\-]{20,}"     # Anthropic
    r"|tp-[A-Za-z0-9]{20,}"           # 小米 MIMO
    r"|ghp_[A-Za-z0-9]{20,}"          # GitHub PAT
    r"|gho_[A-Za-z0-9]{20,}"
    r"|ghs_[A-Za-z0-9]{20,}"
    r"|github_pat_[A-Za-z0-9_]{20,}"
    r"|xox[baprs]-[A-Za-z0-9-]{20,}"  # Slack
    r"|AKID[A-Za-z0-9]{16,}"          # 腾讯云
    r"|AIza[A-Za-z0-9_\-]{30,}"       # Google API
    r"|ya29\.[A-Za-z0-9_\-]{20,}"     # Google OAuth
    r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"  # 私钥
    r")"
)

# 赋值形态: 覆盖以下几种写法
#   password = "xxx"
#   password: "xxx"            (JSON/dict 风格)
#   password: str = "xxx"      (Python 类型注解)
#   api_key: Optional[str] = "xxx"
ASSIGNMENT_PATTERN = re.compile(
    r"(?:api[_-]?key|secret|token|password|passwd|access[_-]?key|"
    r"private[_-]?key|credential)\s*(?::\s*[\w\[\]\. ]+\s*)?[:=]\s*"
    r"['\"]([^'\"\s]{16,})['\"]",
    re.I,
)

# 紧凑串（候选高熵值）: 24~128 位, 含字母与数字
COMPACT_TOKEN = re.compile(
    r"\b(?=[A-Za-z0-9_\-]{24,128}\b)"
    r"(?=[A-Za-z0-9_\-]*[A-Za-z])"
    r"(?=[A-Za-z0-9_\-]*\d)"
    r"[A-Za-z0-9_\-]+\b"
)

# 整行排除: 这些上下文中的长串几乎都是哈希/版本号, 而非凭证
LINE_WHITELIST = re.compile(
    r"(integrity|sha512-|sha256-|sha1-|sha2-|md5|checksum|digest|"
    r"\"version\"|\"resolved\"|\"license\"|node_modules|"
    r"https?://|@\w+/|wheel|sdist)",
    re.I,
)

# 纯十六进制串（哈希特征）: 长度 >= 24 且全为 hex
HEX_TOKEN = re.compile(r"^\+?(0x)?[0-9a-fA-F]+$")

MAX_LINE_LEN = 4000
ENTROPY_THRESHOLD = 3.5


# ------------------------------------------------------------------
# 判定辅助
# ------------------------------------------------------------------

def shannon_entropy(text: str) -> float:
    """计算香农熵（比特/字符）

    随机凭证通常在 3.5~4.5 之间; 自然语言与结构化文本显著更低。
    """
    if not text:
        return 0.0
    counts = Counter(text)
    length = len(text)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _is_placeholder(text: str) -> bool:
    return bool(PLACEHOLDER_PATTERN.search(text))


def _mask(token: str) -> str:
    if len(token) <= 8:
        return "*" * len(token)
    return f"{token[:4]}{'*' * 8}{token[-2:]}"


def scan_line(line: str) -> List[Tuple[str, str]]:
    """扫描单行, 返回 [(风险类型, 脱敏片段)]

    占位符检查的作用域很关键:
      * 前缀/赋值命中时, 只检查【捕获到的值本身】—— 否则一行里只要
        出现 example/TODO 之类的注释词, 真实凭证就会被整条放行。
      * 高熵启发式命中率低, 才放宽为检查整行上下文。
    """
    findings: List[Tuple[str, str]] = []

    if len(line) > MAX_LINE_LEN:
        return findings

    # 1) 已知厂商前缀 —— 最高置信
    for m in SECRET_PREFIX.finditer(line):
        token = m.group(0)
        if _is_placeholder(token):
            continue
        findings.append(("已知凭证前缀", _mask(token)))
    if findings:
        return findings

    # 2) 凭证赋值形态
    for m in ASSIGNMENT_PATTERN.finditer(line):
        value = m.group(1)
        if _is_placeholder(value):
            continue
        findings.append(("凭证赋值", _mask(value)))
    if findings:
        return findings

    # 3) 高熵串（置信度较低, 依赖整行上下文排除噪声）
    if _is_placeholder(line) or LINE_WHITELIST.search(line):
        return findings

    for m in COMPACT_TOKEN.finditer(line):
        token = m.group(0)
        # 纯 hex 通常是哈希而非凭证
        if HEX_TOKEN.match(token):
            continue
        if shannon_entropy(token) >= ENTROPY_THRESHOLD:
            findings.append(("高熵疑似凭证", _mask(token)))
            break

    return findings


# ------------------------------------------------------------------
# 文件遍历
# ------------------------------------------------------------------

def _should_skip(path: Path) -> bool:
    if set(path.parts) & EXCLUDED_DIRS:
        return True
    if path.suffix.lower() in EXCLUDED_EXTS:
        return True
    if path.name in EXCLUDED_FILES or path.name in WHITELIST_FILES:
        return True
    return False


def iter_workspace_files() -> Iterable[Path]:
    for root, dirs, files in os.walk(PROJECT_ROOT):
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        for name in files:
            p = Path(root) / name
            if not _should_skip(p):
                yield p


def iter_staged_files() -> Iterable[Path]:
    """获取 git 暂存区中的文件"""
    try:
        out = subprocess.run(
            ["git", "diff", "--cached", "--name-only", "--diff-filter=ACM"],
            cwd=str(PROJECT_ROOT), capture_output=True, text=True, timeout=30,
        )
        if out.returncode != 0:
            return []
        for rel in out.stdout.splitlines():
            rel = rel.strip()
            if not rel:
                continue
            p = PROJECT_ROOT / rel
            if p.exists() and not _should_skip(p):
                yield p
    except Exception:
        return []


def _strip_paths(line: str) -> str:
    """剥离 URL 与文件路径, 避免把路径片段误判为凭证

    凭证不会包含路径分隔符, 但路径中的长文件名（如
    `2026-05-29-aetf-optimization-design.md`）容易命中高熵规则。
    """
    line = re.sub(r"[A-Za-z]:[\\/][^\s\"']*", " ", line)   # Windows 绝对路径
    line = re.sub(r"(?:https?://|www\.)\S+", " ", line)     # URL
    line = re.sub(r"[\w.\-]+(?:[\\/][\w.\-]+){1,}", " ", line)  # 相对路径
    return line


def _read_text_safe(path: Path):
    """安全读取文本

    返回 None 表示该文件应跳过（二进制、编码异常或乱码）。

    乱码场景: 日志文件常以 GBK 写入, 按 UTF-8 读会产生 mojibake,
    其字符分布随机、熵值偏高, 是高误报的重要来源。
    """
    try:
        raw = path.read_bytes()
    except Exception:
        return None

    if b"\x00" in raw[:8192]:  # 二进制文件
        return None

    for encoding in ("utf-8", "gbk", "latin-1"):
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        return None

    # 替换字符过多 -> 判定为乱码, 跳过
    if text.count("\ufffd") > 10:
        return None

    return text


def scan_file(path: Path) -> List[Tuple[int, str, str]]:
    results: List[Tuple[int, str, str]] = []
    text = _read_text_safe(path)
    if text is None:
        return results
    for lineno, line in enumerate(text.splitlines(), start=1):
        for kind, snippet in scan_line(_strip_paths(line)):
            results.append((lineno, kind, snippet))
    return results


# ------------------------------------------------------------------
# 主流程
# ------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(description="凭证泄露扫描器")
    parser.add_argument("--staged", action="store_true", help="只扫描 git 暂存区文件")
    parser.add_argument("--verbose", action="store_true", help="显示扫描文件数")
    parser.add_argument("--strict", action="store_true",
                        help="严格模式: 扫描器内部异常时返回 2(阻断) 而非静默放行")
    args = parser.parse_args()

    files = list(iter_staged_files()) if args.staged else list(iter_workspace_files())
    blocked: List[str] = []
    anomalies: List[str] = []

    for path in files:
        try:
            rel = path.relative_to(PROJECT_ROOT)
        except ValueError:
            rel = path
        try:
            findings = scan_file(path)
        except Exception as exc:
            # 单文件扫描异常: 宽松模式跳过, 严格模式记录待阻断
            if args.strict:
                anomalies.append(f"  {rel}  [scan-error]  {exc}")
            continue
        for lineno, kind, snippet in findings:
            blocked.append(f"  {rel}:{lineno}  [{kind}]  {snippet}")

    total = len(blocked)

    if total:
        print("=" * 64, file=sys.stderr)
        print(f"[凭证扫描] 发现 {total} 处疑似凭证, 已阻断本次提交", file=sys.stderr)
        print("=" * 64, file=sys.stderr)
        for line in blocked[:50]:
            print(line, file=sys.stderr)
        if total > 50:
            print(f"  ... 另有 {total - 50} 处", file=sys.stderr)
        print("", file=sys.stderr)
        print("处理建议:", file=sys.stderr)
        print("  1. 若为占位符: 改用 your_key / xxx 等占位写法", file=sys.stderr)
        print("  2. 若为真实凭证: 立即吊销轮换, 改为运行时输入", file=sys.stderr)
        print("  3. 若确认误报: 在行内加入占位标记或调整 scan_secrets.py", file=sys.stderr)
        print("", file=sys.stderr)
        print("紧急绕过（不推荐）: git commit --no-verify", file=sys.stderr)
        return 1

    scope = "暂存区" if args.staged else "工作区"
    if anomalies:
        print(f"[凭证扫描] {scope}扫描异常 {len(anomalies)} 个文件(严格模式, 已阻断)", file=sys.stderr)
        for line in anomalies[:50]:
            print(line, file=sys.stderr)
        print("处理建议: 检查文件权限/编码, 或临时移除 --strict (不推荐)", file=sys.stderr)
        return 2
    print(f"[凭证扫描] {scope}未发现疑似凭证（{len(files)} 个文件）")
    if args.verbose:
        print(f"[凭证扫描] 已扫描 {len(files)} 个文件")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:  # 扫描器异常不应阻断正常开发
        print(f"[凭证扫描] 扫描器异常, 跳过检查: {exc}", file=sys.stderr)
        # 严格模式下顶层异常同样阻断(如参数错误后的意外崩溃)
        sys.exit(2 if "--strict" in sys.argv else 0)
