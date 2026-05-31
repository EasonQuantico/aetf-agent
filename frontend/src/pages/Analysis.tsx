import { useState } from 'react';
import { Card, Input, Button, Row, Col, Tag, Spin, Descriptions, message, Divider, Statistic, Alert } from 'antd';
import { SearchOutlined, ArrowUpOutlined, ArrowDownOutlined } from '@ant-design/icons';
import { analysisApi, type StockAnalysisResult } from '../services/api';

const signalColor = (signal: string) => {
  if (signal === 'buy') return 'red';
  if (signal === 'sell') return 'green';
  return 'default';
};

const signalText = (signal: string) => {
  if (signal === 'buy') return '买入';
  if (signal === 'sell') return '卖出';
  return '持有';
};

export default function Analysis() {
  const [code, setCode] = useState('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<StockAnalysisResult | null>(null);

  const handleAnalyze = async () => {
    if (!code.trim()) {
      message.warning('请输入股票代码');
      return;
    }
    setLoading(true);
    const hide = message.loading('正在进行深度分析（Buffett + Munger Agent，约需20-40秒）...', 0);
    try {
      const res = await analysisApi.analyzeStock(code.trim());
      setResult(res.data);
      hide();
      message.success('分析完成');
    } catch {
      hide();
      message.error('分析失败，请检查代码是否正确');
    } finally {
      setLoading(false);
    }
  };

  const formatNumber = (v: number | null | undefined, digits = 2) => {
    if (v === null || v === undefined) return '--';
    return v.toFixed(digits);
  };

  const formatVolume = (v: number | null | undefined) => {
    if (v === null || v === undefined) return '--';
    if (v >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
    if (v >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
    return v.toFixed(0);
  };

  return (
    <div>
      {/* 执行说明 */}
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="个股深度分析使用说明"
        description={
          <div>
            <p><strong>操作步骤：</strong>输入股票代码（如 600519、000858）→ 点击「分析」→ 等待Buffett和Munger Agent分析完成（约20-40秒）→ 查看分析报告。</p>
            <p><strong>分析内容：</strong>基本面数据、技术指标（MA/RSI/MACD/布林带）、风险指标（波动率/最大回撤/VaR）、资金流向、Buffett护城河分析、Munger逆向思维分析。</p>
            <p><strong>数据来源：</strong>实时行情（腾讯API）+ 历史K线 + 资金流向数据。</p>
          </div>
        }
      />
      <Card style={{ marginBottom: 16 }}>
        <Input.Search
          placeholder="输入股票代码，如 600519"
          value={code}
          onChange={e => setCode(e.target.value)}
          onSearch={handleAnalyze}
          enterButton={<Button type="primary" icon={<SearchOutlined />}>分析</Button>}
          loading={loading}
          size="large"
        />
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          {/* 基本信息 */}
          <Card title={`${result.name} (${result.code})`} style={{ marginBottom: 16 }}>
            <Row gutter={16}>
              <Col span={4}>
                <Statistic title="当前价格" value={result.quote.current_price} precision={2} />
              </Col>
              <Col span={4}>
                <Statistic
                  title="涨跌幅"
                  value={result.quote.change_pct}
                  precision={2}
                  suffix="%"
                  valueStyle={{ color: (result.quote.change_pct ?? 0) >= 0 ? '#C62828' : '#2E7D32' }}
                  prefix={(result.quote.change_pct ?? 0) >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
                />
              </Col>
              <Col span={4}>
                <Statistic title="PE(TTM)" value={result.quote.pe_ttm} precision={2} />
              </Col>
              <Col span={4}>
                <Statistic title="PB" value={result.quote.pb} precision={2} />
              </Col>
              <Col span={4}>
                <Statistic title="总市值" value={result.quote.market_cap} precision={2} suffix="亿" />
              </Col>
              <Col span={4}>
                <Statistic title="换手率" value={result.quote.turnover_rate} precision={2} suffix="%" />
              </Col>
            </Row>
          </Card>

          {/* 技术指标 */}
          {result.technical && (
            <Card title="技术指标" style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col span={3}><Statistic title="MA5" value={formatNumber(result.technical.ma5)} /></Col>
                <Col span={3}><Statistic title="MA10" value={formatNumber(result.technical.ma10)} /></Col>
                <Col span={3}><Statistic title="MA20" value={formatNumber(result.technical.ma20)} /></Col>
                <Col span={3}><Statistic title="MA60" value={formatNumber(result.technical.ma60)} /></Col>
                <Col span={3}><Statistic title="RSI(14)" value={formatNumber(result.technical.rsi_14)} /></Col>
                <Col span={3}>
                  <Statistic
                    title="MACD"
                    value={result.technical.macd === 'bullish' ? '金叉' : result.technical.macd === 'bearish' ? '死叉' : '中性'}
                    valueStyle={{ color: result.technical.macd === 'bullish' ? '#C62828' : result.technical.macd === 'bearish' ? '#2E7D32' : '#666' }}
                  />
                </Col>
                <Col span={3}><Statistic title="布林上轨" value={formatNumber(result.technical.boll_upper)} /></Col>
                <Col span={3}><Statistic title="布林下轨" value={formatNumber(result.technical.boll_lower)} /></Col>
              </Row>
            </Card>
          )}

          {/* 风险指标 */}
          {result.risk && (
            <Card title="风险指标" style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col span={4}>
                  <Statistic title="30日波动率" value={formatNumber(result.risk.volatility_30d)} suffix="%" />
                </Col>
                <Col span={4}>
                  <Statistic title="60日波动率" value={formatNumber(result.risk.volatility_60d)} suffix="%" />
                </Col>
                <Col span={4}>
                  <Statistic
                    title="最大回撤"
                    value={formatNumber(result.risk.max_drawdown_1y)}
                    suffix="%"
                    valueStyle={{ color: (result.risk.max_drawdown_1y ?? 0) < -20 ? '#2E7D32' : '#666' }}
                  />
                </Col>
                <Col span={4}>
                  <Statistic title="流动性评分" value={formatNumber(result.risk.liquidity_score, 1)} suffix="/5" />
                </Col>
                <Col span={4}>
                  <Statistic title="VaR(95%)" value={formatNumber(result.risk.var_95)} suffix="%" />
                </Col>
              </Row>
            </Card>
          )}

          {/* 资金流向 */}
          {result.fund_flow && (
            <Card title="资金流向" style={{ marginBottom: 16 }}>
              <Row gutter={16}>
                <Col span={8}>
                  <Statistic
                    title="主力净流入"
                    value={formatVolume(result.fund_flow.main_net)}
                    valueStyle={{ color: (result.fund_flow.main_net ?? 0) >= 0 ? '#C62828' : '#2E7D32' }}
                    prefix={(result.fund_flow.main_net ?? 0) >= 0 ? <ArrowUpOutlined /> : <ArrowDownOutlined />}
                  />
                </Col>
                <Col span={8}>
                  <Statistic title="流入" value={formatVolume(result.fund_flow.inflow)} valueStyle={{ color: '#C62828' }} />
                </Col>
                <Col span={8}>
                  <Statistic title="流出" value={formatVolume(result.fund_flow.outflow)} valueStyle={{ color: '#2E7D32' }} />
                </Col>
              </Row>
            </Card>
          )}

          {/* 综合评分 */}
          <Card style={{ marginBottom: 16 }}>
            <Row gutter={16} align="middle">
              <Col span={8}>
                <Descriptions column={1}>
                  <Descriptions.Item label="综合建议">
                    <Tag color={result.recommendation === 'buy' ? 'red' : result.recommendation === 'sell' ? 'green' : 'blue'}
                      style={{ fontSize: 16, padding: '4px 12px' }}>
                      {signalText(result.recommendation)}
                    </Tag>
                  </Descriptions.Item>
                  <Descriptions.Item label="综合评分">
                    <span style={{ fontSize: 24, fontWeight: 700 }}>{(result.score * 100).toFixed(0)}%</span>
                  </Descriptions.Item>
                </Descriptions>
              </Col>
              <Col span={8}>
                <Descriptions column={1}>
                  <Descriptions.Item label="Buffett 信号">
                    <Tag color={signalColor(result.buffett.signal)}>{signalText(result.buffett.signal)}</Tag>
                    <span style={{ marginLeft: 8 }}>置信度: {(result.buffett.confidence * 100).toFixed(0)}%</span>
                  </Descriptions.Item>
                  <Descriptions.Item label="Munger 信号">
                    <Tag color={signalColor(result.munger.signal)}>{signalText(result.munger.signal)}</Tag>
                    <span style={{ marginLeft: 8 }}>置信度: {(result.munger.confidence * 100).toFixed(0)}%</span>
                  </Descriptions.Item>
                </Descriptions>
              </Col>
            </Row>
          </Card>

          {/* Agent 分析详情 */}
          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="Buffett 分析" style={{ marginBottom: 16 }}>
                <div style={{ whiteSpace: 'pre-wrap', maxHeight: 400, overflow: 'auto' }}>
                  {result.buffett.reasoning}
                </div>
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="Munger 分析" style={{ marginBottom: 16 }}>
                <div style={{ whiteSpace: 'pre-wrap', maxHeight: 400, overflow: 'auto' }}>
                  {result.munger.reasoning}
                </div>
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
