import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Button, Space, Tabs, message } from 'antd';
import { DownloadOutlined, ReloadOutlined } from '@ant-design/icons';
import { poolApi, type ETFPoolItem, type StockPoolItem } from '../services/api';
import PoolTable from '../components/PoolTable';
import IndustryPie from '../components/IndustryPie';
import ChangeHist from '../components/ChangeHist';

export default function Pool() {
  const [etfData, setEtfData] = useState<ETFPoolItem[]>([]);
  const [stockData, setStockData] = useState<StockPoolItem[]>([]);
  const [etfLoading, setEtfLoading] = useState(false);
  const [stockLoading, setStockLoading] = useState(false);
  const [etfCount, setEtfCount] = useState(100);
  const [stockMinRepeat, setStockMinRepeat] = useState(3);
  const [activeTab, setActiveTab] = useState('etf');
  const [refreshing, setRefreshing] = useState(false);

  const fetchETF = async () => {
    setEtfLoading(true);
    try {
      const res = await poolApi.getETFPool(etfCount);
      setEtfData(res.data.items);
    } catch {
      message.error('获取 ETF 数据池失败');
    } finally {
      setEtfLoading(false);
    }
  };

  const fetchStock = async () => {
    setStockLoading(true);
    try {
      const res = await poolApi.getStockPool(stockMinRepeat, etfCount);
      setStockData(res.data.items);
    } catch {
      message.error('获取个股数据池失败');
    } finally {
      setStockLoading(false);
    }
  };

  useEffect(() => { fetchETF(); }, [etfCount]);
  useEffect(() => { fetchStock(); }, [stockMinRepeat]);

  const etfIndustry = useMemo(() => {
    const counts: Record<string, number> = {};
    etfData.forEach(item => {
      counts[item.industry || '未知'] = (counts[item.industry || '未知'] || 0) + 1;
    });
    return counts;
  }, [etfData]);

  const stockIndustry = useMemo(() => {
    const counts: Record<string, number> = {};
    stockData.forEach(item => {
      counts[item.industry || '未知'] = (counts[item.industry || '未知'] || 0) + 1;
    });
    return counts;
  }, [stockData]);

  const etfChanges = useMemo(() => etfData.map(d => d.change_pct), [etfData]);
  const stockChanges = useMemo(() => stockData.map(d => d.change_pct), [stockData]);

  const handleExport = async (type: 'etf' | 'stock') => {
    try {
      const res = type === 'etf' ? await poolApi.exportETFPool() : await poolApi.exportStockPool();
      message.success(`导出成功: ${res.data.file_path}`);
    } catch {
      message.error('导出失败');
    }
  };

  const handleForceRefresh = async () => {
    setRefreshing(true);
    let etfOk = false;
    let stockOk = false;
    try {
      // Refresh ETF pool first (fast)
      try {
        const etfRes = await poolApi.getETFPool(etfCount, true);
        setEtfData(etfRes.data.items);
        etfOk = true;
      } catch {
        message.warning('ETF 数据池刷新失败');
      }
      // Then refresh stock pool (slow, may timeout)
      try {
        const stockRes = await poolApi.getStockPool(stockMinRepeat, etfCount, true);
        setStockData(stockRes.data.items);
        stockOk = true;
      } catch {
        message.warning('个股数据池刷新失败（可能超时）');
      }
      if (etfOk && stockOk) {
        message.success('数据刷新成功');
      } else if (etfOk || stockOk) {
        message.info('部分数据刷新成功');
      }
    } finally {
      setRefreshing(false);
    }
  };

  const tabItems = [
    {
      key: 'etf',
      label: `ETF 数据池 (${etfData.length})`,
      children: (
        <>
          <Space style={{ marginBottom: 16 }}>
            <span>显示数量:</span>
            <Select value={etfCount} onChange={setEtfCount} style={{ width: 120 }}
              options={[10, 20, 50, 100].map(n => ({ value: n, label: `前 ${n}` }))} />
            <Button icon={<ReloadOutlined />} onClick={fetchETF}>刷新</Button>
            <Button icon={<ReloadOutlined />} onClick={handleForceRefresh} loading={refreshing}>刷新数据</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('etf')}>导出 Excel</Button>
          </Space>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} md={12}>
              <Card><IndustryPie data={etfIndustry} title="ETF 行业分布" /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card><ChangeHist data={etfChanges} title="ETF 涨跌幅分布" /></Card>
            </Col>
          </Row>
          <Card>
            <PoolTable data={etfData} type="etf" loading={etfLoading} />
          </Card>
        </>
      ),
    },
    {
      key: 'stock',
      label: `个股数据池 (${stockData.length})`,
      children: (
        <>
          <Space style={{ marginBottom: 16 }}>
            <span>最低出现次数:</span>
            <Select value={stockMinRepeat} onChange={setStockMinRepeat} style={{ width: 120 }}
              options={[3, 5, 10, 20].map(n => ({ value: n, label: `≥ ${n} 次` }))} />
            <Button icon={<ReloadOutlined />} onClick={fetchStock}>刷新</Button>
            <Button icon={<ReloadOutlined />} onClick={handleForceRefresh} loading={refreshing}>刷新数据</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('stock')}>导出 Excel</Button>
          </Space>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} md={12}>
              <Card><IndustryPie data={stockIndustry} title="个股行业分布" /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card><ChangeHist data={stockChanges} title="个股涨跌幅分布" /></Card>
            </Col>
          </Row>
          <Card>
            <PoolTable data={stockData} type="stock" loading={stockLoading} />
          </Card>
        </>
      ),
    },
  ];

  return (
    <div>
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
    </div>
  );
}
