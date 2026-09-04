import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Button, Space, Table, Tag, InputNumber, Spin, message, Statistic, Empty } from 'antd';
import { SearchOutlined, ReloadOutlined } from '@ant-design/icons';
import { etfScanApi, type ETFScanItem, type ETFIndustries } from '../services/api';
import IndustryPie from '../components/IndustryPie';

export default function Scan() {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<ETFScanItem[]>([]);
  const [industries, setIndustries] = useState<ETFIndustries | null>(null);
  const [selectedIndustry, setSelectedIndustry] = useState<string | undefined>();
  const [selectedSubIndustry, setSelectedSubIndustry] = useState<string | undefined>();
  const [maxMarketCap, setMaxMarketCap] = useState<number | undefined>();
  const [topN, setTopN] = useState<number>(10);
  const [sortBy, setSortBy] = useState<string>('change_pct');
  const [sortOrder, setSortOrder] = useState<string>('desc');

  // 获取行业分类
  useEffect(() => {
    const fetchIndustries = async () => {
      try {
        const res = await etfScanApi.getIndustries();
        setIndustries(res.data);
      } catch (error) {
        console.error('获取行业分类失败:', error);
      }
    };
    fetchIndustries();
  }, []);

  // 获取筛选数据
  const fetchData = async () => {
    setLoading(true);
    try {
      const params: any = {
        top_n: topN,
        sort_by: sortBy,
        sort_order: sortOrder,
      };
      if (selectedIndustry) params.industry = selectedIndustry;
      if (selectedSubIndustry) params.sub_industry = selectedSubIndustry;
      if (maxMarketCap) params.max_market_cap = maxMarketCap;

      const res = await etfScanApi.scan(params);
      setData(res.data.data);
      message.success(`筛选完成，共 ${res.data.total} 只ETF`);
    } catch (error) {
      console.error('ETF筛选失败:', error);
      message.error('ETF筛选失败，请稍后重试');
    } finally {
      setLoading(false);
    }
  };

  // 行业分布统计
  const industryDistribution = useMemo(() => {
    const counts: Record<string, number> = {};
    data.forEach(item => {
      const ind = item.industry || '其他';
      counts[ind] = (counts[ind] || 0) + 1;
    });
    return counts;
  }, [data]);

  // 当前行业对应的细分赛道
  const subIndustries = useMemo(() => {
    if (!industries || !selectedIndustry) return [];
    return industries.categories[selectedIndustry] || [];
  }, [industries, selectedIndustry]);

  // 表格列定义
  const columns = [
    {
      title: '代码',
      dataIndex: 'code',
      key: 'code',
      width: 100,
      render: (code: string) => <span style={{ fontFamily: 'monospace' }}>{code}</span>,
    },
    {
      title: '名称',
      dataIndex: 'name',
      key: 'name',
      width: 150,
    },
    {
      title: '行业',
      dataIndex: 'industry',
      key: 'industry',
      width: 100,
      render: (industry: string) => <Tag color="blue">{industry}</Tag>,
    },
    {
      title: '细分赛道',
      dataIndex: 'sub_industry',
      key: 'sub_industry',
      width: 120,
      render: (sub: string) => <Tag color="cyan">{sub}</Tag>,
    },
    {
      title: '最新价',
      dataIndex: 'current_price',
      key: 'current_price',
      width: 100,
      render: (price: number) => price?.toFixed(2) || '-',
    },
    {
      title: '涨跌幅',
      dataIndex: 'change_pct',
      key: 'change_pct',
      width: 100,
      sorter: (a: ETFScanItem, b: ETFScanItem) => a.change_pct - b.change_pct,
      render: (pct: number) => {
        if (pct === null || pct === undefined) return '-';
        const color = pct >= 0 ? '#cf1322' : '#3f8600';
        return <span style={{ color, fontWeight: 'bold' }}>{pct >= 0 ? '+' : ''}{pct.toFixed(2)}%</span>;
      },
    },
    {
      title: '成交额',
      dataIndex: 'volume_amount',
      key: 'volume_amount',
      width: 120,
      render: (amount: number) => {
        if (!amount) return '-';
        if (amount >= 1e8) return `${(amount / 1e8).toFixed(2)}亿`;
        if (amount >= 1e4) return `${(amount / 1e4).toFixed(2)}万`;
        return amount.toFixed(0);
      },
    },
    {
      title: '换手率',
      dataIndex: 'turnover_rate',
      key: 'turnover_rate',
      width: 100,
      render: (rate: number) => rate ? `${rate.toFixed(2)}%` : '-',
    },
    {
      title: '市值(亿)',
      dataIndex: 'market_cap',
      key: 'market_cap',
      width: 100,
      render: (cap: number | null) => cap ? cap.toFixed(2) : '-',
    },
    {
      title: 'PE(TTM)',
      dataIndex: 'pe_ttm',
      key: 'pe_ttm',
      width: 100,
      render: (pe: number | null) => pe ? pe.toFixed(2) : '-',
    },
    {
      title: 'PB',
      dataIndex: 'pb',
      key: 'pb',
      width: 80,
      render: (pb: number | null) => pb ? pb.toFixed(2) : '-',
    },
    {
      title: '市场',
      dataIndex: 'market',
      key: 'market',
      width: 80,
      render: (market: string) => {
        const colorMap: Record<string, string> = {
          'A股': 'green',
          '港股': 'orange',
          '美股': 'blue',
          '科创板': 'purple',
        };
        return <Tag color={colorMap[market] || 'default'}>{market}</Tag>;
      },
    },
    {
      title: 'T+0',
      dataIndex: 'is_t0',
      key: 'is_t0',
      width: 60,
      render: (isT0: boolean) => isT0 ? <Tag color="red">T+0</Tag> : null,
    },
  ];

  return (
    <div style={{ padding: '24px' }}>
      <Card title="ETF 筛选" style={{ marginBottom: 16 }}>
        <Row gutter={[16, 16]}>
          <Col span={6}>
            <div style={{ marginBottom: 8 }}>一级行业</div>
            <Select
              style={{ width: '100%' }}
              placeholder="选择行业"
              allowClear
              value={selectedIndustry}
              onChange={(value) => {
                setSelectedIndustry(value);
                setSelectedSubIndustry(undefined);
              }}
            >
              {industries?.industries.map(ind => (
                <Select.Option key={ind} value={ind}>{ind}</Select.Option>
              ))}
            </Select>
          </Col>
          <Col span={6}>
            <div style={{ marginBottom: 8 }}>二级赛道</div>
            <Select
              style={{ width: '100%' }}
              placeholder="选择赛道"
              allowClear
              value={selectedSubIndustry}
              onChange={setSelectedSubIndustry}
              disabled={!selectedIndustry}
            >
              {subIndustries.map(sub => (
                <Select.Option key={sub} value={sub}>{sub}</Select.Option>
              ))}
            </Select>
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>最大市值(亿)</div>
            <InputNumber
              style={{ width: '100%' }}
              placeholder="不限"
              min={0}
              value={maxMarketCap ?? null}
              onChange={(v) => setMaxMarketCap(v ?? undefined)}
            />
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>每赛道前N只</div>
            <InputNumber
              style={{ width: '100%' }}
              min={1}
              max={50}
              value={topN}
              onChange={(value) => setTopN(value || 10)}
            />
          </Col>
          <Col span={4}>
            <div style={{ marginBottom: 8 }}>排序方式</div>
            <Select
              style={{ width: '100%' }}
              value={sortBy}
              onChange={setSortBy}
            >
              <Select.Option value="change_pct">涨跌幅</Select.Option>
              <Select.Option value="volume_amount">成交额</Select.Option>
              <Select.Option value="turnover_rate">换手率</Select.Option>
              <Select.Option value="market_cap">市值</Select.Option>
            </Select>
          </Col>
        </Row>
        <Row style={{ marginTop: 16 }}>
          <Col span={24}>
            <Space>
              <Button
                type="primary"
                icon={<SearchOutlined />}
                onClick={fetchData}
                loading={loading}
              >
                筛选
              </Button>
              <Button
                icon={<ReloadOutlined />}
                onClick={() => {
                  setSelectedIndustry(undefined);
                  setSelectedSubIndustry(undefined);
                  setMaxMarketCap(undefined);
                  setTopN(10);
                  setSortBy('change_pct');
                  setSortOrder('desc');
                }}
              >
                重置
              </Button>
            </Space>
          </Col>
        </Row>
      </Card>

      {data.length > 0 && (
        <Row gutter={16} style={{ marginBottom: 16 }}>
          <Col span={8}>
            <Card>
              <Statistic title="筛选结果" value={data.length} suffix="只" />
            </Card>
          </Col>
          <Col span={8}>
            <Card>
              <Statistic
                title="平均涨跌幅"
                value={data.reduce((sum, item) => sum + (item.change_pct || 0), 0) / data.length}
                precision={2}
                suffix="%"
                valueStyle={{ color: data.reduce((sum, item) => sum + (item.change_pct || 0), 0) >= 0 ? '#cf1322' : '#3f8600' }}
              />
            </Card>
          </Col>
          <Col span={8}>
            <Card>
              <Statistic
                title="T+0 ETF"
                value={data.filter(item => item.is_t0).length}
                suffix="只"
              />
            </Card>
          </Col>
        </Row>
      )}

      <Row gutter={16}>
        <Col span={16}>
          <Card title="筛选结果">
            <Spin spinning={loading}>
              {data.length > 0 ? (
                <Table
                  dataSource={data}
                  columns={columns}
                  rowKey="code"
                  scroll={{ x: 1300 }}
                  pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (total) => `共 ${total} 条` }}
                  size="small"
                />
              ) : (
                <Empty description="请选择筛选条件后点击筛选" />
              )}
            </Spin>
          </Card>
        </Col>
        <Col span={8}>
          <Card title="行业分布">
            {data.length > 0 ? (
              <IndustryPie data={industryDistribution} />
            ) : (
              <Empty description="暂无数据" />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}