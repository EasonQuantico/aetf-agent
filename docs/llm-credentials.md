# LLM 凭证管理与连接检查

> 适用范围：AETF-Agent 全项目
> 最后更新：2026-09-04

---

## 一、设计背景

项目曾发生一次真实的凭证泄露，因果链如下：

```
API Key 被写入 .env
    ↓
测试脚本读取该值
    ↓
测试报告把「实际值」原样打印进 Markdown 表格
    ↓
Markdown 被提交并推送到公开仓库
```

泄露的不是代码漏洞，而是**流程漏洞**：凭证在系统中流转时被当作普通字符串处理，
最终出现在了一份本该公开的文档里。

这次事件后确立了三条原则，贯穿本项目的所有凭证相关代码：

1. **单一来源** —— 凭证只由使用者在运行时输入，不存在第二个入口。
2. **最小暴露** —— 凭证只在真正调用外部服务的那一刻被读取，其余环节一律脱敏。
3. **默认拒绝** —— 任何自动化通道（环境变量、配置文件）默认关闭，需显式开启。

---

## 二、凭证来源与优先级

```
    运行时用户输入（内存态）
            │  唯一默认来源
            ▼
    环境变量  ── 默认禁用，需 AETF_ALLOW_ENV_CREDENTIALS=true
            │
            ▼
    .env 文件  ── 已永久禁用，不再作为凭证来源
```

| 来源 | 默认状态 | 说明 |
|------|---------|------|
| 运行时输入 | ✅ 启用 | 通过前端「模型设置」或 `POST /api/v1/llm/credentials` 注入 |
| 环境变量 | ❌ 禁用 | 需设置 `AETF_ALLOW_ENV_CREDENTIALS=true` 才生效 |
| `.env` 文件 | 🚫 永久禁用 | 即使文件中残留旧值，解析时也会被忽略 |

**为什么 `.env` 被永久移除？**

因为它是本次泄露的直接成因。只要这个回退通道存在，"凭证由使用者输入"就只是一句
口号——使用者不输入也能跑，而文件里的密钥随时可能被日志、测试报告或导出功能
带出去。移除通道比"提醒用户小心"可靠得多。

实现见 `app/config/credentials.py::resolve_api_key`。

---

## 三、使用方式

### 3.1 图形界面（推荐）

1. 启动服务，打开前端页面
2. 进入左侧菜单 **「模型设置」**
3. 选择服务商 → 粘贴 API Key
4. 点击 **「测试连接」** 验证连通性
5. 验证通过后点击 **「测试并保存」**

### 3.2 API 调用

```bash
# 1) 先测后存（推荐）
curl -X POST http://localhost:8000/api/v1/llm/check \
  -H "Content-Type: application/json" \
  -d '{"provider":"mimo","api_key":"你的密钥","save":true}'

# 2) 直接注入（不做连通性验证）
curl -X POST http://localhost:8000/api/v1/llm/credentials \
  -H "Content-Type: application/json" \
  -d '{"provider":"mimo","api_key":"你的密钥"}'

# 3) 查询状态（响应中的密钥一律脱敏）
curl http://localhost:8000/api/v1/llm/status

# 4) 清除凭证
curl -X DELETE "http://localhost:8000/api/v1/llm/credentials?provider=mimo"
```

### 3.3 无界面环境

```bash
export AETF_ALLOW_ENV_CREDENTIALS=true
export MIMO_API_KEY="your_key"
python run.py
```

---

## 四、连接检查机制

### 4.1 检查什么

连接检查（connection check）在正式调用模型之前，探测目标服务是否可用，
把"调用到一半才发现密钥填错"的试错成本前移。

实现见 `core/agents/llm/connection_checker.py`。

### 4.2 状态机

| 状态 | 含义 | 典型原因 |
|------|------|---------|
| `ok` | 连通且鉴权通过 | — |
| `missing_key` | 未配置凭证 | 使用者尚未输入 |
| `auth_failed` | 服务可达但凭证无效 | Key 错误、过期、被吊销 |
| `unreachable` | 网络不可达 | DNS 失败、连接被拒、服务未启动 |
| `timeout` | 探测超时 | 网络慢、API Base 填错 |
| `error` | 其他异常 | 响应解析失败等 |

### 4.3 探测策略

```
GET {api_base}/models     ← 优先，不消耗对话 token
        │
        ├─ 200      → ok，顺带返回可用模型列表
        ├─ 401/403  → auth_failed
        └─ 404      → 降级：POST /chat/completions（max_tokens=1）
```

降级探测只请求 1 个 token，几乎不产生费用，用于兼容不提供 `/models` 端点的服务。

### 4.4 响应示例

```json
{
  "ok": true,
  "status": "ok",
  "provider": "mimo",
  "model": "mimo-v2.5",
  "base_url": "https://token-plan-cn.xiaomimimo.com/v1",
  "masked_key": "tp-cb********7b",
  "key_configured": true,
  "latency_ms": 342,
  "message": "连接成功（342ms）",
  "models": ["mimo-v2.5", "mimo-chat"],
  "checked_at": "2026-09-04T21:30:12"
}
```

