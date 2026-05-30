# AETF-Agent

> AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台

## 项目定位

面向 A 股行业 ETF 的 AI 增强型研究辅助与策略验证平台。

**核心理念**：不做自动交易，不直接预测涨跌——聚焦研究辅助、因子分析、信号聚合、风险提示、回测验证、决策解释。

## 核心特性

- 🔍 **统一免费数据层** — 基于 akshare，13 数据源·28 端点·零额外成本
- ⚡ **盘前全量预加载** — 每个交易日 08:00 自动拉取全量 ETF（900+只）及关联数据，页面访问从「实时多源降级（最坏 260s）」变为「内存读取（<1ms）」
- 🤖 **多 Agent 协同分析** — 12 位投资大师 + 6 位专业分析 + Portfolio Manager + 解释增强
- 📊 **量化 + AI 融合** — 规则因子为主（70%）+ AI Agent 解释增强（20%）+ 情绪微调（10%）
- 🔬 **可解释增强** — Buffett Skill + Munger Skill → 投资逻辑可追溯、可解释
- 📈 **回测验证闭环** — Signal → Position → Portfolio → PnL → Metrics
- 💰 **本地化低成本** — Ollama 本地 LLM + 免费数据 → 全链路零外部依赖
- 🏷️ **统一研究框架** — 8 大行业 × 36 赛道 × <10亿 × 涨幅 Top 5

---

## 技术栈

| 层次 | 技术选型 |
|------|----------|
| 数据获取 | akshare + 腾讯/东财/新浪多源降级 |
| 盘前预加载 | APScheduler + Parquet 持久化 |
| 数据存储 | DuckDB + Parquet + Redis/内存缓存 |
| Agent 编排 | LangGraph + asyncio |
| 后端框架 | FastAPI |
| 量化分析 | Pandas + NumPy |
| 回测引擎 | 自建 (兼容 VectorBT) |
| 前端 | React + TypeScript + Ant Design (主) / Streamlit + Plotly (兼容) |
| LLM 后端 | OpenAI / Anthropic / DeepSeek / Ollama / MIMO |

---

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
# 方式一：使用启动脚本（推荐）—— React 前端
python run.py --frontend-react --api-only --no-browser

# 方式二：使用 Streamlit 前端（兼容模式）
python run.py --frontend-only --no-browser

# 方式三：分别启动
# 终端 1 - FastAPI 后端
python -m app.main

# 终端 2 - React 前端（开发模式）
cd frontend && npm run dev
```

- API 文档：http://localhost:8000/docs
- React 前端：http://localhost:5173
- Streamlit 前端：http://localhost:8501

### 4. 首次预加载

启动后系统会在每个工作日 08:00 自动执行预加载。也可手动触发：

```bash
# 通过 API 触发
curl -X POST http://localhost:8000/api/v1/prefetch/run

# 查看预加载状态
curl http://localhost:8000/api/v1/prefetch/status

# 独立运行验证程序
python -m core.data.prefetch.validator
```

---

## 盘前全量预加载系统

### 背景问题

原数据获取架构在页面访问时实时调用 akshare，存在以下问题：
- 单次报价最坏延迟 ~260 秒（多源串行降级链）
- 批量获取为全量拉取 + 逐只补数据，最坏 ~610 秒
- `_call_with_timeout` 每次创建新线程池，存在线程泄漏
- 无请求级缓存，每次页面刷新都重新调用所有数据源

### 解决方案

在每个 A 股交易日早上 08:00，通过 APScheduler 调度一次性拉取全量数据，存入 Parquet 持久化缓存 + 内存字典。所有后续页面访问直接读缓存。

**核心收益**：数据获取从「实时多源降级」变为「内存读取（<1ms）」。

### 架构概览

```
┌─────────────────────────────────────────────────────┐
│                 APScheduler (08:00)                  │
│                      ↓                               │
│  ┌─────────────────────────────────────────────┐    │
│  │            PrefetchFetcher                   │    │
│  │  Tier1: 8个批量API (ETF行情/个股/资金流/新闻) │    │
│  │  Tier2: 60只ETF K线 + 3个指数历史            │    │
│  └──────────────────┬──────────────────────────┘    │
│                     ↓                                │
│  ┌─────────────────────────────────────────────┐    │
│  │            PrefetchStore                     │    │
│  │  L1: 内存字典 (<1ms)                         │    │
│  │  L2: Parquet 持久化 (跨重启)                 │    │
│  └──────────────────┬──────────────────────────┘    │
│                     ↓                                │
│  ┌─────────────────────────────────────────────┐    │
│  │          PrefetchValidator                   │    │
│  │  10项完整性检查 → 验证报告                    │    │
│  └─────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────┘
         ↓ (页面访问时)
