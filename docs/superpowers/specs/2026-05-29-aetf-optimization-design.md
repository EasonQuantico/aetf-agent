# AETF Agent 优化设计方案

**日期**: 2026-05-29
**状态**: 待审批

---

## 1. 概述

对 aetf-agent 项目进行全面优化，涵盖数据获取、选股逻辑、前端迁移、分析系统、回测增强等9个方面。

### 架构决策

| 决策 | 选择 | 理由 |
|------|------|------|
| 整体架构 | API 分离（FastAPI + React） | 前后端解耦，便于维护和扩展 |
| 前端框架 | React 18 + Vite + TypeScript + Ant Design 5 | 组件生态丰富，适合复杂数据展示 |
| 个股分析 | 用户输入代码 → BuffettAgent + MungerAgent | 复用现有 agent，汇总两者观点 |
| 数据池存储 | 每天生成新 Excel，历史保留 | 便于回溯和对比 |
| 实现阶段 | 分3阶段 | 降低风险，逐步验证 |

---

## 2. 数据池构建（需求1-2）

### 2.1 ETF 数据池

**数据源**: `AStockDataProvider.get_etf_spot()` → Sina/Eastmoney

**处理流程**:
1. 获取全部 ETF 实时数据
2. 按涨跌幅降序排列，取前100
3. 补充字段：收盘价、涨跌幅、成交额、换手率、主要行业、面向市场
4. 标记 T+0 ETF（跨境、货币基金、商品类）为蓝色
5. 导出 Excel：`exports/2026-05-29ETF.xlsx`

**API 端点**:
- `GET /api/pool/etf?n=100` — 返回 ETF 数据池 JSON
- `GET /api/pool/export/etf` — 触发 ETF 数据池 Excel 导出

**字段定义**:
| 字段 | 类型 | 说明 |
|------|------|------|
| code | string | ETF 代码 |
| name | string | ETF 名称 |
| close | float | 收盘价 |
| change_pct | float | 涨跌幅 (%) |
| volume_amount | float | 成交额 |
| turnover_rate | float | 换手率 (%) |
| industry | string | 主要行业 |
| market | string | 面向市场 |
| is_t0 | bool | 是否 T+0 |

### 2.2 个股数据池

**数据源**: ETF 持仓穿透 → `provider.get_etf_holdings()`

**处理流程**:
1. 遍历 ETF 数据池中每支 ETF 的持仓
2. 统计个股出现次数
3. 筛选出现次数 ≥ 3 的个股
4. 补充字段：收盘价、涨跌幅、成交额、换手率、主要行业、面向市场
5. 市场分类和颜色标记
6. 涨跌幅颜色分层
7. 导出 Excel：`exports/2026-05-29Stocks.xlsx`

**API 端点**:
- `GET /api/pool/stock?min_repeat=3` — 返回个股数据池 JSON
- `GET /api/pool/export/stock` — 触发个股数据池 Excel 导出

**颜色标记规则**:
| 市场 | 颜色 | 判断规则 |
|------|------|----------|
| A股科创板 | 蓝色 | 代码以 688 开头 |
| 港股 | 橙色 | 5位数字代码 |
| 美股 | 棕色 | 代码包含字母 |
| 其他 | 灰色 | 以上都不匹配 |

**涨跌幅颜色分层**（红涨绿跌，中国股市惯例）:
| 范围 | 颜色 |
|------|------|
| 10%+ | 最深红 |
| 5~10% | 深红 |
| 3~5% | 中红 |
| 0~3% | 浅红 |
| 0 | 白色 |
| 0~-3% | 浅绿 |
| -3~-5% | 中绿 |
| -5~-10% | 深绿 |
| -10%+ | 最深绿 |

---

## 3. 热门选股简化（需求3）

**变更**:
- 删除 `app/frontend/hot_stocks.py` 中所有按行业分选的设置
- 只保留2个数据池的可视化展示
- ETF 数据池：可选显示范围（前10/20/50/100）
- 个股数据池：可选重复次数下限（3/5/10/20）

**展示内容**:
- 数据表格（支持排序、筛选）
- 行业分布饼图
- 涨跌幅分布直方图
- 数据来源：从 `/api/pool/etf` 和 `/api/pool/stock` API 获取

---

## 4. 评分分析（需求4）

