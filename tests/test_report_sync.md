# AETF-Agent 自动化测试报告

| 项目 | 值 |
|------|-----|
| 测试时间 | 2026-05-25 10:40:14 |
| 总测试数 | 181 |
| 通过 | 179 |
| 未通过 | 2 |
| 通过率 | 98.9% |
| 执行耗时 | 102.3s |

---

## 详细结果

### 数据模型 (20/20)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | SignalType.BUY值 | PASS | buy | buy |  |
| 2 | SignalType.HOLD值 | PASS | hold | hold |  |
| 3 | SignalType.SELL值 | PASS | sell | sell |  |
| 4 | ETFState默认构造 | PASS | Not None | basic_info=BasicInfo(code='', name='', i |  |
| 5 | ETFState默认code | PASS |  |  |  |
| 6 | ETFState默认score | PASS | - | - |  |
| 7 | ETFState带参构造_code | PASS | 600036 | 600036 |  |
| 8 | ETFState带参构造_price | PASS | 35.0 | 35.0 |  |
| 9 | ETFState带参构造_pe | PASS | 6.5 | 6.5 |  |
| 10 | AgentSignal.signal | PASS | SignalType.BUY | SignalType.BUY |  |
| 11 | AgentSignal.confidence范围 | PASS | [0, 1] | 0.8 |  |
| 12 | AgentSignal.confidence越界应报错 | PASS | True | True | confidence=1.5 正确触发验证 |
| 13 | Score.final_score范围 | PASS | [1, 5] | 3.55 |  |
| 14 | NewsItem.title | PASS | 利好消息 | 利好消息 |  |
| 15 | NewsItem.sentiment | PASS | positive | positive |  |
| 16 | BacktestResult.annual_return | PASS | float | float |  |
| 17 | ETFState.model_dump返回dict | PASS | True | True |  |
| 18 | model_dump包含basic_info | PASS | basic_info in container | basic_info NOT in container |  |
| 19 | RiskLevel.LOW | PASS | low | low |  |
| 20 | RiskLevel.EXTREME | PASS | extreme | extreme |  |

### ETF分类 (13/13)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 半导体ETF行业 | PASS | 电子科技 | 电子科技 |  |
| 2 | 半导体ETF赛道 | PASS | 芯片/半导体 | 芯片/半导体 |  |
| 3 | 银行ETF行业 | PASS | 金融板块 | 金融板块 |  |
| 4 | 创新药ETF行业 | PASS | 医药医疗 | 医药医疗 |  |
| 5 | 光伏ETF行业 | PASS | 能源板块 | 能源板块 |  |
| 6 | 军工ETF行业 | PASS | 军工领域 | 军工领域 |  |
| 7 | 空名称分类 | PASS | 未分类 | 未分类 |  |
| 8 | 未知名称分类 | PASS | 未分类 | 未分类 |  |
| 9 | 行业门类数量>=8 | PASS | >= 8 | 8 |  |
| 10 | 行业包含金融板块 | PASS | 金融板块 in container | 金融板块 NOT in container |  |
| 11 | 金融板块子行业非空 | PASS | True | True |  |
| 12 | 金融板块含银行 | PASS | 银行 in container | 银行 NOT in container |  |
| 13 | 芯片/半导体->电子科技 | PASS | 电子科技 | 电子科技 |  |

### 数据预处理 (27/27)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | safe_float正常 | PASS | 3.14 | 3.14 |  |
| 2 | safe_float字符串 | PASS | 100.0 | 100.0 |  |
| 3 | safe_float None | PASS | - | - |  |
| 4 | safe_float NaN | PASS | - | - |  |
| 5 | safe_float无效字符串 | PASS | - | - |  |
| 6 | safe_str正常 | PASS | hello | hello |  |
| 7 | safe_str None | PASS | - | - |  |
| 8 | 技术指标MA5 | PASS | Not None | 9.0033 |  |
| 9 | 技术指标MA10 | PASS | Not None | 8.941 |  |
| 10 | 技术指标MA20 | PASS | Not None | 9.0016 |  |
| 11 | 技术指标RSI14 | PASS | Not None | 55.83 |  |
| 12 | 技术指标MACD_hist | PASS | Not None | 0.0791 |  |
| 13 | 技术指标ATR | PASS | Not None | 0.3389 |  |
| 14 | RSI14范围[0,100] | PASS | [0, 100] | 55.83 |  |
| 15 | 空DataFrame技术指标 | PASS | - | - |  |
| 16 | 风险指标volatility_30d | PASS | Not None | 0.1446 |  |
| 17 | 风险指标max_drawdown_1y | PASS | Not None | -0.1578 |  |
| 18 | volatility_30d>0 | PASS | True | True |  |
| 19 | max_drawdown<=0 | PASS | True | True |  |
| 20 | delisting_risk合法值 | PASS | low in container | low NOT in container |  |
| 21 | 空DataFrame风险指标 | PASS | - | - |  |
| 22 | build_basic_info.code | PASS | 510300 | 510300 |  |
| 23 | build_basic_info.market_cap | PASS | 1000 | 1000.0 |  |
| 24 | 正面情绪判断 | PASS | positive | positive |  |
| 25 | 负面情绪判断 | PASS | negative | negative |  |
| 26 | 中性情绪判断 | PASS | neutral | neutral |  |
| 27 | 空标题情绪 | PASS | - | - |  |

### 技术Agent (11/11)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | RSI>80超买 | PASS | overbought | overbought |  |
| 2 | RSI<20超卖 | PASS | oversold | oversold |  |
| 3 | RSI中性 | PASS | neutral | neutral |  |
| 4 | MACD>0看多 | PASS | bullish | bullish |  |
| 5 | MACD<0看空 | PASS | bearish | bearish |  |
| 6 | MA5>MA10>MA20多头排列 | PASS | bullish_alignment | bullish_alignment |  |
| 7 | MA5<MA10<MA20空头排列 | PASS | bearish_alignment | bearish_alignment |  |
| 8 | 技术Agent返回AgentSignal | PASS | AgentSignal | AgentSignal |  |
| 9 | 技术Agent信号合法 | PASS | SignalType.BUY in container | SignalType.BUY NOT in container |  |
| 10 | 技术Agent熊市信号 | PASS | SignalType.SELL in container | SignalType.SELL NOT in container |  |
| 11 | 空数据技术Agent=HOLD | PASS | SignalType.HOLD | SignalType.HOLD |  |

### 风险Agent (5/5)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 风险Agent返回AgentSignal | PASS | AgentSignal | AgentSignal |  |
| 2 | 低风险Agent信号 | PASS | SignalType.BUY in container | SignalType.BUY NOT in container |  |
| 3 | 高风险Agent信号=SELL | PASS | SignalType.SELL | SignalType.SELL |  |
| 4 | 风险Agent写入risk信号 | PASS | Not None | var_95=-0.08 risk_score=10.0 risk_level= |  |
| 5 | 风险等级=extreme | PASS | extreme | extreme |  |

### 估值Agent (6/6)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 估值Agent返回AgentSignal | PASS | AgentSignal | AgentSignal |  |
| 2 | 低估值Agent信号 | PASS | SignalType.BUY in container | SignalType.BUY NOT in container |  |
| 3 | 高估值Agent信号 | PASS | SignalType.SELL in container | SignalType.SELL NOT in container |  |
| 4 | PE=8分位数低 | PASS | [0, 20] | 10 |  |
| 5 | PE<0分位数高 | PASS | >= 90 | 95 |  |
| 6 | PE=100分位数极高 | PASS | >= 90 | 95 |  |

### 评分映射 (11/11)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | signal_to_score(+1)=5.0 | PASS | 5.0 | 5 |  |
| 2 | signal_to_score(0)=3.0 | PASS | 3.0 | 3.0 |  |
| 3 | signal_to_score(-1)=1.0 | PASS | 1.0 | 1 |  |
| 4 | signal_to_score(+0.5)=4.0 | PASS | 4.0 | 4.0 |  |
| 5 | score_to_signal(4.0)=BUY | PASS | SignalType.BUY | SignalType.BUY |  |
| 6 | score_to_signal(1.5)=SELL | PASS | SignalType.SELL | SignalType.SELL |  |
| 7 | score_to_signal(3.0)=HOLD | PASS | SignalType.HOLD | SignalType.HOLD |  |
| 8 | score_to_signal(3.5)=BUY | PASS | SignalType.BUY | SignalType.BUY |  |
| 9 | score_to_signal(2.0)=SELL | PASS | SignalType.SELL | SignalType.SELL |  |
| 10 | final_score正确计算 | PASS | [3.79, 3.8099999999999996] | 3.8 |  |
| 11 | final_score含recommendation | PASS | SignalType.BUY in container | SignalType.BUY NOT in container |  |

### Agent评分 (4/4)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | BUY+0.8置信度评分 | PASS | [0.5, 1.0] | 0.9 |  |
| 2 | SELL+0.8置信度评分 | PASS | [0, 0.5] | 0.09999999999999998 |  |
| 3 | HOLD评分≈0.5 | PASS | 0.5 | 0.5 |  |
| 4 | None信号=0.5 | PASS | 0.5 | 0.5 |  |

### 情绪微调 (2/2)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 无新闻adjusted_score在[2.5,3.5] | PASS | [2.5, 3.5] | 3.0 |  |
| 2 | 北向大幅流出降低评分 | PASS | True | True |  |

### 量化评分 (2/2)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | quant_scorer含normalized_score | PASS | normalized_score in container | normalized_score NOT in container |  |
| 2 | quant_score在[1,5] | PASS | [1, 5] | 3.57 |  |

### 快速评分 (7/7)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | QuickScorer返回ETFState | PASS | ETFState | ETFState |  |
| 2 | QuickScorer产生评分 | PASS | Not None | 3.67 |  |
| 3 | final_score在[1,5] | PASS | [1, 5] | 3.67 |  |
| 4 | buffett信号已写入 | PASS | Not None | signal=<SignalType.BUY: 'buy'> confidenc |  |
| 5 | munger信号已写入 | PASS | Not None | signal=<SignalType.BUY: 'buy'> confidenc |  |
| 6 | graham信号已写入 | PASS | Not None | signal=<SignalType.BUY: 'buy'> confidenc |  |
| 7 | lynch信号已写入 | PASS | Not None | signal=<SignalType.HOLD: 'hold'> confide |  |

### 前端渲染 (12/12)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 解析出规则分析内容 | PASS | True | True | rule: PE(TTM)=6.5，低估值，安全边际充足；PB=0.90，破净，资产价值支撑； |
| 2 | 解析出LLM分析内容 | PASS | True | True | llm: 好的，我将以沃伦·巴菲特的视角分析。PE=6.5低于行业均值15，安全边际极高。 |
| 3 | 规则分析含PE | PASS | PE in container | PE NOT in container |  |
| 4 | LLM分析含巴菲特 | PASS | 巴菲特 in container | 巴菲特 NOT in container |  |
| 5 | LLM不可用时规则分析存在 | PASS | True | True |  |
| 6 | LLM不可用时LLM分析为空 | PASS |  |  |  |
| 7 | 旧格式无[规则分析]标记 | PASS | True | True |  |
| 8 | 仅规则分析时内容存在 | PASS | True | True |  |
| 9 | format_amount(None) | PASS | - | - |  |
| 10 | format_amount(1.5e8) | PASS | 1.50亿 | 1.50亿 |  |
| 11 | format_amount(50000) | PASS | 5万 | 5万 |  |
| 12 | format_amount(999) | PASS | 999 | 999 |  |

### 配置管理 (12/12)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | LLM provider | PASS | mimo | mimo |  |
| 2 | MIMO API Key | PASS | Not None | tp-cbb60glcqliqh3vlm6ljk7qqgyf4lpdhcryxi |  |
| 3 | MIMO Model | PASS | mimo-v2.5 | mimo-v2.5 |  |
| 4 | get_llm_config provider | PASS | mimo | mimo |  |
| 5 | get_llm_config含api_key | PASS | api_key in container | api_key NOT in container |  |
| 6 | 量化因子权重 | PASS | [0, 1] | 0.7 |  |
| 7 | Agent意见权重 | PASS | [0, 1] | 0.2 |  |
| 8 | 情绪微调权重 | PASS | [0, 1] | 0.1 |  |
| 9 | 权重总和≈1.0 | PASS | [0.99, 1.01] | 0.9999999999999999 |  |
| 10 | 初始资金>0 | PASS | >= 0 | 1000000.0 |  |
| 11 | 佣金费率合理 | PASS | [0, 0.001] | 0.00025 |  |
| 12 | top_n_per_sector>=1 | PASS | >= 1 | 5 |  |

### 异常边界 (20/20)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | 全空ETFState序列化成功 | PASS | True | True |  |
| 2 | 极端估值ETFState构造成功 | PASS | True | True |  |
| 3 | 全None技术分析=HOLD | PASS | SignalType.HOLD | SignalType.HOLD |  |
| 4 | 全None技术置信度低 | PASS | [0, 0.5] | 0.3 |  |
| 5 | 全None风险分析信号 | PASS | SignalType.BUY in container | SignalType.BUY NOT in container |  |
| 6 | 全None估值分析=HOLD | PASS | SignalType.HOLD | SignalType.HOLD |  |
| 7 | _safe_float(None)=None | PASS | - | - |  |
| 8 | _safe_float('abc')=None | PASS | - | - |  |
| 9 | _safe_float(0)=0.0 | PASS | 0.0 | 0.0 |  |
| 10 | _parse_money(None)=0 | PASS | 0 | 0 |  |
| 11 | _parse_money('2.02亿')=2.02e8 | PASS | 202000000.0 | 202000000.0 |  |
| 12 | _parse_money('500万')=5e6 | PASS | 5000000.0 | 5000000.0 |  |
| 13 | _parse_money('1000')=1000 | PASS | 1000.0 | 1000.0 |  |
| 14 | _parse_money('invalid')=0 | PASS | 0 | 0 |  |
| 15 | clean_code(SH600036) | PASS | 600036 | 600036 |  |
| 16 | clean_code(  600036  ) | PASS | 600036 | 600036 |  |
| 17 | 全空QuickScorer产生评分 | PASS | Not None | 3.0 |  |
| 18 | 全空final_score在[1,5] | PASS | [1, 5] | 3.0 |  |
| 19 | signal>1截断为1->5.0 | PASS | 5.0 | 5 |  |
| 20 | signal<-1截断为-1->1.0 | PASS | 1.0 | 1 |  |

### 数据获取 (27/29)

| # | 测试项 | 结果 | 预期 | 实际 | 说明 |
|---|--------|------|------|------|------|
| 1 | clean_code正常6位 | PASS | 600036 | 600036 |  |
| 2 | clean_code带sh前缀 | PASS | 600036 | 600036 |  |
| 3 | clean_code带sz前缀 | PASS | 000001 | 000001 |  |
| 4 | clean_code补零 | **FAIL** | 600036 | 060036 |  |
| 5 | clean_code空字符串 | PASS |  |  |  |
| 6 | clean_code港股5位 | **FAIL** | 01810 | 001810 |  |
| 7 | 内置ETF池非空 | PASS | True | True |  |
| 8 | 内置ETF池有code字段 | PASS | True | True |  |
| 9 | 内置ETF池有name字段 | PASS | True | True |  |
| 10 | 内置ETF池有industry字段 | PASS | True | True |  |
| 11 | get_stock_quote(A股)返回dict | PASS | True | True | 600036 招商银行 |
| 12 | A股quote.code | PASS | 600036 | 600036 |  |
| 13 | A股quote含招商银行 | PASS | 招商银行 in container | 招商银行 NOT in container |  |
| 14 | A股quote.current_price | PASS | Not None | 37.13 |  |
| 15 | get_stock_quote(港股)返回dict | PASS | True | True |  |
| 16 | 港股quote.code | PASS | 01810 | 01810 |  |
| 17 | get_stock_quote(名称)返回dict | PASS | True | True |  |
| 18 | 名称搜索code | PASS | 600036 | 600036 |  |
| 19 | 无效代码返回空dict | PASS | True | True |  |
| 20 | get_etf_spot返回DataFrame | PASS | True | True |  |
| 21 | etf_spot为空(可能非交易时段) | PASS | True | True |  |
| 22 | get_etf_hist返回DataFrame | PASS | True | True |  |
| 23 | etf_hist含close列 | PASS | close in container | close NOT in container |  |
| 24 | etf_hist行数>=20 | PASS | >= 20 | 3397 |  |
| 25 | get_stock_news返回DataFrame | PASS | True | True |  |
| 26 | get_last_trade_date返回字符串 | PASS | True | True |  |
| 27 | get_stock_period_returns返回dict | PASS | True | True |  |
| 28 | 废弃方法返回空DataFrame | PASS | True | True |  |
| 29 | mock方法返回空DataFrame | PASS | True | True |  |

---

## 未通过项差异说明

### 数据获取 > clean_code补零
- 预期: 600036
- 实际: 060036
- 说明: 

### 数据获取 > clean_code港股5位
- 预期: 01810
- 实际: 001810
- 说明: 

---

*报告生成于 2026-05-25 10:40:14，执行耗时 102.3s*