┌─────────────────────────────────────────────────────┐
│           AStockDataProvider (改造后)                │
│  1. 检查 PrefetchStore 缓存 → 命中则直接返回        │
│  2. 未命中 → 回退到原有实时多源降级链               │
└─────────────────────────────────────────────────────┘
```

### 数据分层

#### Tier 1：全量批量数据（单次 API 调用）

| 数据标识 | akshare 接口 | 预估记录数 | 用途 |
|---------|------------|-----------|------|
| `etf_spot` | `fund_etf_category_sina` | ~900 | ETF 筛选/扫描页 |
| `stock_quotes` | 东方财富直连 API | ~6000 | 个股行情/PE/PB |
| `stock_fund_flow` | `stock_fund_flow_individual` | ~6000 | 资金流向 |
| `northbound_flow` | `stock_hsgt_north_net_flow_in_em` | ~1 | 北向资金信号 |
| `sector_fund_flow` | `stock_sector_fund_flow_rank` | ~30 | 板块资金流 |
| `industry_sectors` | `stock_board_industry_name_em` | ~30 | 行业板块 |
| `concept_sectors` | `stock_board_concept_name_em` | ~100 | 概念板块 |
| `cailian_news` | `stock_info_global_cls` | ~30 | 财联社电报 |

#### Tier 2：内置 ETF 池逐只数据（~60 只）

| 数据标识 | akshare 接口 | 说明 |
|---------|------------|------|
| `etf_hist_{code}` | `fund_etf_hist_em` | 每只 ETF 近 1 年 K 线 |
| `index_hist_{symbol}` | `index_zh_a_hist` | 沪深300/中证500/创业板指 |

#### Tier 3：盘中按需（保留现有降级链作为兜底）

缓存不存在或过期时，回退到原有的实时多源降级获取。

### 存储结构

```
database/prefetch/
├── metadata.json              # 全局元数据（fetch_date, status, 各数据集统计）
├── etf_spot.parquet           # 全量 ETF 行情快照
├── stock_quotes.parquet       # 全量 A 股行情
├── stock_fund_flow.parquet    # 全量资金流向
├── northbound_flow.parquet    # 北向资金
├── sector_fund_flow.parquet   # 板块资金流
├── industry_sectors.parquet   # 行业板块
├── concept_sectors.parquet    # 概念板块
├── cailian_news.parquet       # 财联社新闻
├── etf_hist/                  # 内置 ETF 池 K 线
│   ├── 510300.parquet
│   ├── 512480.parquet
│   └── ...
└── index_hist/                # 指数历史
    ├── 000300.parquet
    ├── 000905.parquet
    └── 399006.parquet
```

### 验证规则

| 检查项 | 最小记录数 | 关键非空字段 | 额外检查 |
|--------|-----------|-------------|---------|
| ETF 行情 | 100 | code | 价格 > 0 比例 > 80% |
| 个股行情 | 3000 | 代码 | 空值率 < 30% |
| 资金流向 | 1000 | — | — |
| 北向资金 | 1 | — | — |
| 板块资金 | 10 | — | — |
| 行业板块 | 8 | — | 至少覆盖 8 大行业 |
| 概念板块 | 30 | — | — |
| 财联社新闻 | 1 | — | — |
| ETF 历史 K 线 | 60% 的内置 ETF | date, close | 每只至少 20 条 |
| 指数历史 | 2 个指数 | date, close | 至少 250 条 |

### Provider 改造

改造后的方法优先级：

```
调用 get_etf_spot() / get_stock_quote() / get_etf_hist() ...
    ↓