**分析维度**:
1. 行业占比统计 — 各行业在数据池中的权重
2. 各行业平均涨跌幅 — 行业强弱对比
3. Agent 评分汇总 — 技术面、估值、风险、动量

**评分系统**:
- 复用 `QuickScorer`（无LLM快速评分）
- 评分公式：Final = Quant(70%) + Agent(20%) + Sentiment(10%)
- 对 ETF 和个股分别评分

**API 端点**:
- `GET /api/scoring/pool?type=etf&n=100` — ETF 数据池评分
- `GET /api/scoring/pool?type=stock&min_repeat=3` — 个股数据池评分
- `GET /api/scoring/industry` — 行业分析数据

---

## 5. 个股深度分析（需求5）

**触发方式**: 用户在前端输入股票代码

**分析流程**:
1. `provider.get_stock_quote(code)` — 获取实时数据
2. `provider.get_stock_hist(code)` — 获取历史K线
3. `BuffettAgent.analyze()` — 护城河分析、内在价值评估
4. `MungerAgent.analyze()` — 逆向思维、多学科验证
5. 汇总两者观点，给出 BUY/HOLD/SELL 综合建议

**展示内容**:
- 基本面数据卡片（PE/PB/市值/行业/涨跌幅）
- Buffett 分析报告（规则分析 + LLM深度分析）
- Munger 分析报告（逆向思维 + 多学科验证）
- 综合评分和建议（BUY/HOLD/SELL）

**API 端点**:
- `POST /api/analysis/stock` — 输入代码，返回分析结果
  - 请求体：`{ "code": "600519" }`
  - 响应：`{ "buffett": {...}, "munger": {...}, "recommendation": "BUY", "score": 0.75 }`

---

## 6. 回测系统增强（需求6）

### 6.1 布林带策略

**文件**: `core/backtest/strategies/bollinger.py`

**规则**:
- 上轨 = MA20 + 2σ（20日标准差）
- 下轨 = MA20 - 2σ
- 信号：价格触及下轨 → 买入(+1)，触及上轨 → 卖出(-1)

### 6.2 多策略对比

| 策略 | 文件 | 信号规则 |
|------|------|----------|
| MACD | `core/backtest/engine/runner.py` | MA5/MA20 金叉买入，死叉卖出 |
| 布林带 | `core/backtest/strategies/bollinger.py` | 触及下轨买入，触及上轨卖出 |
| 无策略 | 内置 | 买入持有（第一天买入，最后一天卖出） |
| 沪深300 | 内置 | 作为基准指数 |

**API 端点**:
- `POST /api/backtest/compare` — 多策略对比
  - 请求体：`{ "code": "510300", "start_date": "2024-01-01", "end_date": "2026-05-29" }`
  - 响应：各策略的收益曲线和统计数据

---

## 7. 历史记录（需求7）

**扩展 `HistoryManager` 支持的模块**:
- `stock_analysis` — 个股分析数据和报告
- `etf_pool` — 每日 ETF 数据池
- `stock_pool` — 每日个股数据池

**存储格式**:
- 分析报告：JSON（包含分析结果和报告文本）
- 数据池：Excel 文件路径引用 + 元数据

**API 端点**:
- `GET /api/history/{module}` — 获取历史记录列表
- `GET /api/history/{module}/{id}` — 获取单条记录
- `POST /api/history/save` — 保存当前数据
- `DELETE /api/history/{module}/{id}` — 删除记录

**自动保存**: 每日数据池生成后自动保存到历史记录

---

## 8. 前端迁移（需求8）

### 技术栈

| 技术 | 版本 | 用途 |
|------|------|------|
| React | 18 | UI 框架 |
| Vite | 5 | 构建工具 |
| TypeScript | 5 | 类型安全 |
| Ant Design | 5 | UI 组件库 |
| ECharts | 5 | 数据可视化 |
| Axios | 1 | HTTP 客户端 |
| React Router | 6 | 路由管理 |

### 页面结构

```
/                    → 首页（系统状态概览）
/pool                → 数据池（ETF + 个股，可切换）
/analysis            → 个股分析（输入代码，LLM深度分析）
/scoring             → 评分汇总
/backtest            → 回测报告（多策略对比）
/history             → 历史记录
```

### 设计风格

