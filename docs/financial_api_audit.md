# 金融数据 API 安全审计与使用限制报告

日期：2026-09-05　|　范围：`core/data/`、`app/api/`、配置、日志、Git 全历史

## 一、泄露审计结论：无泄露，1 个潜在风险点已修复

| 检查项 | 结果 |
|---|---|
| 腾讯行情/K线/搜索（qt.gtimg.cn / web.ifzq.gtimg.cn / smartbox.gtimg.cn） | ✅ 无凭证公开接口，仅 Referer 头 |
| 东方财富（push2his / push2 / 82.push2） | ✅ 无凭证公开接口，仅 Referer 头 |
| 新浪财经（hq.sinajs.cn，经 akshare） | ✅ 无凭证，需 Referer（2022 起） |
| akshare 全部上游 | ✅ 无凭证爬虫封装 |
| 悟道 MCP（stock.quicktiny.cn） | ✅ Bearer Token 仅走 Header，不进 URL/日志；`/wudao/status` 只返回布尔值 |
| `.env` / `.env.example` | ✅ `WUDAO_API_KEY=` 为空，无真实值 |
| Git 全历史（rev-list 全量 grep） | ✅ 从未提交过带值的 `WUDAO_API_KEY`，无 quicktiny token 物料 |
| 密钥扫描器（修复后全量 159 文件） | ✅ 0 命中 |
| logs/ 目录手动排查 | ✅ 无 Authorization/Bearer/token= 痕迹 |

**已修复的潜在泄露点**（MIMO 泄露同款模式）：
- `tests/test_wudao_integration.py` 原第 34 行在环境变量有值时打印真实 Key 前 4 位 + 总长度。已改为只输出"已配置 (脱敏, 长度 N 位)"，不回显任何片段。

**与 LLM 凭证的区别**：金融数据源全部无凭证，凭证治理（运行时输入/内存态/脱敏）仅适用于 LLM 与悟道 MCP；悟道当前仍读环境变量，若后续启用建议并入 `credential_store` 运行时注入体系。

## 二、各 API 使用限制（2026-09 调研，社区实测数据）

| 数据源 | 认证 | 频率限制 / 反爬 | 失败特征与恢复 |
|---|---|---|---|
| 东方财富 push2 系 | 无（需 Referer） | **串行 ≥1s+抖动（QPS≤2）**，批量 1.5~2s；高并发触发 `rc:102`/RemoteDisconnected；极端高频（约 4.5 万次/小时）IP 封禁可达 **20+ 小时**；不同子域独立 WAF | 换端点（本项目已配三端点 fallback）或等待解封 |
| 腾讯行情 qt.gtimg.cn | 无 | 批量单次约 ≤60 只；无官方 QPS | 温和频率基本不封 |
| 腾讯K线 web.ifzq.gtimg.cn | 无 | 连续 5000+ 次后返回空响应——**限流非封禁** | 降速或切新浪即可恢复 |
| 新浪 hq.sinajs.cn | 无（**必须 Referer**，否则 403） | 实测单 IP >50 次/分钟可能临时封禁 5 分钟~24 小时；竞价/尾盘时段阈值更低 | 检查 Referer + 降速 |
| akshare | 无 | 无官方配额，继承上游（东财/新浪/同花顺）反爬 | 随上游升级可能失效 |
| 悟道 MCP | Bearer Token | 商业套餐配额；客户端已识别 429 并重试 | 检查凭证/套餐 |

**项目侧既有节流**：数据池层 1.0s/次 + 批间 5s；预取层随机退避；快速失败护栏（120s 全局预算 + 连续 5 次熔断；行情补齐 150s + 连续 8 次熔断）。与东财 QPS≤2 的安全线一致。

## 三、监控看板使用说明

**后端**：`GET /api/v1/data-health/probe?force=true`
- 对 7 个数据源并发发一次最小探测请求（单源硬超时 6s，总预算 12s，线程池隔离）
- 状态语义：`ok`（<2.5s）/ `degraded`（慢）/ `down`（异常）/ `not_configured`（悟道无凭证，不算故障）/ `passive_only`（akshare 无独立端点，看被动统计）
- 结果缓存 30s；`force=true` 绕过
- 附加 `DataHealthMonitor` 被动统计（成功率/调用次数/平均延迟，来自运行期真实流量）
- 探测直连（`NO_PROXY=*`，与 provider.py 一致），东财走与业务相同的三端点 fallback

**前端**：侧边栏「API监控」页（`/apimonitor`）
- 汇总卡片：数据源总数/正常/降级/异常/未配置/探测耗时
- 明细表：状态、延迟（可排序）、被动成功率、认证方式、使用限制（悬停看详情）、最近错误
- 「立即探测」强制刷新；「自动刷新」每 30s 强制探测一次

**探测函数**：`core/data/api_probe.py`（限制清单 `API_LIMITS` 与探测注册表 `PROBES` 同文件维护）