1. 检查 PrefetchStore 缓存（内存 <1ms）
    ↓ 未命中
2. 检查 Parquet 磁盘缓存
    ↓ 未命中
3. 回退到原有实时多源降级链（腾讯→新浪→东财→雪球→...）
```

改造的方法列表：

| 方法 | 改造方式 |
|------|---------|
| `get_etf_spot()` | 开头检查 `store.get("etf_spot")` |
| `get_stock_quote(code)` | 从 `stock_quotes` 缓存中过滤单只 |
| `get_stock_batch_quotes(codes)` | 从缓存合并行情 + 资金流向 |
| `get_etf_hist(code)` | 检查 `etf_hist_{code}` 缓存 |
| `get_northbound_flow()` | 检查缓存 |
| `get_sector_fund_flow()` | 检查缓存 |
| `get_industry_sectors()` | 检查缓存 |
| `get_concept_sectors()` | 检查缓存 |
| `get_cailian_news()` | 检查缓存 |

### 其他修复

| 修复项 | 说明 |
|--------|------|
| `_call_with_timeout` 线程泄漏 | 改为共享线程池（4 线程），不再每次创建/销毁 |
| 错误日志级别 | 腾讯/新浪 API 首个数据源失败从 `debug` 升级为 `warning` |

---

## 项目结构

```
aetf-agent/
├── app/                      # Application layer
│   ├── api/
│   │   ├── pool.py           # Data pool API (ETF + Stock)
│   │   ├── scoring.py        # Scoring analysis API
│   │   ├── analysis.py       # Agent analysis API (+ stock deep analysis)
│   │   ├── backtest.py       # Backtest API (+ multi-strategy comparison)
│   │   ├── history.py        # History records API
│   │   ├── scan.py           # ETF screening API
│   │   └── report.py         # Report generation API
│   └── main.py               # FastAPI entry point
│
├── core/                     # Core business logic
│   ├── backtest/
│   │   ├── strategies/       # Trading strategies (Bollinger, MACD, Hold)
│   │   ├── compare.py        # Multi-strategy comparison engine
│   │   ├── engine/           # Backtest engine
│   │   └── metrics/          # Performance metrics
│   ├── data/
│   │   ├── pool/             # Data pool (ETF + Stock)
│   │   └── astock/           # Data provider
│   ├── agents/               # Analysis agents
│   │   ├── hybrid/           # Buffett, Munger, Graham, Lynch
│   │   └── rule_based/       # Technical, Valuation, Risk
│   ├── scoring/              # Scoring system
│   └── export/               # History & report export
│
├── frontend/                 # React frontend (NEW)
│   ├── src/
│   │   ├── pages/            # Home, Pool, Analysis, Scoring, Backtest, History
│   │   ├── components/       # PoolTable, IndustryPie, ChangeHist
│   │   └── services/         # API client
│   └── package.json
│
└── tests/                    # Test suite
```

---

## API 接口

### 数据池接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/pool/etf` | GET | ETF 数据池（Top N by gain） |
| `/api/v1/pool/stock` | GET | Stock 数据池（持仓穿透） |
| `/api/v1/pool/export/etf` | GET | 导出 ETF 池到 Excel |
| `/api/v1/pool/export/stock` | GET | 导出 Stock 池到 Excel |

### 评分接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/scoring/pool` | GET | 评分数据池项目 |
| `/api/v1/scoring/industry` | GET | 行业分布分析 |

### Agent 分析接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/agent/stock` | POST | Stock 深度分析（Buffett + Munger） |

### 回测接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/backtest/compare` | POST | 多策略回测对比 |