- 简约灵动，卡片式布局
- 圆角设计，柔和配色（浅色主题为主）
- 数据可视化使用 ECharts
- 响应式布局，支持移动端
- 中文字体：思源黑体 / Noto Sans SC

### 项目结构

```
frontend/
├── src/
│   ├── components/    # 公共组件（Card, Table, Chart 等）
│   ├── pages/         # 页面组件
│   │   ├── Home.tsx
│   │   ├── Pool.tsx
│   │   ├── Analysis.tsx
│   │   ├── Scoring.tsx
│   │   ├── Backtest.tsx
│   │   └── History.tsx
│   ├── services/      # API 调用封装
│   │   └── api.ts
│   ├── hooks/         # 自定义 hooks
│   ├── utils/         # 工具函数
│   ├── styles/        # 全局样式
│   ├── App.tsx
│   └── main.tsx
├── public/
├── package.json
├── tsconfig.json
└── vite.config.ts
```

---

## 9. 测试计划（需求9）

### 测试文件

| 文件 | 覆盖范围 |
|------|----------|
| `tests/test_pool_api.py` | 数据池 API 端点 |
| `tests/test_stock_analysis.py` | 个股分析流程 |
| `tests/test_bollinger.py` | 布林带策略 |
| `tests/test_history_api.py` | 历史记录 API |

### 测试内容

1. **数据池构建**
   - ETF 排名正确性（前100）
   - 个股筛选逻辑（≥3次）
   - T+0 标记准确性
   - Excel 导出格式

2. **评分系统**
   - QuickScorer 输出格式
   - 数值范围（0-5）
   - 行业分析数据

3. **回测系统**
   - 布林带信号生成
   - 收益计算准确性
   - 多策略对比数据

4. **API 端点**
   - 响应格式正确性
   - 错误处理（无效代码、网络超时）
   - 参数验证

5. **性能测试**
   - 数据池构建 < 30秒
   - 个股分析 < 60秒
   - 回测计算 < 10秒

---

## 10. 实现阶段

### 阶段1：前端迁移 + 数据池（需求1-3, 8）

**任务**:
1. 初始化 React + Vite 项目
2. 实现数据池 API 端点
3. 实现数据池页面（ETF + 个股）
4. 实现热门选股简化
5. 迁移评分汇总页面
6. 前端样式设计

### 阶段2：分析 + 回测功能（需求4-7）

**任务**:
1. 实现评分分析 API
2. 实现个股深度分析 API（Buffett + Munger）
3. 实现布林带策略
4. 实现回测多策略对比 API
5. 扩展历史记录系统
6. 实现剩余前端页面

### 阶段3：测试 + 文档（需求9）

**任务**:
1. 编写功能测试
2. 性能测试和优化
3. 更新 README
4. 更新 CLAUDE.md

---

## 11. 文件变更清单

### 新增文件

| 文件 | 说明 |
|------|------|
| `core/backtest/strategies/bollinger.py` | 布林带策略 |
| `app/api/pool.py` | 数据池 API 路由 |
| `app/api/scoring.py` | 评分 API 路由 |
| `app/api/history.py` | 历史记录 API 路由 |
| `frontend/` | React 前端项目 |
| `tests/test_pool_api.py` | 数据池测试 |
| `tests/test_stock_analysis.py` | 个股分析测试 |
| `tests/test_bollinger.py` | 布林带策略测试 |
| `tests/test_history_api.py` | 历史记录测试 |

### 修改文件

| 文件 | 变更 |
|------|------|
| `core/data/pool/etf_pool.py` | 优化字段获取和 T+0 标记 |
| `core/data/pool/stock_pool.py` | 优化持仓穿透和颜色标记 |
| `core/data/pool/exporter.py` | 更新 Excel 样式 |
| `app/frontend/hot_stocks.py` | 简化为数据池展示 |
| `app/frontend/detail.py` | 迁移到 React |
| `app/frontend/backtest.py` | 迁移到 React |
| `app/frontend/score_table.py` | 迁移到 React |
| `app/main.py` | 注册新路由 |
| `app/config/settings.py` | 新增配置项 |
| `core/export/history_manager.py` | 扩展模块支持 |
| `README.md` | 更新文档 |
| `CLAUDE.md` | 更新项目说明 |
