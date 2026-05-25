# AETF-Agent

> AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台

## 项目定位

面向 A 股行业 ETF 的 AI 增强型研究辅助与策略验证平台。

**核心理念**：不做自动交易，不直接预测涨跌——聚焦研究辅助、因子分析、信号聚合、风险提示、回测验证、决策解释。

## 核心特性

- 🔍 **统一免费数据层** — 基于 akshare（a-stock-data），13 数据源·28 端点·零额外成本
- 🤖 **多 Agent 协同分析** — 12 位投资大师 + 6 位专业分析 + Portfolio Manager + 解释增强
- 📊 **量化 + AI 融合** — 规则因子为主（70%）+ AI Agent 解释增强（20%）+ 情绪微调（10%）
- 🔬 **可解释增强** — Buffett Skill + Munger Skill → 投资逻辑可追溯、可解释
- 📈 **回测验证闭环** — Signal → Position → Portfolio → PnL → Metrics
- 💰 **本地化低成本** — Ollama 本地 LLM + 免费数据 → 全链路零外部依赖
- 🏷️ **统一研究框架** — 8 大行业 × 36 赛道 × <10亿 × 涨幅 Top 5

## 技术栈

| 层次 | 技术选型 |
|------|----------|
| 数据获取 | akshare (a-stock-data) |
| 数据存储 | DuckDB + Parquet + Redis |
| Agent 编排 | LangGraph + asyncio |
| 后端框架 | FastAPI |
| 量化分析 | Pandas + NumPy |
| 回测引擎 | 自建 (兼容 VectorBT) |
| 前端(阶段一) | Streamlit + Plotly |
| LLM 后端 | OpenAI / Anthropic / DeepSeek / Ollama |

## 快速开始

### 1. 安装依赖

```bash
cd aetf-agent
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 文件，填入 LLM API Key 等配置
```

### 3. 启动 API 服务

```bash
# 启动 FastAPI 后端
python -m app.main

# 或使用 uvicorn
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

访问 API 文档：http://localhost:8000/docs

### 4. 启动前端仪表板

```bash
# 启动 Streamlit 前端
streamlit run app/frontend/dashboard.py
```

访问前端：http://localhost:8501

### 5. 使用 Ollama 本地 LLM（可选）

```bash
# 安装 Ollama
# https://ollama.ai

# 拉取模型
ollama pull qwen2.5:7b

