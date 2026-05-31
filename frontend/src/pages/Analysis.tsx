import { useState } from 'react';
import { Card, Input, Button, Row, Col, Tag, Spin, Descriptions, message } from 'antd';
import { SearchOutlined } from '@ant-design/icons';
import { analysisApi, type StockAnalysisResult } from '../services/api';

const signalColor = (signal: string) => {
  if (signal === 'buy') return 'red';
  if (signal === 'sell') return 'green';
  return 'default';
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

  return (
    <div>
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
          <Card title={`${result.name} (${result.code})`} style={{ marginBottom: 16 }}>
            <Descriptions column={3}>
              <Descriptions.Item label="当前价格">{result.quote.current_price?.toFixed(2)}</Descriptions.Item>
              <Descriptions.Item label="涨跌幅">
                <span style={{ color: (result.quote.change_pct ?? 0) >= 0 ? '#C62828' : '#2E7D32' }}>
                  {result.quote.change_pct?.toFixed(2)}%
                </span>
              </Descriptions.Item>
              <Descriptions.Item label="行业">{result.quote.industry || '--'}</Descriptions.Item>
              <Descriptions.Item label="PE(TTM)">{result.quote.pe_ttm?.toFixed(2) ?? '--'}</Descriptions.Item>
              <Descriptions.Item label="PB">{result.quote.pb?.toFixed(2) ?? '--'}</Descriptions.Item>
              <Descriptions.Item label="综合评分">
                <Tag color={result.recommendation === 'buy' ? 'red' : result.recommendation === 'sell' ? 'green' : 'blue'}>
                  {result.recommendation.toUpperCase()} ({(result.score * 100).toFixed(0)}%)
                </Tag>
              </Descriptions.Item>
            </Descriptions>
          </Card>

          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="Buffett 分析" style={{ marginBottom: 16 }}>
                <p><strong>信号:</strong> <Tag color={signalColor(result.buffett.signal)}>{result.buffett.signal.toUpperCase()}</Tag></p>
                <p><strong>置信度:</strong> {(result.buffett.confidence * 100).toFixed(0)}%</p>
                <p style={{ whiteSpace: 'pre-wrap' }}>{result.buffett.reasoning}</p>
              </Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="Munger 分析" style={{ marginBottom: 16 }}>
                <p><strong>信号:</strong> <Tag color={signalColor(result.munger.signal)}>{result.munger.signal.toUpperCase()}</Tag></p>
                <p><strong>置信度:</strong> {(result.munger.confidence * 100).toFixed(0)}%</p>
                <p style={{ whiteSpace: 'pre-wrap' }}>{result.munger.reasoning}</p>
              </Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
