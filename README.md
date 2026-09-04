# AETF-Agent

[![License](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)
[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18-blue.svg](https://react.dev/)

AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台。

## 项目定位

面向 A 股行业 ETF 的 AI 增强型研究辅助与策略验证平台。**不做自动交易，不直接预测涨跌**——聚焦研究辅助、因子分析、信号聚合、风险提示、回测验证、决策解释。

## 核心功能

| 功能模块 | 说明 |
|---------|------|
| **数据池** | ETF Top 100（按涨幅排序）+ Stock 持仓穿透分析 |
| **评分系统** | 量化因子 70% + Agent 意见 20% + 情绪微调 10% |
| **Agent 分析** | 巴菲特 / 芒格混合型 + 技术 / 估值 / 风险规则型 |
| **回测验证** | MACD、布林带、网格、买入持有四策略对比 |
| **ETF 筛选** | 8 大行业 × 36 赛道分类体系 |
| **历史记录** | 分析结果与数据池的持久化管理 |
| **Excel 导出** | 红涨绿跌颜色编码 |

## 技术栈

| 层次 | 技术选型 |
|------|----------|
| 后端框架 | FastAPI |
| 数据获取 | akshare（多源降级：腾讯 / 新浪 / 东财） |
| 盘前预加载 | APScheduler + Parquet 持久化 |
| 数据存储 | DuckDB + Parquet |
| Agent 编排 | LangGraph + asyncio |
| 量化分析 | Pandas + NumPy |
| 回测引擎 | 自建（支持 MACD / 布林带 / 网格 / 买入持有） |
| 前端 | React 18 + TypeScript + Vite + Ant Design 5 |
| 兼容前端 | Streamlit + Plotly |
| LLM 后端 | OpenAI / Anthropic / DeepSeek / Ollama / MIMO（小米） |

## 快速开始

### 环境要求

- Python 3.10+
- Node.js 18+
- npm 或 yarn

### 1. 安装依赖

```bash
cd aetf-agent

# 安装 Python 依赖
pip install -r requirements.txt

# 安装前端依赖
cd frontend && npm install && cd ..
```

### 2. 配置环境变量

```bash
cp .env.example .env
```

> ### 🔐 关于 API Key（请务必阅读）
>
> 本项目**不将任何 API Key 写入配置文件**。密钥由使用者在运行时输入：
>
> 1. 启动服务，打开前端页面
> 2. 进入左侧菜单 **「模型设置」**
> 3. 选择服务商 → 粘贴 API Key → 先点 **「测试连接」** 验证 → 再点 **「测试并保存」**
>
> **密钥处理规则：**
>
> | 规则 | 说明 |
> |------|------|
> | 存储位置 | 仅保存在服务端进程**内存**中 |
> | 是否落盘 | 否——不写入 `.env`、数据库、日志或任何文件 |
> | 生命周期 | 服务重启后失效，需重新输入 |
> | 优先级 | 运行时输入 > 环境变量（默认禁用） |
> | `.env` 文件 | **已永久移出凭证链**——即使文件里残留旧值也不会被采纳 |
> | 回显策略 | 所有状态与日志中的密钥均**脱敏**显示 |
>
> 无界面环境（CI / 定时任务）可通过环境变量注入，但需先开启开关：
>
> ```bash
> # 1) 开启环境变量凭证通道（默认关闭）
> export AETF_ALLOW_ENV_CREDENTIALS=true        # Linux / macOS
> $env:AETF_ALLOW_ENV_CREDENTIALS="true"        # Windows PowerShell
>
> # 2) 注入凭证
> export MIMO_API_KEY="your_key"                # Linux / macOS
> $env:MIMO_API_KEY="your_key"                  # Windows PowerShell
> ```
>
> 若未配置密钥，量化分析、回测、数据池等**核心功能不受影响**，
> 仅 AI 增强解读（个股研报摘要、情绪分析）会自动降级跳过。
>
> **连接检查机制**：保存凭证前会自动探测目标服务，返回连通性、
> 鉴权状态、响应延迟与可用模型列表。连接失败时不会写入凭证，
> 避免"填错了却不知道"。详见 [docs/llm-credentials.md](docs/llm-credentials.md)。

主要配置项（**.env 中不含任何密钥**）：

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `LLM_PROVIDER` | LLM 提供商 | `mimo` |
| `MIMO_MODEL` | 默认模型名 | `mimo-v2.5` |
| `INITIAL_CAPITAL` | 回测初始资金 | `1000000` |
| `COMMISSION_RATE` | 佣金率 | `0.00025` |
| `SLIPPAGE_RATE` | 滑点率 | `0.0001` |
| `RISK_FREE_RATE` | 无风险利率 | `0.03` |

### 3. 启动服务

```bash
# Windows 双击启动（推荐）
run.bat

# 或手动启动 — React 前端 + API 后端
python run.py --frontend-react --api-only --no-browser

# 或分别启动
# 终端 1 — FastAPI 后端
python -m app.main

# 终端 2 — React 前端（开发模式）
cd frontend && npm run dev
```

启动后访问：

- **API 文档**：http://localhost:8000/docs
- **React 前端**：http://localhost:5173

### 4. 预加载数据

```bash
# 通过 API 触发
curl -X POST http://localhost:8000/api/v1/prefetch/run

# 查看预加载状态
curl http://localhost:8000/api/v1/prefetch/status
```

## 项目结构

```
aetf-agent/
├── run.py                    # 入口 — 启动 FastAPI + React
├── run.bat                   # Windows 启动脚本
├── requirements.txt          # Python 依赖
├── .env.example              # 环境变量模板
│
├── app/                      # 应用层
│   ├── main.py               # FastAPI 应用
│   ├── config/
│   │   └── settings.py       # Pydantic BaseSettings
│   └── api/                  # API 路由
│       ├── pool.py           # 数据池 API
│       ├── scoring.py        # 评分 API
│       ├── analysis.py       # Agent 分析 API
│       ├── backtest.py       # 回测 API
│       ├── history.py        # 历史记录 API
│       ├── scan.py           # ETF 筛选 API
│       ├── report.py         # 报告生成 API
│       └── health.py         # 健康检查 API
│
├── core/                     # 核心业务逻辑
│   ├── backtest/             # 回测系统
│   │   ├── strategies/       # 策略（MACD / 布林带 / 网格 / 买入持有）
│   │   ├── compare.py        # 多策略对比引擎
│   │   ├── engine/           # 回测引擎
│   │   └── reports/          # 回测报告生成
│   ├── data/
│   │   ├── astock/           # 多源数据提供者
│   │   ├── pool/             # 数据池（ETF + Stock）
│   │   └── prefetch/         # 盘前预加载系统
│   ├── agents/
│   │   ├── hybrid/           # Buffett / Munger 混合型 Agent
│   │   ├── rule_based/       # Technical / Valuation / Risk 规则型 Agent
│   │   ├── llm/              # LLM 客户端与 Agent
│   │   └── portfolio_manager.py  # 信号汇总 + 最终建议
│   ├── scoring/              # 评分系统
│   ├── quant/                # 量化分析
│   ├── export/               # 历史与报告导出
│   └── workflows/            # LangGraph 工作流
│
├── frontend/                 # React 前端
│   ├── src/
│   │   ├── pages/            # 7 个页面
│   │   ├── components/       # PoolTable / IndustryPie / ChangeHist
│   │   └── services/         # API 客户端
│   └── package.json
│
├── tests/                    # 测试套件
├── exports/                  # 生成的导出文件
└── database/                 # 数据存储
```

## API 接口

### 数据池

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/pool/etf` | GET | ETF 数据池（Top N by gain） |
| `/api/v1/pool/stock` | GET | Stock 数据池（持仓穿透） |
| `/api/v1/pool/export/etf` | GET | 导出 ETF 池到 Excel |
| `/api/v1/pool/export/stock` | GET | 导出 Stock 池到 Excel |

### 评分

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/scoring/pool` | GET | 评分数据池 |
| `/api/v1/scoring/industry` | GET | 行业分布分析 |

### Agent 分析

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/agent/run` | POST | ETF 完整 Agent 分析 |
| `/api/v1/agent/batch` | POST | 批量 Agent 分析 |
| `/api/v1/agent/stock` | POST | 个股深度分析（Buffett + Munger） |

### 回测

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/backtest/single` | POST | 单只 ETF / 个股回测 |
| `/api/v1/backtest/compare` | POST | 多策略回测对比 |
| `/api/v1/backtest/portfolio` | POST | 组合回测 |

### 历史记录

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/history/{module}` | GET | 列出历史记录 |
| `/api/v1/history/{module}/{id}` | GET | 获取单条记录 |
| `/api/v1/history/save` | POST | 保存记录 |
| `/api/v1/history/{module}/{id}` | DELETE | 删除记录 |

### ETF 筛选

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/scan/etf` | GET | ETF 筛选（8 行业 × 36 赛道） |

### 模型设置（LLM 凭证与连接检查）

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/llm/providers` | GET | 支持的服务商清单与默认参数 |
| `/api/v1/llm/status` | GET | 当前凭证配置状态（密钥已脱敏） |
| `/api/v1/llm/credentials` | POST | 注入凭证（仅内存，不落盘） |
| `/api/v1/llm/credentials` | DELETE | 清除凭证 |
| `/api/v1/llm/check` | POST | 连接检查，支持"先测后存" |

连接检查会探测目标服务并返回连通性、鉴权状态、响应延迟与可用模型列表，
失败时不会写入凭证。详见 [docs/llm-credentials.md](docs/llm-credentials.md)。

### 预加载管理

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/prefetch/run` | POST | 手动触发预加载 |
| `/api/v1/prefetch/status` | GET | 查看预加载状态 |

### 健康检查

| 接口 | 方法 | 说明 |
|------|------|------|
| `/health` | GET | 健康检查 |

## 前端页面

| 路径 | 页面 | 说明 |
|------|------|------|
| `/` | Home | 系统状态总览 |
| `/pool` | Data Pool | ETF + Stock 双标签页，图表可视化，Excel 导出 |
| `/scan` | ETF Filter | 8 行业 × 36 赛道 ETF 筛选 |
| `/analysis` | Stock Analysis | 输入股票代码，Agent 深度分析 |
| `/scoring` | Scoring Summary | 行业分布图表，Agent 评分汇总 |
| `/backtest` | Backtest | MACD vs 布林带 vs 网格 vs Hold 策略对比 |
| `/history` | History | 管理已保存的分析和数据池 |

## 回测策略

| 策略 | 买入条件 | 卖出条件 |
|------|---------|---------|
| MACD | MA5 / MA20 金叉 | MA5 / MA20 死叉 |
| Bollinger | 触及下轨（MA20 - 2 × std） | 触及上轨（MA20 + 2 × std） |
| Grid | 价格下跌超过阈值时加仓 | 价格上涨超过阈值时减仓 |
| Hold | 买入持有（基准） | — |

回测支持参数调整：

- MACD：快线周期、慢线周期、信号线周期
- 布林带：窗口期、标准差倍数
- 网格：最小价格变动阈值、单次买入比例

## Agent 体系

| 类型 | Agent | 说明 |
|------|-------|------|
| 混合型 | 巴菲特 Agent | ROE / PB 规则 + 护城河 LLM 解释 |
| 混合型 | 芒格 Agent | 逆向思维规则 + 多元验证 LLM |
| 规则型 | 技术指标 Agent | RSI / MACD / ADX 纯规则计算 |
| 规则型 | 风险 Agent | VaR / 波动率 / 流动性量化 |
| 规则型 | 估值 Agent | PE / PB / PS 分位数比对 |
| 汇总 | Portfolio Manager | 信号汇总 + 最终建议 |

## 评分机制

```
最终评分 = 量化因子评分 × 70% + Agent 意见评分 × 20% + 新闻情绪微调 × 10%
```

量化因子子权重：

| 因子 | 子权重 | 说明 |
|------|--------|------|
| 动量因子 | 15% | 近 30 / 15 / 7 日收益率 |
| 估值因子 | 20% | PE / PB 分位数 |
| 资金因子 | 15% | 主力净流入 / 北向资金 |
| 趋势因子 | 10% | 均线排列 / ADX |
| 波动因子 | 10% | 波动率 / VaR |

## 数据池

### ETF 数据池

- Top 100 ETF 按日涨幅排序
- T + 0 标记机制
- Excel 导出带颜色编码（红涨绿跌）

### Stock 数据池

- 持仓穿透（≥3 次重复出现）
- 市场分类：A 股 / 港股 / 美股
- 涨跌幅渐变颜色显示

## 测试

```bash
# 运行全量测试
python tests/run_all_tests.py

# 运行指定测试
python tests/test_prefetch.py
python tests/test_backtest.py
python tests/test_scoring.py
python tests/test_data_pool.py

# 运行导入测试
python tests/test_comprehensive.py
```

## 环境变量

完整配置项请参考 `.env.example`，主要包括：

| 类别 | 变量 | 说明 |
|------|------|------|
| LLM | `LLM_PROVIDER` | LLM 提供商（openai / anthropic / deepseek / ollama / mimo） |
| LLM | `MIMO_MODEL` | MIMO 模型名 |
| LLM | `OLLAMA_BASE_URL` | Ollama 服务地址（本地部署，无需密钥） |
| 回测 | `INITIAL_CAPITAL` | 初始资金 |
| 回测 | `COMMISSION_RATE` | 佣金率 |
| 回测 | `SLIPPAGE_RATE` | 滑点率 |
| 评分 | `QUANT_FACTOR_WEIGHT` | 量化因子权重 |
| 评分 | `AGENT_OPINION_WEIGHT` | Agent 意见权重 |

> ⚠️ **上表不含任何密钥类变量，这是刻意设计。**
> API Key 一律通过前端「模型设置」页面在运行时输入，或由环境变量注入。
> 详见 [docs/credential-security.md](docs/credential-security.md)。
| 评分 | `SENTIMENT_ADJUST_WEIGHT` | 情绪微调权重 |
| 存储 | `DUCKDB_PATH` | DuckDB 数据库路径 |
| 缓存 | `CACHE_TTL_REALTIME` | 实时数据缓存时间 |
| 缓存 | `CACHE_TTL_DAILY` | 日线数据缓存时间 |

## 数据流架构

```
┌─────────────────────────────────────────────────────────────────┐
│                        数据层                                    │
├─────────────────────────────────────────────────────────────────┤
│  akshare / 腾讯 / 新浪 / 东财                                    │
│       ↓                                                         │
│  AStockDataProvider（多源降级）                                   │
│       ↓                                                         │
│  PrefetchStore（内存 + Parquet 双层存储）                         │
│       ↓                                                         │
│  每日缓存（database/daily_cache/）                               │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                        业务层                                    │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐        │
│  │ 数据池   │  │ 评分系统 │  │ Agent    │  │ 回测引擎 │        │
│  │ ETF/Stock│  │ 量化+Agent│  │ Buffett  │  │ MACD     │        │
│  │ 持仓穿透 │  │ +情绪     │  │ Munger   │  │ Bollinger│        │
│  └──────────┘  └──────────┘  │ Technical│  │ Grid     │        │
│       ↓              ↓        │ Risk     │  │ Hold     │        │
│       ↓              ↓        └──────────┘  └──────────┘        │
│       ↓              ↓              ↓              ↓            │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │              Portfolio Manager（信号汇总）                │    │
│  └─────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────┘
                              ↓
┌─────────────────────────────────────────────────────────────────┐
│                        展示层                                    │
├─────────────────────────────────────────────────────────────────┤
│  React 前端（Ant Design 5）                                      │
│  7 个页面：首页 / 数据池 / ETF筛选 / 个股分析 / 评分 / 回测 / 历史 │
│                                                                  │
│  Streamlit 前端（兼容保留）                                       │
└─────────────────────────────────────────────────────────────────┘
```

## 免责声明

本项目仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议。所有 Agent 分析信号仅为量化研究参考，不代表任何交易推荐。股市有风险，投资需谨慎。过往回测表现不代表未来收益。

## License

[MIT](./LICENSE)