# 在 .env 中设置
LLM_PROVIDER=ollama
```

## 项目结构

```
aetf-agent/
├── app/                          # 应用入口
│   ├── api/                      # FastAPI 路由
│   │   ├── scan.py               # ETF 筛选接口
│   │   ├── analysis.py           # Agent 分析接口
│   │   ├── backtest.py           # 回测接口
│   │   └── report.py             # 报告生成接口
│   ├── frontend/                 # Streamlit 前端
│   │   ├── dashboard.py          # 前端主入口
│   │   ├── hot_stocks.py         # 热门选股页面
│   │   ├── score_table.py        # 评分汇总表
│   │   ├── charts.py             # 图表可视化
│   │   ├── detail.py             # 分析详情页
│   │   ├── backtest.py           # 回测报告页
│   │   └── inline_export.py      # 内联导出工具
│   ├── config/                   # 配置文件
│   │   └── settings.py           # 全局配置
│   └── main.py                   # FastAPI 启动入口
│
├── core/                         # 核心模块
│   ├── data/                     # 数据层
│   │   ├── schema.py             # ETFState 数据结构
│   │   ├── astock/               # 数据源封装
│   │   ├── etf_pool/             # ETF 池管理
│   │   ├── cache/                # 缓存层
│   │   └── preprocess/           # 数据预处理
│   ├── agents/                   # Agent 层
│   │   ├── rule_based/           # 规则型 Agent
│   │   ├── hybrid/               # 混合型 Agent
│   │   ├── llm/                  # LLM Agent
│   │   ├── portfolio_manager.py  # 组合经理 Agent
│   │   └── prompts/              # 提示词模板
│   ├── quant/                    # 量化核心层
│   │   ├── factors/              # 因子计算
│   │   ├── signals.py            # 信号生成
│   │   ├── portfolio.py          # 组合构建
│   │   ├── risk.py               # 风险分析
│   │   ├── optimizer.py          # 权重优化
│   │   └── evaluation.py         # 策略评估
│   ├── backtest/                 # 回测层
│   │   ├── engine/               # 回测引擎
│   │   ├── metrics/              # 绩效指标
│   │   ├── broker.py             # 模拟券商
│   │   └── reports/              # 报告生成
│   ├── export/                   # 导出模块
│   │   ├── report_generator.py   # HTML 报告生成器
│   │   └── history_manager.py    # 历史数据持久化
│   ├── scoring/                  # 评分模块
│   ├── workflows/                # LangGraph 工作流
│   ├── explain/                  # 解释增强
│   └── utils/                    # 工具函数
│
├── database/                     # 数据存储
├── tests/                        # 测试
├── docs/                         # 文档
├── requirements.txt
├── .env.example
└── README.md
```

## API 接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/etf/scan` | GET | ETF 筛选 |
| `/api/v1/etf/industries` | GET | 获取行业分类 |
| `/api/v1/etf/classify` | GET | 自动分类ETF |
| `/api/v1/agent/run` | POST | 运行Agent分析 |
| `/api/v1/agent/batch` | POST | 批量Agent分析 |
| `/api/v1/backtest/single` | POST | 单只ETF回测 |
| `/api/v1/backtest/portfolio` | POST | 组合回测 |
| `/api/v1/report/generate` | POST | 生成分析报告 |

## ETF 分类体系

8 大行业门类 × 36 个细分赛道：

| 行业 | 赛道 |
|------|------|
| 科技 | 半导体/芯片、人工智能、通信设备、软件、机器人 |
| 医药 | 化学药、中药、医疗器械、医疗服务 |
| 制造 | 工业机械、装备制造、航运港口 |
| 消费 | 必选消费、可选消费 |
| 新能源 | 电池、光伏设备、储能、新能源汽车、风电、核电 |
| 周期 | 有色金属、钢铁、煤炭、化工、建筑装饰、建筑材料 |
| 金融 | 银行、证券、保险、金融地产 |
| 军工 | 航天、航空、船舶、兵器 |

## 评分机制

```
最终评分 = 量化因子评分 × 70% + Agent 意见评分 × 20% + 新闻情绪微调 × 10%
```

### 量化因子评分（70%）

| 因子 | 子权重 |
|------|--------|
| 动量因子 | 15% |
| 估值因子 | 20% |
| 资金因子 | 15% |
| 趋势因子 | 10% |
| 波动因子 | 10% |

## Agent 体系

| 类型 | Agent | 说明 |
|------|-------|------|
| 规则型 | 技术指标 Agent | RSI/MACD/ADX 纯规则计算 |
| 规则型 | 风险 Agent | VaR/波动率/流动性量化 |
| 规则型 | 估值 Agent | PE/PB/PS 分位数比对 |
| 混合型 | 巴菲特 Agent | ROE/PB 规则 + 护城河 LLM 解释 |
| 混合型 | 芒格 Agent | 逆向思维规则 + 多元验证 LLM |
| 混合型 | 格雷厄姆 Agent | 清算价值规则 + 价值判断 LLM |
| 混合型 | 林奇 Agent | PEG 规则 + 成长逻辑 LLM |
| LLM型 | 新闻分析 Agent | 标题摘要 + 情感极性 |
| LLM型 | 情绪分析 Agent | 市场情绪综合判断 |
| 汇总 | Portfolio Manager | 信号汇总 + 最终建议 |

## 免责声明

> 本项目**仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议**。
> 所有 Agent 分析信号仅为量化研究参考，不代表任何交易推荐。
> **股市有风险，投资需谨慎。** 过往回测表现不代表未来收益。

## License

MIT
