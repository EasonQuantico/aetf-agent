import { useState, useEffect, useMemo, useRef } from 'react';
import { Card, Row, Col, Select, Button, Space, Tabs, message, Progress, Alert } from 'antd';
import { DownloadOutlined, ReloadOutlined, SyncOutlined } from '@ant-design/icons';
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
  const [progress, setProgress] = useState(0);
  const [progressText, setProgressText] = useState('');
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  // 模拟进度条（因为实际无法获取后端进度）
  const startProgress = (text: string, duration: number) => {
    setProgress(0);
    setProgressText(text);
    let p = 0;
    const interval = duration / 20;
    timerRef.current = setInterval(() => {
      p += Math.random() * 8 + 2;
      if (p >= 90) p = 90; // 最多到90%，等实际完成再设100%
      setProgress(Math.min(p, 90));
    }, interval);
  };

  const stopProgress = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    setProgress(100);
    setTimeout(() => {
      setProgress(0);
      setProgressText('');
    }, 1000);
  };

  const fetchETF = async () => {
    setEtfLoading(true);
    startProgress('正在获取ETF数据池...', 5000);
    try {
      const res = await poolApi.getETFPool(etfCount);
      setEtfData(res.data.items);
      message.success(`ETF数据池加载完成: ${res.data.items.length}只`);
    } catch {
      message.error('获取 ETF 数据池失败');
    } finally {
      setEtfLoading(false);
      stopProgress();
    }
  };

  const fetchStock = async () => {
    setStockLoading(true);
    startProgress(`正在从${etfCount}只ETF中筛选个股（约需30-60秒）...`, 40000);
    try {
      const res = await poolApi.getStockPool(stockMinRepeat, etfCount);
      setStockData(res.data.items);
      message.success(`个股数据池加载完成: ${res.data.items.length}只`);
    } catch {
      message.error('获取个股数据池失败');
    } finally {
      setStockLoading(false);
      stopProgress();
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
    const hide = message.loading('正在导出...', 0);
    try {
      const res = type === 'etf' ? await poolApi.exportETFPool() : await poolApi.exportStockPool();
      hide();
      message.success(`导出成功: ${res.data.file_path}`);
    } catch {
      hide();
      message.error('导出失败');
    }
  };

  const handleForceRefresh = async () => {
    setRefreshing(true);
    let etfOk = false;
    let stockOk = false;
    try {
      // Step 1: Refresh ETF pool (fast)
      startProgress('步骤1/2: 正在刷新ETF数据池...', 5000);
      try {
        const etfRes = await poolApi.getETFPool(etfCount, true);
        setEtfData(etfRes.data.items);
        etfOk = true;
        message.info(`ETF数据池已更新: ${etfRes.data.items.length}只`);
      } catch {
        message.warning('ETF 数据池刷新失败');
      }
      stopProgress();

      // Step 2: Refresh stock pool (slow)
      startProgress(`步骤2/2: 正在从${etfCount}只ETF中筛选个股（约需30-60秒）...`, 45000);
      try {
        const stockRes = await poolApi.getStockPool(stockMinRepeat, etfCount, true);
        setStockData(stockRes.data.items);
        stockOk = true;
        message.info(`个股数据池已更新: ${stockRes.data.items.length}只`);
      } catch {
        message.warning('个股数据池刷新失败');
      }
      stopProgress();

      if (etfOk && stockOk) {
        message.success('数据刷新成功');
      } else if (etfOk || stockOk) {
        message.info('部分数据刷新成功');
      }
    } finally {
      setRefreshing(false);
      stopProgress();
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
            <Button icon={<ReloadOutlined />} onClick={fetchETF} loading={etfLoading}>刷新</Button>
            <Button icon={<SyncOutlined />} onClick={handleForceRefresh} loading={refreshing}
              type="primary">刷新数据</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('etf')}>导出 Excel</Button>
          </Space>
          {progress > 0 && (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
              message={
                <div>
                  <div style={{ marginBottom: 8 }}>{progressText}</div>
                  <Progress percent={Math.round(progress)} status="active" size="small" />
                </div>
              }
            />
          )}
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
            <Button icon={<ReloadOutlined />} onClick={fetchStock} loading={stockLoading}>刷新</Button>
            <Button icon={<SyncOutlined />} onClick={handleForceRefresh} loading={refreshing}
              type="primary">刷新数据</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('stock')}>导出 Excel</Button>
          </Space>
          {progress > 0 && (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
              message={
                <div>
                  <div style={{ marginBottom: 8 }}>{progressText}</div>
                  <Progress percent={Math.round(progress)} status="active" size="small" />
                </div>
              }
            />
          )}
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
