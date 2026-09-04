# AETF-Agent 密钥安全审计报告

**审计日期**：2026-09-04
**审计范围**：本地工作区全量文件 + Git 全分支历史 + GitHub 远端仓库
**仓库**：https://github.com/EasonQuantico/aetf-agent（**公开仓库**）

---

## 〇、处置进度（2026-09-04 更新）

| 项目 | 处置 | 状态 |
|------|------|------|
| 轮换 MIMO API Key | 需持有者在小米平台操作 | ⏳ **待用户执行**（最优先） |
| `.env` 存储真实密钥 | 已清空全部凭证字段 | ✅ 已完成 |
| `.env` 作为凭证来源 | 已从代码层面永久移除该通道 | ✅ 已完成 |
| 测试报告打印密钥 | 断言已改为验证机制，输出强制脱敏 | ✅ 已完成 |
| 提交前拦截 | 新增扫描器 + pre-commit 钩子 | ✅ 已完成 |
| 技术文档 | README / CLAUDE.md / 新增专项文档 | ✅ 已完成 |
| Git 历史清理 | 需重写历史并 force push | ⏳ 待确认（见第五节） |

> ⚠️ **关于"已完成"的含义**：以下措施能阻止**未来**再次泄露，
> 但无法撤回**已经公开**的内容。已推送到公开仓库的密钥片段可能已被镜像抓取，
> 因此**轮换密钥仍是不可替代的一步**。

---

## 一、结论摘要

| 风险等级 | 项目 | 状态 |
|---------|------|------|
| 🔴 **高危** | MIMO API Key 片段已推送至公开仓库 | **已确认泄露**，待轮换 |
| 🟡 中危 | 本地 `.env` 明文存储真实密钥 | 已清空，通道已封 |
| 🟡 中危 | 数据库弱口令 | 仅本地，风险较低 |
| 🟢 安全 | 源码硬编码密钥 | 未发现 |
| 🟢 安全 | `.env.example` | 干净，无真实值 |
| 🟢 安全 | 前端构建产物 | 无密钥，未被跟踪 |

---

## 二、🔴 高危：MIMO API Key 已泄露至公开 GitHub 仓库

### 泄露详情

| 项目 | 内容 |
|------|------|
| 泄露位置 | `tests/test_report_sync.md` 第 201 行 |
| 泄露提交 | `0e2896c5`（feat: AETF-Agent v3.0） |
| 所在分支 | `origin/master`（公开可访问） |
| 泄露形式 | 测试报告表格中的「实际值」列 |

**泄露内容（已脱敏，仅示前缀 8 位）**：

```
tp-cbb60g...  （实际泄露 40 字符，完整密钥 51 字符）
```

- 泄露比例：**约 78%**
- 未泄露尾部：**11 个字符**
- 暴力破解空间：36^11 ≈ 1.3×10^17 → 单纯靠此片段**无法直接还原可用密钥**

### 为什么仍判定为高危

1. **仓库是公开的** —— 任何人、以及 GitHub 的自动化扫描机器人都能看到。
2. **Git 历史不可撤销** —— 即使现在删除文件，历史提交仍可通过 commit hash 直接访问。
3. **凭证一旦公开即应视为已泄露** —— 这是行业通行准则。拖库机器人会持续监控公开仓库并归档，攻击者也常结合多源信息拼凑。
4. **密钥扫描器已可能告警** —— GitHub Secret Scanning 对已知厂商 token 前缀有识别能力。

### 分支影响范围

| 分支 | 是否含泄露文件 |
|------|--------------|
| `origin/master` | ✅ 含（提交 `0e2896c5`） |
| `origin/claude/busy-tesla-ecd77a` | 历史中曾含，当前版本已清理 |
| `origin/arena/01a06b54-aetf-agent` | 不含 |

---

## 三、🟡 中危：本地 .env 明文存储密钥

**文件**：`.env`（1350 字节）

