import { useState, useEffect, useMemo, useRef, useCallback } from 'react';
import { Card, Row, Col, Select, Button, Space, Tabs, message, Progress, Alert } from 'antd';
import { DownloadOutlined, ReloadOutlined, SyncOutlined } from '@ant-design/icons';
import { poolApi, type ETFPoolItem, type StockPoolItem, type PoolProgress } from '../services/api';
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
  const [stockLoaded, setStockLoaded] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [progress, setProgress] = useState<PoolProgress | null>(null);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    setProgress(null);
  }, []);

  // 轮询进度
  const startPollingIfRunning = useCallback(async () => {
    try {
      const res = await poolApi.getProgress();
      setProgress(res.data);
      if (!res.data?.is_running) return;
    } catch {
      return;
    }

    pollRef.current = setInterval(async () => {
      try {
        const res = await poolApi.getProgress();
        setProgress(res.data);
        if (!res.data?.is_running) {
          stopPolling();
        }
      } catch {
        // ignore polling errors
      }
    }, 1500);
  }, [stopPolling]);

  useEffect(() => {
    return () => stopPolling();
  }, [stopPolling]);

  const fetchETF = async () => {
    setEtfLoading(true);
    await startPollingIfRunning();
    try {
      const res = await poolApi.getETFPool(etfCount);
      setEtfData(res.data.items);
      message.success(`ETF数据池加载完成: ${res.data.items.length}只`);
    } catch {
      message.error('获取 ETF 数据池失败');
    } finally {
      setEtfLoading(false);
      stopPolling();
    }
  };

  const fetchStock = async () => {
    setStockLoading(true);
    setStockLoaded(true);
    await startPollingIfRunning();
    try {
      const res = await poolApi.getStockPool(stockMinRepeat, etfCount);
      setStockData(res.data.items);
      message.success(`个股数据池加载完成: ${res.data.items.length}只`);
    } catch {
      message.error('获取个股数据池失败');
    } finally {
      setStockLoading(false);
      stopPolling();
    }
  };

  useEffect(() => { fetchETF(); }, [etfCount]);
  useEffect(() => {
    if (activeTab === 'stock' && (!stockLoaded || stockData.length === 0)) {
      fetchStock();
    }
  }, [stockMinRepeat, activeTab]);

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
    await startPollingIfRunning();
    let etfOk = false;
    let stockOk = false;
    try {
      // Step 1: Refresh ETF pool
      try {
        try {
          const etfRes = await poolApi.getETFPool(etfCount, true);
          setEtfData(etfRes.data.items);
          etfOk = true;
          message.info(`ETF数据池已更新: ${etfRes.data.items.length}只`);
        } catch (e) {
          const fallback = await poolApi.getETFPool(etfCount, false);
          setEtfData(fallback.data.items);
          etfOk = true;
          message.warning('ETF 强制刷新失败，已使用缓存数据');
        }
      } catch {
        message.warning('ETF 数据池刷新失败');
      }

      // Step 2: Refresh stock pool
      try {
        try {
          const stockRes = await poolApi.getStockPool(stockMinRepeat, etfCount, true);
          setStockData(stockRes.data.items);
          stockOk = true;
          message.info(`个股数据池已更新: ${stockRes.data.items.length}只`);
        } catch (e) {
          const fallback = await poolApi.getStockPool(stockMinRepeat, etfCount, false);
          setStockData(fallback.data.items);
          stockOk = true;
          message.warning('个股强制刷新失败，已使用缓存数据');
        }
      } catch {
        message.warning('个股数据池刷新失败');
      }

      if (etfOk && stockOk) {
        message.success('数据刷新成功');
      } else if (etfOk || stockOk) {
        message.info('部分数据刷新成功');
      }
    } finally {
      setRefreshing(false);
      stopPolling();
    }
  };

  // 渲染进度条
  const renderProgress = () => {
    if (!progress || !progress.is_running || progress.total === 0) return null;
    const percent = Math.round((progress.current / progress.total) * 100);
    return (
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message={
          <div>
            <div style={{ marginBottom: 8, fontWeight: 500 }}>{progress.message}</div>
            <Progress
              percent={percent}
              status="active"
              size="small"
              format={() => `${progress.current}/${progress.total}`}
            />
          </div>
        }
      />
    );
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
          {renderProgress()}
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
      label: stockLoaded ? `个股数据池 (${stockData.length})` : '个股数据池',
      children: (
        <>
          {(!stockLoaded || stockData.length === 0) && (
            <Alert
              type="info"
              showIcon
              style={{ marginBottom: 16 }}
              message="切到个股 tab 后，系统会自动加载个股数据池"
              description="如果当前为空，可点击「刷新」或「刷新数据」获取最新结果。"
            />
          )}
          <Space style={{ marginBottom: 16 }}>
            <span>最低出现次数:</span>
            <Select value={stockMinRepeat} onChange={setStockMinRepeat} style={{ width: 120 }}
              options={[3, 5, 10, 20].map(n => ({ value: n, label: `≥ ${n} 次` }))} />
            <Button icon={<ReloadOutlined />} onClick={fetchStock} loading={stockLoading}>刷新</Button>
            <Button icon={<SyncOutlined />} onClick={handleForceRefresh} loading={refreshing}
              type="primary">刷新数据</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('stock')}>导出 Excel</Button>
          </Space>
          {renderProgress()}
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
      {/* 执行说明 */}
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="数据池使用说明"
        description={
          <div>
            <p><strong>操作步骤：</strong>选择ETF/个股标签 → 点击「刷新数据」获取最新行情 → 等待进度条完成 → 查看数据表格和图表。</p>
            <p><strong>数据说明：</strong>ETF数据池取涨幅前100只，个股数据池从ETF持仓中筛选出现≥3次的股票。</p>
            <p><strong>导出：</strong>点击「导出 Excel」可下载带颜色标记的Excel文件（红涨绿跌，科创板蓝色/港股橙色/美股棕色）。</p>
          </div>
        }
      />
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
    </div>
  );
}
