import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Spin, Statistic, message } from 'antd';
import ReactECharts from 'echarts-for-react';
import { scoringApi, type ScoringResult, type IndustryData } from '../services/api';

export default function Scoring() {
  const [poolType, setPoolType] = useState<'etf' | 'stock'>('etf');
  const [loading, setLoading] = useState(false);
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
    } catch {
      hide();
      message.error('获取评分数据失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchData(); }, [poolType]);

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

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      <Card style={{ marginBottom: 16 }}>
        <Select value={poolType} onChange={setPoolType} style={{ width: 200 }}>
          <Select.Option value="etf">ETF 数据池</Select.Option>
          <Select.Option value="stock">个股数据池</Select.Option>
        </Select>
      </Card>

      {poolData && (
        <>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col span={6}><Card><Statistic title="总数" value={poolData.total} /></Card></Col>
            <Col span={6}><Card><Statistic title="行业数" value={Object.keys(poolData.industry_distribution).length} /></Card></Col>
            <Col span={6}><Card><Statistic title="上涨行业" value={Object.values(poolData.industry_avg_change).filter(v => v > 0).length} valueStyle={{ color: '#C62828' }} /></Card></Col>
            <Col span={6}><Card><Statistic title="下跌行业" value={Object.values(poolData.industry_avg_change).filter(v => v < 0).length} valueStyle={{ color: '#2E7D32' }} /></Card></Col>
          </Row>

          <Row gutter={16}>
            <Col xs={24} md={12}>
              <Card title="行业分布"><ReactECharts option={industryPieOption} style={{ height: 300 }} /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card title="行业平均涨跌幅"><ReactECharts option={industryBarOption} style={{ height: 300 }} /></Card>
            </Col>
          </Row>
        </>
      )}
    </div>
  );
}
