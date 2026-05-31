import { useState } from 'react';
import { Card, Input, DatePicker, Button, Table, Row, Col, Spin, message, Tabs, Tag, Alert } from 'antd';
import ReactECharts from 'echarts-for-react';
import { backtestApi, type BacktestCompareResult } from '../services/api';

export default function Backtest() {
  const [code, setCode] = useState('');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestCompareResult | null>(null);

  const handleCompare = async () => {
    if (!code.trim()) {
      message.warning('请输入ETF或股票代码');
      return;
    }
    setLoading(true);
    const hide = message.loading('正在运行多策略回测对比（MACD/布林带/买入持有 + 沪深300基准）...', 0);
    try {
      const res = await backtestApi.compare(code.trim(), startDate || undefined, endDate || undefined);
      setResult(res.data);
      hide();
      message.success('回测完成');
    } catch {
      hide();
      message.error('回测失败');
    } finally {
      setLoading(false);
    }
  };

  // 收益曲线对比图（包含沪深300）
  const curveOption = result ? {
    tooltip: { trigger: 'axis' },
    legend: {
      data: [...Object.keys(result.curves), '沪深300'],
    },
    xAxis: {
      type: 'category',
      data: result.curves[Object.keys(result.curves)[0]]?.map((_, i) => i) || [],
    },
    yAxis: { type: 'value', name: '净值' },
    series: [
      ...Object.entries(result.curves).map(([name, values]) => ({
        name,
        type: 'line' as const,
        data: values,
        smooth: true,
      })),
      ...(result.csi300_curve && result.csi300_curve.length > 0 ? [{
        name: '沪深300',
        type: 'line' as const,
        data: result.csi300_curve,
        smooth: true,
        lineStyle: { type: 'dashed' as const, color: '#999' },
      }] : []),
    ],
  } : null;

  // 策略指标表格列
  const columns = [
    { title: '策略', dataIndex: 'strategy', key: 'strategy' },
    {
      title: '年化收益', dataIndex: 'annual_return', key: 'annual_return',
      render: (v: number) => <span style={{ color: v >= 0 ? '#C62828' : '#2E7D32' }}>{(v * 100).toFixed(2)}%</span>,
    },
    {
      title: '最大回撤', dataIndex: 'max_drawdown', key: 'max_drawdown',
      render: (v: number) => `${(v * 100).toFixed(2)}%`,
    },
    { title: '夏普比率', dataIndex: 'sharpe_ratio', key: 'sharpe_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '索提诺', dataIndex: 'sortino_ratio', key: 'sortino_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '卡玛比率', dataIndex: 'calmar_ratio', key: 'calmar_ratio', render: (v: number) => v?.toFixed(2) },
    { title: '胜率', dataIndex: 'win_rate', key: 'win_rate', render: (v: number) => `${(v * 100).toFixed(1)}%` },
    { title: '交易次数', dataIndex: 'total_trades', key: 'total_trades' },
  ];

  // 交易详情列
  const tradeColumns = [
    { title: '日期', dataIndex: 'date', key: 'date' },
    {
      title: '类型', dataIndex: 'type', key: 'type',
      render: (v: string) => <Tag color={v === 'buy' ? 'red' : 'green'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    { title: '价格', dataIndex: 'price', key: 'price', render: (v: number) => v?.toFixed(2) },
    { title: '数量', dataIndex: 'shares', key: 'shares' },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: number) => v?.toFixed(2) },
  ];

  return (
    <div>
      {/* 执行说明 */}
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="回测报告使用说明"
        description={
          <div>
            <p><strong>操作步骤：</strong>输入ETF或股票代码 → 选择起止日期（可选）→ 点击「回测对比」→ 查看多策略对比结果。</p>
            <p><strong>对比策略：</strong>MACD（均线交叉）、布林带（上下轨突破）、买入持有（基准）+ 沪深300指数对比。</p>
            <p><strong>输出内容：</strong>收益曲线对比图、策略指标表（年化收益/最大回撤/夏普比率/胜率）、交易详情。</p>
          </div>
        }
      />
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle">
          <Col><Input placeholder="ETF或股票代码" value={code} onChange={e => setCode(e.target.value)} style={{ width: 150 }} /></Col>
          <Col><DatePicker placeholder="开始日期" onChange={d => setStartDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><DatePicker placeholder="结束日期" onChange={d => setEndDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><Button type="primary" onClick={handleCompare} loading={loading}>回测对比</Button></Col>
        </Row>
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          <Card title={`${result.code} 回测对比 (${result.start_date} ~ ${result.end_date})`} style={{ marginBottom: 16 }}>
            <p>数据点: {result.data_points} | 沪深300对比: {result.csi300_curve?.length > 0 ? '已包含' : '无数据'}</p>
            <Table columns={columns} dataSource={result.strategies} rowKey="strategy" pagination={false} />
          </Card>

          {curveOption && (
            <Card title="收益曲线对比" style={{ marginBottom: 16 }}>
              <ReactECharts option={curveOption} style={{ height: 400 }} />
            </Card>
          )}

          {result.trades_detail && Object.keys(result.trades_detail).length > 0 && (
            <Card title="交易详情">
              <Tabs items={Object.entries(result.trades_detail).map(([name, detail]) => ({
                key: name,
                label: `${name} (${detail.total_trades}笔)`,
                children: (
                  <Table
                    columns={tradeColumns}
                    dataSource={detail.trades}
                    rowKey={(_, i) => String(i)}
                    pagination={{ pageSize: 10 }}
                    size="small"
                  />
                ),
              }))} />
            </Card>
          )}
        </>
      )}
    </div>
  );
}