### 历史记录接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/history/{module}` | GET | 列出历史记录 |
| `/api/v1/history/{module}/{id}` | GET | 获取单条历史记录 |
| `/api/v1/history/save` | POST | 保存历史记录 |
| `/api/v1/history/{module}/{id}` | DELETE | 删除历史记录 |

### 筛选接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/scan/etf` | GET | ETF 筛选（8 行业 × 36 赛道） |

### 报告接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/report/generate` | POST | 生成分析报告 |

### 预加载管理接口

| 接口 | 方法 | 说明 |
|------|------|------|
| `/api/v1/prefetch/run` | POST | 手动触发一次盘前预加载 |
| `/api/v1/prefetch/status` | GET | 查看预加载状态（日期/数据集列表/调度器状态） |

### 健康检查

| 接口 | 方法 | 说明 |
|------|------|------|
| `/` | GET | API 根路由 |
| `/health` | GET | 健康检查 |

---

## 前端页面

| 路径 | 页面 | 说明 |
|------|------|------|
| `/` | Home | 系统状态总览 |
| `/pool` | Data Pool | ETF + Stock 双标签页，图表可视化，Excel 导出 |
| `/analysis` | Stock Analysis | 输入代码，Buffett + Munger 深度分析 |
| `/scoring` | Scoring Summary | 行业分布图表，Agent 评分汇总 |
| `/backtest` | Backtest Comparison | MACD vs Bollinger vs Hold 策略对比 |
| `/history` | History Records | 管理已保存的分析和数据池 |

---

## 数据池特性

### ETF 数据池

- Top 100 ETF 按日涨幅排序
- T+0 标记机制
- Excel 导出带颜色编码

### Stock 数据池

- 持仓穿透（>=3 次重复出现）
- 市场分类：A股 / 港股 / 美股
- 涨跌幅渐变颜色显示

### Excel 导出

- 红色 = 涨幅（中国市场惯例）
- 绿色 = 跌幅

---

## 回测策略

| 策略 | 买入条件 | 卖出条件 |
|------|---------|---------|
| MACD | MA5/MA20 金叉 | MA5/MA20 死叉 |
| Bollinger | 触及下轨（MA20 - 2*std） | 触及上轨（MA20 + 2*std） |
| Hold | 买入持有（基准） | — |

---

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

---

## 评分机制

```
最终评分 = 量化因子评分 × 70% + Agent 意见评分 × 20% + 新闻情绪微调 × 10%
```

### 量化因子评分（70%）

| 因子 | 子权重 | 说明 |
|------|--------|------|
| 动量因子 | 15% | 近 30/15/7 日收益率 |
| 估值因子 | 20% | PE/PB 分位数 |
| 资金因子 | 15% | 主力净流入/北向资金 |
| 趋势因子 | 10% | 均线排列/ADX |
| 波动因子 | 10% | 波动率/VaR |

---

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

---

## 测试

```bash
# 运行预加载模块测试
python tests/test_prefetch.py

# 运行全量测试
python tests/run_all_tests.py

# 运行导入测试
python test_imports.py

# 独立运行数据验证
python -m core.data.prefetch.validator
```

### 最新测试结果

| 测试套件 | 用例数 | 通过率 |
|---------|--------|--------|
| 预加载模块 | 13 | 100% |
| 综合测试 | 239 | 99.2% |
| 导入测试 | 8 模块 | 100% |

---

## 环境变量

| 变量 | 说明 | 默认值 |
|------|------|--------|
| `LLM_PROVIDER` | LLM 提供商 | `openai` |
| `OPENAI_API_KEY` | OpenAI API Key | — |
| `DEEPSEEK_API_KEY` | DeepSeek API Key | — |
| `MIMO_API_KEY` | MIMO API Key | — |
| `REDIS_URL` | Redis 连接地址 | `redis://localhost:6379/0` |
| `INITIAL_CAPITAL` | 回测初始资金 | `1000000` |

---

## 免责声明

> 本项目**仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议**。
> 所有 Agent 分析信号仅为量化研究参考，不代表任何交易推荐。
> **股市有风险，投资需谨慎。** 过往回测表现不代表未来收益。

## License

MIT