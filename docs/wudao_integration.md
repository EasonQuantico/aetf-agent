# 悟道 MCP 集成指南

本文档说明如何在 AETF-Agent 中配置和使用悟道 A 股 MCP 数据源。

## 概述

AETF-Agent 现在支持混合数据源架构，结合了：
- **悟道 MCP**：稳定、实时、专业分析工具（涨停分析、板块轮动、集合竞价等）
- **akshare**：ETF 持仓穿透、融资融券等补充数据
- **预加载缓存**：离线兜底

## 配置步骤

### 1. 获取悟道 API Key

访问 [悟道 A 股](https://stock.quicktiny.cn) 注册并获取 API Key。

### 2. 配置环境变量

在项目根目录的 `.env` 文件中添加：

```bash
# 悟道 A 股 MCP
WUDAO_API_KEY=your_api_key_here
WUDAO_MCP_URL=https://stock.quicktiny.cn/api/mcp
```

### 3. 验证配置

启动服务后，访问以下接口验证悟道 MCP 连接状态：

```bash
# 检查悟道 MCP 状态
curl http://localhost:8000/api/v1/wudao/status
```

正常响应示例：

```json
{
  "enabled": true,
  "api_key_configured": true,
  "base_url": "https://stock.quicktiny.cn/api/mcp",
  "available_tools": 52,
  "tools": ["stock_search", "kline", "minute_data", ...]
}
```

## API 接口

### 涨跌停分析

#### 涨停梯队

```bash
# 获取今日涨停梯队
curl http://localhost:8000/api/v1/wudao/limit-up-ladder

# 获取指定日期的涨停梯队
curl "http://localhost:8000/api/v1/wudao/limit-up-ladder?date=2024-01-15"
```

#### 涨跌停统计

```bash
curl http://localhost:8000/api/v1/wudao/limit-stats
```

#### 涨停事件筛选

```bash
# 筛选最近7天的涨停事件
curl "http://localhost:8000/api/v1/wudao/limit-up-filter?start_date=2024-01-08&end_date=2024-01-15&min_boards=2"
```

#### 炸板股列表

```bash
curl http://localhost:8000/api/v1/wudao/broken-limit-up
```

#### 跌停股列表

```bash
curl http://localhost:8000/api/v1/wudao/limit-down
```

### 板块分析

#### 板块轮动四象限

```bash
curl http://localhost:8000/api/v1/wudao/sector-analysis
```

#### 概念板块排行

```bash
# 按涨停数排序
curl "http://localhost:8000/api/v1/wudao/concept-ranking?sort_by=limit_up_count&limit=20"
```

#### 概念成分股

```bash
# 获取"人工智能"概念的成分股
curl http://localhost:8000/api/v1/wudao/concept-stocks/人工智能
```

#### 热门板块

```bash
curl "http://localhost:8000/api/v1/wudao/hot-sectors?limit=10"
```

### 集合竞价分析

#### 获取集合竞价数据

```bash
# POST 请求，传入股票代码列表
curl -X POST http://localhost:8000/api/v1/wudao/auction-data \
  -H "Content-Type: application/json" \
  -d '["600036", "000858", "601318"]'
```

#### 全市场竞价扫描

```bash
# 筛选竞价金额 > 1000万，竞价涨幅 > 2% 的股票
curl "http://localhost:8000/api/v1/wudao/auction-scan?min_amount=1000&min_change_pct=2"
```

#### 竞价题材强度

```bash
curl http://localhost:8000/api/v1/wudao/auction-theme-strength
```

#### 昨日涨停竞价反馈

```bash
curl http://localhost:8000/api/v1/wudao/auction-limitup-feedback
```

#### 弱转强候选

```bash
curl http://localhost:8000/api/v1/wudao/auction-weak-to-strong
```

### 条件选股

```bash
# 筛选人工智能概念、价格 10-50 元、市值 100-500 亿的股票
curl -X POST "http://localhost:8000/api/v1/wudao/stock-screener?limit=50" \
  -H "Content-Type: application/json" \
  -d '{
    "concepts": ["人工智能"],
    "min_price": 10,
    "max_price": 50,
    "min_market_cap": 100,
    "max_market_cap": 500
  }'
```

### 热股排行

```bash
curl "http://localhost:8000/api/v1/wudao/smart-hotlist?limit=50"
```

### 资讯数据

#### 券商研报

```bash
# 搜索关键词
curl "http://localhost:8000/api/v1/wudao/research-reports?keyword=新能源&limit=20"

# 按股票代码
curl "http://localhost:8000/api/v1/wudao/research-reports?stock_code=600036"
```

#### AI 简报

```bash
# 早盘简报
curl "http://localhost:8000/api/v1/wudao/briefings?type=morning"

# 午盘简报
curl "http://localhost:8000/api/v1/wudao/briefings?type=noon"

# 收盘简报
curl "http://localhost:8000/api/v1/wudao/briefings?type=closing"

# 晚间简报
curl "http://localhost:8000/api/v1/wudao/briefings?type=evening"
```

#### 热点新闻

```bash
curl "http://localhost:8000/api/v1/wudao/news-hotlist?limit=30"
```

#### 财联社快讯

```bash
# 获取最近24小时的快讯
curl "http://localhost:8000/api/v1/wudao/cls-news?hours=24"

# 按关键词过滤
curl "http://localhost:8000/api/v1/wudao/cls-news?keyword=半导体&hours=48"
```

### 基本面数据

#### 估值快照

```bash
# 获取多只股票的估值数据
curl "http://localhost:8000/api/v1/wudao/valuation-snapshot?codes=600036,000858,601318"
```

#### 财务摘要

```bash
curl http://localhost:8000/api/v1/wudao/financial-summary/600036
```

#### 股东结构

```bash
curl http://localhost:8000/api/v1/wudao/shareholder-structure/600036
```

### 官方信息

#### 官方公告

```bash
# 获取指定股票的公告
curl "http://localhost:8000/api/v1/wudao/official-announcements?stock_code=600036&days=30"

# 搜索关键词
curl "http://localhost:8000/api/v1/wudao/official-announcements?keyword=分红"
```

#### 互动问答

```bash
curl "http://localhost:8000/api/v1/wudao/official-interactions?stock_code=600036&days=30"
```

### 异动检测

```bash
# 检测多只股票的异动
curl -X POST "http://localhost:8000/api/v1/wudao/anomaly-detection?days=3" \
  -H "Content-Type: application/json" \
  -d '["600036", "000858", "601318"]'
```

### 搜索

```bash
# 搜索股票
curl "http://localhost:8000/api/v1/wudao/search?keyword=招商银行"
```

### 工作流

#### 市场复盘

```bash
# 一键获取今日市场复盘数据
curl http://localhost:8000/api/v1/wudao/market-replay

# 指定日期
curl "http://localhost:8000/api/v1/wudao/market-replay?date=2024-01-15"
```

#### 个股研究

```bash
# 一键获取个股研究数据
curl http://localhost:8000/api/v1/wudao/stock-research/600036
```

#### 涨停复盘

```bash
curl http://localhost:8000/api/v1/wudao/limitup-review
```

## Python 代码使用

### 直接使用悟道客户端

```python
from core.data.wudao.client import get_wudao_client

# 获取客户端
client = get_wudao_client()

# 股票搜索
df = client.stock_search("招商银行")
print(df)

# 获取K线
df = client.kline("600036", days=30)
print(df)

# 涨停梯队
df = client.limit_up_ladder()
print(df)

# 板块轮动
df = client.sector_analysis()
print(df)
```

### 使用混合数据提供者

```python
from core.data.hybrid_provider import get_hybrid_provider

# 获取混合提供者
provider = get_hybrid_provider()

# 检查悟道是否启用
print(f"悟道 MCP 启用: {provider.is_wudao_enabled}")

# 获取行情（自动选择最优数据源）
quote = provider.get_stock_quote("600036")
print(quote)

# 获取K线（优先使用悟道）
df = provider.get_stock_hist("600036", days=30)
print(df)

# 悟道独有功能
df = provider.get_limit_up_ladder()  # 涨停梯队
df = provider.get_sector_analysis()  # 板块轮动
data = provider.get_market_replay()  # 市场复盘
```

## 数据源优先级

混合数据提供者按以下优先级获取数据：

1. **预加载缓存**（最快，离线可用）
2. **悟道 MCP**（稳定、功能丰富）
3. **akshare**（兜底、补充数据）

### 各功能数据源映射

| 功能 | 主数据源 | 备用数据源 |
|------|---------|-----------|
| 个股行情 | 悟道 MCP | akshare |
| ETF 行情 | akshare | - |
| K线数据 | 悟道 MCP | akshare |
| 资金流向 | 悟道 MCP | akshare |
| 板块数据 | 悟道 MCP | akshare |
| 龙虎榜 | 悟道 MCP | akshare |
| 新闻资讯 | 悟道 MCP | akshare |
| 涨停分析 | 悟道 MCP | - |
| 板块轮动 | 悟道 MCP | - |
| 集合竞价 | 悟道 MCP | - |
| 条件选股 | 悟道 MCP | - |
| ETF 持仓 | akshare | - |
| 融资融券 | akshare | - |
| 大宗交易 | akshare | - |
| 分红历史 | akshare | - |
| 财务报表 | akshare | - |

## 故障排除

### 悟道 MCP 未启用

检查：
1. `.env` 文件中是否配置了 `WUDAO_API_KEY`
2. API Key 是否有效
3. 网络是否能访问 `stock.quicktiny.cn`

### 请求超时

默认超时为 30 秒。如需调整，可修改 `core/data/wudao/client.py` 中的 `DEFAULT_TIMEOUT`。

### 数据不一致

悟道和 akshare 的数据格式可能略有差异。混合提供者会自动标准化列名，但某些字段可能存在差异。

## 注意事项

1. **API Key 安全**：不要将 API Key 提交到版本控制系统
2. **请求频率**：悟道 API 可能有请求频率限制，请合理使用
3. **数据延迟**：实时数据可能存在秒级延迟
4. **网络依赖**：悟道 MCP 需要网络连接，建议配合预加载缓存使用