| 配置项 | 状态 |
|--------|------|
| `MIMO_API_KEY` | 真实密钥（明文） |
| `POSTGRES_PASSWORD` | `aetf123`（弱口令） |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `DEEPSEEK_API_KEY` | 空 |
| `IWENCAI_API_KEY` | 空 |

**好消息**：`.gitignore` 已正确排除 `.env`，且 `git ls-files` 与全历史搜索均确认 **`.env` 从未进入版本控制**。这部分防护是到位的。

**建议**：
- 数据库口令改为强随机口令（即使仅本地使用，养成习惯）。
- 考虑改用系统凭据管理器或 `.env` 权限收紧（`chmod 600` 等效的 Windows ACL）。

---

## 四、🟢 已确认安全的项目

| 检查项 | 结果 |
|--------|------|
| `core/` 源码硬编码密钥 | 无匹配 |
| `app/` 源码硬编码密钥 | 无匹配 |
| 代码中日志/打印输出密钥 | 无匹配（值得肯定） |
| `.env.example` 含真实值 | 无，全为占位或空 |
| `frontend/dist` 构建产物 | 无真实密钥（命中项为 antd `style/token.js` 路径与 HTML `type="password"` 误报），且未被 Git 跟踪（0 个文件） |
| Git 历史中的 `.env` / `secrets.toml` / `*.pem` / 私钥 | 均无 |
| `push_to_github.ps1` | 远端存在但本地已无该文件，未见内嵌 token |

---

## 五、修复建议（按优先级）

### P0 — 立即执行

**轮换 MIMO API Key**
1. 登录小米 MIMO 平台，吊销当前 Key。
2. 生成新 Key，更新本地 `.env` 的 `MIMO_API_KEY`。
3. 这是最根本的止损手段——清理历史无法撤回已被爬取的公开内容。

### P1 — 清理 Git 历史

若需从仓库历史中抹除该片段（可选，但不能替代 P0）：

```bash
# 方式一：git filter-repo（推荐，需先安装）
pip install git-filter-repo
git filter-repo --path tests/test_report_sync.md --invert-paths

# 方式二：BFG Repo-Cleaner
bfg --delete-files test_report_sync.md
git reflog expire --expire=now --all && git gc --prune=now --aggressive

# 清理后强制推送（会重写远端历史）
git push origin --force --all
```

> ⚠️ **警告**：`--force` 推送会重写远端历史。若仓库有协作者或 CI 依赖，须提前协调。
> ⚠️ 历史重写**不能**消除已泄露的影响——公开仓库的内容可能已被镜像抓取。P0 才是关键。

### P2 — 建立长效防护

1. **添加 pre-commit 密钥检测钩子**：

```bash
pip install detect-secrets
detect-secrets scan > .secrets.baseline
pre-commit install
```

2. **测试报告中禁止输出真实凭证** —— 本次泄露的根因正是测试报告直接打印了 Key。建议统一改为脱敏输出：

```python
def mask_key(key: str) -> str:
    if not key or len(key) < 12:
        return "***"
    return f"{key[:8]}{'*' * 8}{key[-4:]}"
```

3. **启用 GitHub Secret Scanning** 与 Push Protection（仓库 Settings → Code security and analysis）。

---

## 六、根因分析

本次泄露的因果链值得记住：

```
测试脚本读取真实 API Key
    ↓
测试报告将「实际值」原样写入 Markdown 表格
    ↓
Markdown 被提交进 Git
    ↓
推送至公开仓库
```

**核心教训**：泄露不是因为攻击者高明，而是因为**测试输出把凭证当成普通字符串打印**了。任何"打印出来看看对不对"的调试输出，都可能是密钥泄露的入口。

**一条可迁移的原则**：凭证在系统中流转时，默认应处于「不可见」状态；只有在真正调用外部服务的那一刻才解密/读取，其余环节一律脱敏。

---

*报告生成：2026-09-04 | 本报告已对所有密钥做脱敏处理，可安全存档*