注意 `masked_key` 字段——**响应中绝不回传明文凭证**，这是硬性约束。

### 4.5 模型名校验

服务连通但目标模型不在可用列表中时，返回 `warning` 字段提示：

> 服务已连通，但模型 'mimo-v2.5' 不在可用列表（共 3 个）中，调用可能失败。

这解决了一类隐蔽问题：服务是通的、Key 是对的，但模型名拼错了。

---

## 五、支持的模型服务商

| Provider | 需要 API Key | 默认 API Base | 默认模型 |
|----------|:------------:|---------------|---------|
| `mimo` | ✅ | `https://token-plan-cn.xiaomimimo.com/v1` | `mimo-v2.5` |
| `openai` | ✅ | `https://api.openai.com/v1` | `gpt-4o-mini` |
| `deepseek` | ✅ | `https://api.deepseek.com/v1` | `deepseek-chat` |
| `anthropic` | ✅ | `https://api.anthropic.com/v1` | `claude-3-haiku-20240307` |
| `ollama` | ❌ | `http://localhost:11434` | `qwen2.5:7b` |

---

## 六、安全约定（开发者必读）

在修改任何与凭证相关的代码时，必须遵守以下约定：

### 6.1 禁止事项

- ❌ 把凭证写入任何文件（含 `.env`、日志、测试报告、导出文件）
- ❌ 在日志、异常信息、API 响应中原样输出凭证
- ❌ 把凭证存入数据库、缓存或前端存储
- ❌ 在测试报告中打印凭证的"实际值"

### 6.2 必须遵守

- ✅ 对外输出凭证一律经 `mask_key()` 处理
- ✅ 异常信息写日志前经 `sanitize_error()` 清洗
  （HTTP 异常常把含 `?api_key=xxx` 的请求 URL 回显出来）
- ✅ 凭证只在调用外部服务的那一刻读取，不长期固化在对象里

### 6.3 脱敏规则

```python
from app.config.credentials import mask_key

# 示例值全部为虚构占位, 文档中不得出现任何真实凭证片段
mask_key("tp-example1234567890")   # -> "tp-e********90"
mask_key("abc")                    # -> "***"
mask_key(None)                     # -> None
```

---

## 七、纵深防御

除代码层面约束外，项目还部署了两道外部闸门：

### 7.1 提交前扫描（pre-commit）

每次 `git commit` 前自动扫描暂存区，发现疑似凭证即阻断提交。

```bash
# 安装钩子（已配置，克隆后执行一次即可）
git config core.hooksPath .githooks

# 手动扫描
python scripts/scan_secrets.py --staged    # 暂存区
python scripts/scan_secrets.py             # 全工作区
```

判定分三层，按置信度递减：

1. **已知厂商前缀** —— `sk-`、`tp-`、`ghp_`、`AKID` 等，命中即拦截
2. **凭证赋值形态** —— `password: str = "xxx"` 等
3. **高熵串** —— 香农熵 ≥ 3.5，配合上下文排除（哈希、路径、URL）

设计上刻意追求**低误报**：误报泛滥的钩子会迫使开发者用 `--no-verify` 绕过，
反而比没有钩子更危险。

### 7.2 .gitignore 排除

`.env` 及所有变体、凭证类文件（`*.pem`、`*.key`、`secrets.toml`）、
测试报告产物（`tests/test_report*.md`）均已排除。

---

## 八、排障

| 现象 | 原因 | 处理 |
|------|------|------|
| 提示"未检测到 API Key" | 尚未输入凭证 | 到「模型设置」输入 |
| 连接检查返回 `auth_failed` | Key 无效或已过期 | 到服务商平台重新生成 |
| 连接检查返回 `timeout` | 网络问题或 API Base 错误 | 检查网络与 Base URL |
| 服务重启后 AI 功能失效 | 凭证为内存态，符合预期 | 重新输入 |
| 环境变量注入无效 | 未开启开关 | 设置 `AETF_ALLOW_ENV_CREDENTIALS=true` |
| 提示模型不在可用列表 | 模型名错误或未拉取 | 核对模型名 |

---

## 九、相关文件

| 文件 | 职责 |
|------|------|
| `app/config/credentials.py` | 凭证存储、脱敏、优先级仲裁 |
| `app/config/settings.py` | LLM 配置与脱敏快照 |
| `core/agents/llm/connection_checker.py` | 连接检查（同步 / 异步） |
| `core/agents/llm/llm_client.py` | LLM 客户端封装与凭证指纹 |
| `app/api/llm.py` | 凭证与连接检查 API |
| `scripts/scan_secrets.py` | 提交前凭证扫描器 |
| `.githooks/pre-commit` | 提交拦截钩子 |
| `tests/test_credential_policy.py` | 凭证策略回归测试 |
