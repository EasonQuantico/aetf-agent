# AETF-Agent

AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台

## 项目定位

面向 A 股行业 ETF 的 AI 增强型研究辅助与策略验证平台。不做自动交易，不直接预测涨跌——聚焦研究辅助、因子分析、信号聚合、风险提示、回测验证、决策解释。

## 功能特性

- **数据池** -- ETF Top 100（按涨幅排序）+ Stock 持仓穿透分析
- **评分系统** -- 量化因子 70% + Agent 意见 20% + 情绪微调 10%
- **Agent 分析** -- 巴菲特/芒格/格雷厄姆/林奇混合型 + 技术/估值/风险规则型
- **回测验证** -- MACD、布林带、买入持有三策略对比
- **ETF 筛选** -- 8 大行业 x 36 赛道分类体系
- **Excel 导出** -- 红涨绿跌颜色编码
- **历史记录** -- 分析结果与数据池的持久化管理

## 技术栈

| 层次 | 技术选型 |
|------|----------|
| 后端框架 | FastAPI |
| 数据获取 | akshare（多源降级：腾讯/新浪/东财） |
| 盘前预加载 | APScheduler + Parquet 持久化 |
| 数据存储 | DuckDB + Parquet |
| Agent 编排 | LangGraph + asyncio |
| 量化分析 | Pandas + NumPy |
| 回测引擎 | 自建 |
| 前端 | React + TypeScript + Vite + Ant Design |
| 兼容前端 | Streamlit + Plotly |
| LLM 后端 | OpenAI / Anthropic / DeepSeek / Ollama / MIMO |

## 快速开始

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
# 编辑 .env 文件，填入 LLM API Key 等配置
```

### 3. 启动服务

```bash
# Windows 双击启动（推荐）
run.bat

# 或手动启动 -- React 前端 + API 后端
python run.py --frontend-react --api-only --no-browser

# 或分别启动
# 终端 1 -- FastAPI 后端
python -m app.main

# 终端 2 -- React 前端（开发模式）
cd frontend && npm run dev
```

启动后访问：
- API 文档：http://localhost:8000/docs
- React 前端：http://localhost:5173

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
├── run.py                    # 入口 -- 启动 FastAPI + React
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
│       └── report.py         # 报告生成 API
│
├── core/                     # 核心业务逻辑
│   ├── backtest/             # 回测系统
│   │   ├── strategies/       # 策略 (Bollinger / MACD / Hold)
│   │   ├── compare.py        # 多策略对比引擎
│   │   ├── engine/           # 回测引擎
│   │   └── metrics/          # 绩效指标
│   ├── data/
│   │   ├── astock/           # 多源数据提供者
│   │   ├── pool/             # 数据池 (ETF + Stock)
│   │   └── prefetch/         # 盘前预加载系统
│   ├── agents/
│   │   ├── hybrid/           # Buffett / Munger / Graham / Lynch
│   │   ├── rule_based/       # Technical / Valuation / Risk
│   │   ├── llm/              # LLM 客户端与 Agent
│   │   └── portfolio_manager.py
│   ├── scoring/              # 评分系统
│   ├── quant/                # 量化分析
│   ├── export/               # 历史与报告导出
│   └── workflows/            # LangGraph 工作流
│
├── frontend/                 # React 前端
│   ├── src/
│   │   ├── pages/            # 6 个页面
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
| `/api/v1/agent/stock` | POST | Stock 深度分析 |

### 回测

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/backtest/compare` | POST | 多策略回测对比 |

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
| `/api/v1/scan/etf` | GET | ETF 筛选（8 行业 x 36 赛道） |

### 报告

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/report/generate` | POST | 生成分析报告 |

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
| `/analysis` | Stock Analysis | 输入股票代码，Agent 深度分析 |
| `/scoring` | Scoring Summary | 行业分布图表，Agent 评分汇总 |
| `/backtest` | Backtest Comparison | MACD vs Bollinger vs Hold 策略对比 |
| `/history` | History Records | 管理已保存的分析和数据池 |

## 数据池

### ETF 数据池

- Top 100 ETF 按日涨幅排序
- T+0 标记机制
- Excel 导出带颜色编码（红涨绿跌）

### Stock 数据池

- 持仓穿透（>=3 次重复出现）
- 市场分类：A 股 / 港股 / 美股
- 涨跌幅渐变颜色显示

## 回测策略

| 策略 | 买入条件 | 卖出条件 |
|------|---------|---------|
| MACD | MA5/MA20 金叉 | MA5/MA20 死叉 |
| Bollinger | 触及下轨（MA20 - 2*std） | 触及上轨（MA20 + 2*std） |
| Hold | 买入持有（基准） | -- |

## Agent 体系

| 类型 | Agent | 说明 |
|------|-------|------|
| 混合型 | 巴菲特 Agent | ROE/PB 规则 + 护城河 LLM 解释 |
| 混合型 | 芒格 Agent | 逆向思维规则 + 多元验证 LLM |
| 混合型 | 格雷厄姆 Agent | 清算价值规则 + 价值判断 LLM |
| 混合型 | 林奇 Agent | PEG 规则 + 成长逻辑 LLM |
| 规则型 | 技术指标 Agent | RSI/MACD/ADX 纯规则计算 |
| 规则型 | 风险 Agent | VaR/波动率/流动性量化 |
| 规则型 | 估值 Agent | PE/PB/PS 分位数比对 |
| LLM 型 | 新闻分析 Agent | 标题摘要 + 情感极性 |
| LLM 型 | 情绪分析 Agent | 市场情绪综合判断 |
| 汇总 | Portfolio Manager | 信号汇总 + 最终建议 |

## 评分机制

```
最终评分 = 量化因子评分 x 70% + Agent 意见评分 x 20% + 新闻情绪微调 x 10%
```

量化因子子权重：

| 因子 | 子权重 | 说明 |
|------|--------|------|
| 动量因子 | 15% | 近 30/15/7 日收益率 |
| 估值因子 | 20% | PE/PB 分位数 |
| 资金因子 | 15% | 主力净流入/北向资金 |
| 趋势因子 | 10% | 均线排列/ADX |
| 波动因子 | 10% | 波动率/VaR |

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

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `LLM_PROVIDER` | LLM 提供商 | `openai` |
| `OPENAI_API_KEY` | OpenAI API Key | -- |
| `ANTHROPIC_API_KEY` | Anthropic API Key | -- |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | -- |
| `OLLAMA_BASE_URL` | Ollama 服务地址 | `http://localhost:11434` |
| `MIMO_API_KEY` | MIMO API Key | -- |
| `INITIAL_CAPITAL` | 回测初始资金 | `1000000` |
| `COMMISSION_RATE` | 佣金率 | `0.0003` |
| `QUANT_FACTOR_WEIGHT` | 量化因子权重 | `0.70` |
| `AGENT_OPINION_WEIGHT` | Agent 意见权重 | `0.20` |
| `SENTIMENT_ADJUST_WEIGHT` | 情绪微调权重 | `0.10` |

## 免责声明

本项目仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议。所有 Agent 分析信号仅为量化研究参考，不代表任何交易推荐。股市有风险，投资需谨慎。过往回测表现不代表未来收益。

## License

MIT
