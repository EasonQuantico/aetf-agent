import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Spin, Statistic, message, Table, Tag, Space, Tooltip, Alert, Button } from 'antd';
import { ReloadOutlined, SaveOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { scoringApi, historyApi, type ScoringResult, type IndustryData } from '../services/api';

export default function Scoring() {
  const [poolType, setPoolType] = useState<'etf' | 'stock'>('etf');
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [poolData, setPoolData] = useState<ScoringResult | null>(null);
  const [industryData, setIndustryData] = useState<IndustryData[]>([]);

  const fetchData = async () => {
    setLoading(true);
    const hide = message.loading(`正在加载${poolType === 'etf' ? 'ETF' : '个股'}评分数据...`, 0);
    try {
      const [poolRes, indRes] = await Promise.all([
        scoringApi.getPool(poolType),
        scoringApi.getIndustry(poolType),
      ]);
      setPoolData(poolRes.data);
      setIndustryData(indRes.data.industries);
      hide();
      message.success('评分数据加载完成');
    } catch (err: any) {
      hide();
      const detail = err?.response?.data?.detail || err?.message || '未知错误';
      if (err?.response?.status === 404) {
        message.warning(`暂无缓存数据：${detail}`);
        setPoolData(null);
        setIndustryData([]);
      } else {
        message.error(`获取评分数据失败：${detail}`);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [poolType]);

  const handleSave = async () => {
    if (!poolData) {
      message.warning('暂无评分数据可保存');
      return;
    }
    setSaving(true);
    try {
      const label = `${poolType === 'etf' ? 'ETF' : '个股'}评分_${new Date().toISOString().slice(0, 10)}`;
      await historyApi.save('score_table', label, poolData);
      message.success('已保存到历史记录');
    } catch {
      message.error('保存失败');
    } finally {
      setSaving(false);
    }
  };

  const industryPieOption = useMemo(() => ({
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      data: industryData.map(d => ({ name: d.industry, value: d.count })),
    }],
  }), [industryData]);

  const industryBarOption = useMemo(() => ({
    tooltip: { trigger: 'axis' },
    xAxis: { type: 'category', data: industryData.map(d => d.industry), axisLabel: { rotate: 45 } },
    yAxis: { type: 'value', name: '平均涨跌幅(%)' },
    series: [{
      type: 'bar',
      data: industryData.map(d => ({
        value: d.avg_change,
        itemStyle: { color: d.avg_change >= 0 ? '#C62828' : '#2E7D32' },
      })),
    }],
  }), [industryData]);

  const scoreColumns = [
    { title: '代码', dataIndex: 'code', key: 'code', width: 90 },
    { title: '名称', dataIndex: 'name', key: 'name', width: 110 },
    { title: '行业', dataIndex: 'industry', key: 'industry', width: 90,
      render: (v: string) => v || '其他' },
    {
      title: '涨跌幅', dataIndex: 'change_pct', key: 'change_pct', width: 90,
      render: (v: number) => (
        <span style={{ color: (v ?? 0) >= 0 ? '#C62828' : '#2E7D32', fontWeight: 600 }}>
          {v > 0 ? '+' : ''}{v?.toFixed(2)}%
        </span>
      ),
      sorter: (a: any, b: any) => (a.change_pct || 0) - (b.change_pct || 0),
    },
    {
      title: () => <Tooltip title="动量因子(涨跌幅)">动量</Tooltip>,
      key: 'momentum', width: 70,
      render: (_: any, r: any) => r.score?.momentum?.toFixed(1) ?? '--',
    },
    {
      title: () => <Tooltip title="流动性因子(换手率)">流动性</Tooltip>,
      key: 'liquidity', width: 70,
      render: (_: any, r: any) => r.score?.liquidity?.toFixed(1) ?? '--',
    },
    {
      title: () => <Tooltip title="估值因子(PE/PB)">估值</Tooltip>,
      key: 'valuation', width: 70,
      render: (_: any, r: any) => r.score?.valuation?.toFixed(1) ?? '--',
    },
    {
      title: () => <Tooltip title="量化评分 = 动量*0.4 + 流动性*0.3 + 成交额*0.3">量化</Tooltip>,
      key: 'quant_score', width: 80,
      render: (_: any, r: any) => {
        const v = r.score?.quant_score;
        if (!v) return '--';
        const color = v >= 3.5 ? '#C62828' : v >= 2.5 ? '#1677ff' : '#2E7D32';
        return <span style={{ fontWeight: 700, color }}>{v.toFixed(2)}</span>;
      },
      sorter: (a: any, b: any) => (a.score?.quant_score || 0) - (b.score?.quant_score || 0),
    },
    {
      title: () => <Tooltip title="Agent评分 = 估值*0.4 + 趋势*0.35 + 风险*0.25">Agent</Tooltip>,
      key: 'agent_score', width: 80,
      render: (_: any, r: any) => {
        const v = r.score?.agent_score;
        if (!v) return '--';
        const color = v >= 3.5 ? '#C62828' : v >= 2.5 ? '#1677ff' : '#2E7D32';
        return <span style={{ fontWeight: 700, color }}>{v.toFixed(2)}</span>;
      },
    },
    {
      title: () => <Tooltip title="综合评分 = 量化*0.5 + Agent*0.5">综合</Tooltip>,
      key: 'final_score', width: 80,
      render: (_: any, r: any) => {
        const score = r.score?.final_score;
        if (!score) return '--';
        const color = score >= 3.8 ? '#C62828' : score >= 2.8 ? '#1677ff' : '#2E7D32';
        return <span style={{ fontWeight: 700, fontSize: 15, color }}>{score.toFixed(2)}</span>;
      },
      sorter: (a: any, b: any) => (a.score?.final_score || 0) - (b.score?.final_score || 0),
      defaultSortOrder: 'descend' as const,
    },
    {
      title: '建议', key: 'recommendation', width: 70,
      render: (_: any, r: any) => {
        const rec = r.score?.recommendation || 'hold';
        const color = rec === 'buy' ? 'red' : rec === 'sell' ? 'green' : 'blue';
        const text = rec === 'buy' ? '买入' : rec === 'sell' ? '卖出' : '持有';
        return <Tag color={color}>{text}</Tag>;
      },
    },
  ];

  const recPieOption = useMemo(() => {
    if (!poolData?.recommendation_counts) return null;
    const counts = poolData.recommendation_counts ?? {};
    return {
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      series: [{
        type: 'pie',
        radius: ['35%', '65%'],
        data: [
          { name: '买入', value: counts.buy || 0, itemStyle: { color: '#C62828' } },
          { name: '持有', value: counts.hold || 0, itemStyle: { color: '#1677ff' } },
          { name: '卖出', value: counts.sell || 0, itemStyle: { color: '#2E7D32' } },
        ],
      }],
    };
  }, [poolData]);

  const industryScoreBarOption = useMemo(() => {
    if (!poolData?.industry_avg_score) return null;
    const scores = poolData.industry_avg_score ?? {};
    const industries = Object.keys(scores);
    if (industries.length === 0) return null;
    return {
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: industries, axisLabel: { rotate: 45 } },
      yAxis: { type: 'value', name: '平均评分', min: 1, max: 5 },
      series: [{
        type: 'bar',
        data: industries.map(ind => ({
          value: scores[ind],
          itemStyle: { color: scores[ind] >= 3.5 ? '#C62828' : scores[ind] >= 2.5 ? '#1677ff' : '#2E7D32' },
        })),
      }],
    };
  }, [poolData]);

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      {/* 执行说明 */}
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="评分汇总使用说明"
        description={
          <div>
            <p><strong>操作步骤：</strong>选择数据池类型（ETF/个股）→ 系统自动加载缓存数据并评分 → 查看评分表格和图表分析。</p>
            <p><strong>评分公式：</strong>量化评分 = 动量*0.4 + 流动性*0.3 + 成交额*0.3 | Agent评分 = 估值*0.4 + 趋势*0.35 + 风险*0.25 | 综合 = 量化*0.5 + Agent*0.5</p>
            <p><strong>数据来源：</strong>从数据池页面刷新后的每日缓存数据。如无数据，请先到数据池页面刷新。</p>
          </div>
        }
      />

      <Card style={{ marginBottom: 16 }}>
        <Space>
          <Select value={poolType} onChange={setPoolType} style={{ width: 200 }}>
            <Select.Option value="etf">ETF 数据池</Select.Option>
            <Select.Option value="stock">个股数据池</Select.Option>
          </Select>
          <ReloadOutlined onClick={fetchData} style={{ cursor: 'pointer', fontSize: 18 }} />
          {poolData && (
            <Button
              type="primary"
              icon={<SaveOutlined />}
              onClick={handleSave}
              loading={saving}
            >
              保存到历史
            </Button>
          )}
        </Space>
      </Card>

      {poolData && (
        <>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={4}><Card><Statistic title="总数" value={poolData.total} /></Card></Col>
            <Col span={4}><Card><Statistic title="行业数" value={Object.keys(poolData.industry_distribution).length} /></Card></Col>
            <Col span={4}>
              <Card><Statistic title="买入" value={poolData.recommendation_counts?.buy || 0} valueStyle={{ color: '#C62828' }} /></Card>
            </Col>
            <Col span={4}>
              <Card><Statistic title="持有" value={poolData.recommendation_counts?.hold || 0} valueStyle={{ color: '#1677ff' }} /></Card>
            </Col>
            <Col span={4}>
              <Card><Statistic title="卖出" value={poolData.recommendation_counts?.sell || 0} valueStyle={{ color: '#2E7D32' }} /></Card>
            </Col>
            <Col span={4}>
              <Card><Statistic title="上涨行业" value={Object.values(poolData.industry_avg_change).filter(v => v > 0).length} valueStyle={{ color: '#C62828' }} /></Card>
            </Col>
          </Row>

          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} md={8}>
              <Card title="行业分布"><ReactECharts option={industryPieOption} style={{ height: 300 }} /></Card>
            </Col>
            <Col xs={24} md={8}>
              <Card title="推荐分布">{recPieOption && <ReactECharts option={recPieOption} style={{ height: 300 }} />}</Card>
            </Col>
            <Col xs={24} md={8}>
              <Card title="行业平均涨跌幅"><ReactECharts option={industryBarOption} style={{ height: 300 }} /></Card>
            </Col>
          </Row>

          {industryScoreBarOption && (
            <Card title="行业平均评分" style={{ marginBottom: 16 }}>
              <ReactECharts option={industryScoreBarOption} style={{ height: 300 }} />
            </Card>
          )}

          <Card title="评分详情">
            <Table
              columns={scoreColumns}
              dataSource={poolData.items}
              rowKey="code"
              pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
              scroll={{ x: 1100 }}
              size="small"
            />
          </Card>
        </>
      )}
    </div>
  );
}
