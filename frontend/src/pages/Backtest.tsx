import { useState } from 'react';
import { Card, Input, DatePicker, Button, Table, Row, Col, Spin, message } from 'antd';
import ReactECharts from 'echarts-for-react';
import { backtestApi, type BacktestCompareResult } from '../services/api';
import dayjs from 'dayjs';

export default function Backtest() {
  const [code, setCode] = useState('');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestCompareResult | null>(null);

  const handleCompare = async () => {
    if (!code.trim()) {
      message.warning('请输入ETF代码');
      return;
    }
    setLoading(true);
    try {
      const res = await backtestApi.compare(code.trim(), startDate || undefined, endDate || undefined);
      setResult(res.data);
    } catch {
      message.error('回测失败');
    } finally {
      setLoading(false);
    }
  };

  const curveOption = result ? {
    tooltip: { trigger: 'axis' },
    legend: { data: Object.keys(result.curves) },
    xAxis: {
      type: 'category',
      data: result.curves[Object.keys(result.curves)[0]]?.map((_, i) => i) || [],
    },
    yAxis: { type: 'value', name: '净值' },
    series: Object.entries(result.curves).map(([name, values]) => ({
      name,
      type: 'line',
      data: values,
      smooth: true,
    })),
  } : null;

  const columns = [
    { title: '策略', dataIndex: 'strategy', key: 'strategy' },
    { title: '年化收益', dataIndex: 'annual_return', key: 'annual_return', render: (v: number) => `${(v * 100).toFixed(2)}%` },
    { title: '最大回撤', dataIndex: 'max_drawdown', key: 'max_drawdown', render: (v: number) => `${(v * 100).toFixed(2)}%` },
    { title: '夏普比率', dataIndex: 'sharpe_ratio', key: 'sharpe_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '索提诺', dataIndex: 'sortino_ratio', key: 'sortino_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '卡玛比率', dataIndex: 'calmar_ratio', key: 'calmar_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '胜率', dataIndex: 'win_rate', key: 'win_rate', render: (v: number) => `${(v * 100).toFixed(1)}%` },
    { title: '交易次数', dataIndex: 'total_trades', key: 'total_trades' },
  ];

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col><Input placeholder="ETF代码" value={code} onChange={e => setCode(e.target.value)} style={{ width: 150 }} /></Col>
          <Col><DatePicker placeholder="开始日期" onChange={d => setStartDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><DatePicker placeholder="结束日期" onChange={d => setEndDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><Button type="primary" onClick={handleCompare} loading={loading}>回测对比</Button></Col>
        </Row>
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          <Card title={`${result.code} 回测对比 (${result.start_date} ~ ${result.end_date})`} style={{ marginBottom: 16 }}>
            <Table columns={columns} dataSource={result.strategies} rowKey="strategy" pagination={false} />
          </Card>

          {curveOption && (
            <Card title="收益曲线对比">
              <ReactECharts option={curveOption} style={{ height: 400 }} />
            </Card>
          )}
        </>
      )}
    </div>
  );
}
