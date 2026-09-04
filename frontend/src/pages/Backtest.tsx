import { useState } from 'react';
import { Card, Input, DatePicker, Button, Table, Row, Col, Spin, message, Tabs, Tag, Alert, InputNumber, Slider, Space, Radio, Divider, Tooltip } from 'antd';
import { SaveOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { backtestApi, historyApi, type BacktestCompareResult } from '../services/api';

const MACD_PRESETS = [
  { label: '短线 (6/13/5)', value: 'short', fast: 6, slow: 13, signal: 5 },
  { label: '默认 (10/20/8)', value: 'default', fast: 10, slow: 20, signal: 8 },
  { label: '中长线 (24/52/18)', value: 'long', fast: 24, slow: 52, signal: 18 },
];

export default function Backtest() {
  const [code, setCode] = useState('');
  const [startDate, setStartDate] = useState<string>('');
  const [endDate, setEndDate] = useState<string>('');
  const [initialCapital, setInitialCapital] = useState<number>(1000000);
  const [reserveRatio, setReserveRatio] = useState<number>(10);
  const [buyAllocation, setBuyAllocation] = useState<number>(20);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<BacktestCompareResult | null>(null);

  // MACD parameters
  const [macdPreset, setMacdPreset] = useState<string>('default');
  const [macdFast, setMacdFast] = useState<number>(10);
  const [macdSlow, setMacdSlow] = useState<number>(20);
  const [macdSignal, setMacdSignal] = useState<number>(8);

  // Bollinger parameters
  const [bollWindow, setBollWindow] = useState<number>(20);
  const [bollStd, setBollStd] = useState<number>(2.0);

  // Grid parameters
  const [gridMinChangePct, setGridMinChangePct] = useState<number>(0);

  const handleMacdPresetChange = (preset: string) => {
    setMacdPreset(preset);
    const p = MACD_PRESETS.find(m => m.value === preset);
    if (p) {
      setMacdFast(p.fast);
      setMacdSlow(p.slow);
      setMacdSignal(p.signal);
    }
  };

  const handleCompare = async () => {
    if (!code.trim()) {
      message.warning('请输入ETF或股票代码');
      return;
    }
    setLoading(true);
    const hide = message.loading('正在运行多策略回测对比（MACD/布林带/网格/买入持有 + 沪深300基准）...', 0);
    try {
      const res = await backtestApi.compare(
        code.trim(),
        startDate || undefined,
        endDate || undefined,
        initialCapital,
        reserveRatio / 100,
        buyAllocation / 100,
        macdFast,
        macdSlow,
        macdSignal,
        bollWindow,
        bollStd,
        gridMinChangePct / 100,
      );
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

  const handleSave = async () => {
    if (!result) {
      message.warning('暂无回测结果可保存');
      return;
    }
    setSaving(true);
    try {
      const label = `${result.code}${result.code_name ? '_' + result.code_name : ''}_回测_${new Date().toISOString().slice(0, 10)}`;
      await historyApi.save('backtest', label, result);
      message.success('已保存到历史记录');
    } catch {
      message.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  const getTradeMarkers = (name: string) => {
    const trades = result?.trades_detail?.[name]?.trades ?? [];
    return trades.map(t => ({
      coord: [t.date, result?.curves?.[name]?.find(p => p[0] === t.date)?.[1] ?? 0],
      symbol: 'circle',
      symbolSize: 8,
      itemStyle: { color: t.type === 'buy' ? '#C62828' : '#2E7D32' },
      label: { show: true, formatter: t.type === 'buy' ? 'B' : 'S', position: t.type === 'buy' ? 'top' : 'bottom', fontSize: 10 },
      tooltip: { formatter: `${t.date} ${t.type === 'buy' ? '买入' : '卖出'} \\n价格: ${t.price?.toFixed?.(2) ?? t.price}\\n数量: ${t.shares}\\n金额: ${t.amount?.toFixed?.(2) ?? t.amount}` },
    }));
  };

  // 收益曲线对比图（包含沪深300）
  const curveOption = result ? {
    title: {
      text: `${result.code_name ? result.code_name + ' ' : ''}${result.code} 策略净值对比`,
      left: 'center',
    },
    tooltip: { trigger: 'axis' },
    legend: {
      data: [...Object.keys(result.curves), '沪深300'],
      bottom: 0,
    },
    xAxis: {
      type: 'time',
    },
    yAxis: { type: 'value', name: '净值' },
    series: [
      ...Object.entries(result.curves).map(([name, values]) => ({
        name,
        type: 'line' as const,
        data: values.map(([t, v]) => [t, v]),
        smooth: true,
        symbol: 'none',
        encode: { x: 0, y: 1 },
        markPoint: {
          data: getTradeMarkers(name),
          animation: false,
        },
      })),
      ...(result.csi300_curve && result.csi300_curve.length > 0 ? [{
        name: '沪深300',
        type: 'line' as const,
        data: result.csi300_curve.map(([t, v]) => [t, v]),
        smooth: true,
        symbol: 'none',
        encode: { x: 0, y: 1 },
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
    {
      title: () => <Tooltip title="佣金（万2.5双向，最低5元）+ 过户费（沪市万0.1）+ 滑点（万1）">总交易费</Tooltip>,
      dataIndex: 'total_fees', key: 'total_fees',
      render: (v: number) => v?.toFixed(2),
    },
    { title: '佣金', dataIndex: 'total_commission', key: 'total_commission', render: (v: number) => v?.toFixed(2) },
    { title: '过户费', dataIndex: 'total_transfer_fee', key: 'total_transfer_fee', render: (v: number) => v?.toFixed(2) },
    { title: '滑点', dataIndex: 'total_slippage', key: 'total_slippage', render: (v: number) => v?.toFixed(2) },
  ];

  // 交易详情列
  const tradeColumns = [
    { title: '日期', dataIndex: 'date', key: 'date' },
    {
      title: '类型', dataIndex: 'type', key: 'type',
      render: (v: string) => <Tag color={v === 'buy' ? 'red' : 'green'}>{v === 'buy' ? '买入' : '卖出'}</Tag>,
    },
    { title: '价格', dataIndex: 'price', key: 'price', render: (v: number) => v?.toFixed(4) },
    { title: '数量', dataIndex: 'shares', key: 'shares' },
    { title: '金额', dataIndex: 'amount', key: 'amount', render: (v: number) => v?.toFixed(2) },
    {
      title: () => <Tooltip title="佣金 + 过户费 + 滑点">总费用</Tooltip>,
      key: 'total_fee',
      render: (_: any, r: any) => ((r.commission || 0) + (r.transfer_fee || 0) + (r.slippage || 0)).toFixed(2),
    },
    { title: '佣金', dataIndex: 'commission', key: 'commission', render: (v: number) => v?.toFixed(2) },
    { title: '过户费', dataIndex: 'transfer_fee', key: 'transfer_fee', render: (v: number) => v?.toFixed(2) },
    { title: '滑点', dataIndex: 'slippage', key: 'slippage', render: (v: number) => v?.toFixed(2) },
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
            <p><strong>操作步骤：</strong>输入ETF或股票代码 → 选择起止日期（可选）→ 设置策略参数 → 点击「回测对比」→ 查看多策略对比结果。</p>
            <p><strong>对比策略：</strong>MACD（均线交叉，可选短线/默认/中长线）、布林带（上下轨突破，可调参数）、网格交易（自动网格买卖）、买入持有（基准）+ 沪深300指数对比。</p>
            <p><strong>输出内容：</strong>收益曲线对比图、策略指标表（年化收益/最大回撤/夏普比率/胜率）、交易详情。</p>
          </div>
        }
      />
      <Card style={{ marginBottom: 16 }}>
        <Row gutter={16} align="middle" style={{ marginBottom: 12 }}>
          <Col><Input placeholder="ETF或股票代码" value={code} onChange={e => setCode(e.target.value)} style={{ width: 150 }} /></Col>
          <Col><DatePicker placeholder="开始日期" onChange={d => setStartDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col><DatePicker placeholder="结束日期" onChange={d => setEndDate(d?.format('YYYY-MM-DD') || '')} /></Col>
          <Col>
            <Space>
              <div>
                <div style={{fontSize:12,color:'#666',marginBottom:4}}>初始资金(元)</div>
                <InputNumber min={10000} step={100000} value={initialCapital} onChange={v => setInitialCapital(v ?? 1000000)} style={{width:160}} />
              </div>
              <div>
                <div style={{fontSize:12,color:'#666',marginBottom:4}}>保护红线 {reserveRatio}%</div>
                <Slider min={0} max={50} step={1} value={reserveRatio} onChange={v => setReserveRatio(Array.isArray(v) ? v[0] : v)} style={{width:140}} />
              </div>
            </Space>
          </Col>
        </Row>

        <Divider style={{ margin: '12px 0' }} />

        <Row gutter={24}>
          <Col>
            <div style={{fontSize:12,color:'#666',marginBottom:8,fontWeight:600}}>MACD 参数</div>
            <Radio.Group value={macdPreset} onChange={e => handleMacdPresetChange(e.target.value)} style={{marginBottom:8}}>
              {MACD_PRESETS.map(p => (
                <Radio.Button key={p.value} value={p.value}>{p.label}</Radio.Button>
              ))}
            </Radio.Group>
            <Space size="small">
              <div>
                <div style={{fontSize:11,color:'#999'}}>快线</div>
                <InputNumber min={2} max={60} value={macdFast} onChange={v => { setMacdFast(v ?? 10); setMacdPreset(''); }} style={{width:60}} size="small" />
              </div>
              <div>
                <div style={{fontSize:11,color:'#999'}}>慢线</div>
                <InputNumber min={5} max={120} value={macdSlow} onChange={v => { setMacdSlow(v ?? 20); setMacdPreset(''); }} style={{width:60}} size="small" />
              </div>
              <div>
                <div style={{fontSize:11,color:'#999'}}>信号</div>
                <InputNumber min={2} max={30} value={macdSignal} onChange={v => { setMacdSignal(v ?? 8); setMacdPreset(''); }} style={{width:60}} size="small" />
              </div>
            </Space>
          </Col>

          <Col>
            <div style={{fontSize:12,color:'#666',marginBottom:8,fontWeight:600}}>网格 参数</div>
            <Space size="middle">
              <div>
                <div style={{fontSize:11,color:'#999',marginBottom:4}}>单次买入比例: {buyAllocation}%</div>
                <Slider min={1} max={100} step={1} value={buyAllocation} onChange={v => setBuyAllocation(Array.isArray(v) ? v[0] : v)} style={{width:140}} />
              </div>
              <div>
                <div style={{fontSize:11,color:'#999',marginBottom:4}}>涨跌阈值: {gridMinChangePct === 0 ? '关闭' : gridMinChangePct + '%'}</div>
                <Slider min={0} max={20} step={1} value={gridMinChangePct} onChange={v => setGridMinChangePct(Array.isArray(v) ? v[0] : v)} style={{width:140}} />
              </div>
            </Space>
          </Col>

          <Col>
            <div style={{fontSize:12,color:'#666',marginBottom:8,fontWeight:600}}>布林带 参数</div>
            <Space size="middle">
              <div>
                <div style={{fontSize:11,color:'#999',marginBottom:4}}>中轨周期: {bollWindow}</div>
                <Slider min={10} max={50} step={1} value={bollWindow} onChange={v => setBollWindow(Array.isArray(v) ? v[0] : v)} style={{width:140}} />
              </div>
              <div>
                <div style={{fontSize:11,color:'#999',marginBottom:4}}>标准差倍数: {bollStd}</div>
                <Slider min={1} max={3} step={0.1} value={bollStd} onChange={v => setBollStd(Array.isArray(v) ? v[0] : v)} style={{width:140}} />
              </div>
            </Space>
          </Col>

          <Col style={{display:'flex',alignItems:'flex-end'}}>
            <Button type="primary" onClick={handleCompare} loading={loading} size="large">回测对比</Button>
          </Col>
        </Row>
      </Card>

      {loading && <Spin size="large" style={{ display: 'block', margin: '40px auto' }} />}

      {result && (
        <>
          <Card title={`${result.code_name ? result.code_name + ' ' : ''}${result.code} 回测对比 (${result.start_date} ~ ${result.end_date})`} style={{ marginBottom: 16 }}
            extra={
              <Button
                type="primary"
                icon={<SaveOutlined />}
                onClick={handleSave}
                loading={saving}
              >
                保存到历史
              </Button>
            }
          >
            <p>初始资金: {initialCapital.toLocaleString()} 元 | 保留资金比例: {reserveRatio}% | MACD: {macdFast}/{macdSlow}/{macdSignal} | 布林带: {bollWindow}期/{bollStd}倍标准差 | 网格买入: {buyAllocation}%/阈值: {gridMinChangePct === 0 ? '关闭' : gridMinChangePct + '%'} | 数据点: {result.data_points} | 沪深300对比: {result.csi300_curve?.length > 0 ? '已包含' : '无数据'}</p>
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
