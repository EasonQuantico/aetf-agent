import { Table, Tag } from 'antd';
import type { ColumnsType } from 'antd/es/table';
import type { ETFPoolItem, StockPoolItem } from '../services/api';

interface PoolTableProps {
  data: (ETFPoolItem | StockPoolItem)[];
  type: 'etf' | 'stock';
  loading: boolean;
}

const changeColor = (pct: number): string => {
  if (pct >= 10) return '#C62828';
  if (pct >= 5) return '#E53935';
  if (pct >= 3) return '#EF5350';
  if (pct > 0) return '#EF9A9A';
  if (pct === 0) return '#ffffff';
  if (pct > -3) return '#A5D6A7';
  if (pct > -5) return '#66BB6A';
  if (pct > -10) return '#43A047';
  return '#2E7D32';
};

const marketColor = (market: string): string => {
  if (market.includes('科创')) return '#D6E4FF';
  if (market.includes('港')) return '#FFE0B2';
  if (market.includes('美')) return '#D7CCC8';
  return '#E0E0E0';
};

export default function PoolTable({ data, type, loading }: PoolTableProps) {
  const baseColumns: ColumnsType<any> = [
    { title: '代码', dataIndex: 'code', key: 'code', width: 100 },
    { title: '名称', dataIndex: 'name', key: 'name', width: 120 },
    {
      title: '收盘价',
      dataIndex: 'close',
      key: 'close',
      width: 100,
      render: (v: number) => v?.toFixed(2),
    },
    {
      title: '涨跌幅',
      dataIndex: 'change_pct',
      key: 'change_pct',
      width: 100,
      render: (v: number) => (
        <span style={{ color: changeColor(v), fontWeight: 600 }}>
          {v > 0 ? '+' : ''}{v?.toFixed(2)}%
        </span>
      ),
      sorter: (a: any, b: any) => a.change_pct - b.change_pct,
    },
    {
      title: '成交额',
      dataIndex: 'volume_amount',
      key: 'volume_amount',
      width: 120,
      render: (v: number) => {
        if (v === null || v === undefined) return '--';
        if (v >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
        if (v >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
        return Number(v).toFixed(0);
      },
    },
    {
      title: '换手率',
      dataIndex: 'turnover_rate',
      key: 'turnover_rate',
      width: 100,
      render: (v: number) => (v === null || v === undefined ? '--' : `${Number(v).toFixed(2)}%`),
    },
    { title: '行业', dataIndex: 'industry', key: 'industry', width: 120 },
    {
      title: '市场',
      dataIndex: 'market',
      key: 'market',
      width: 100,
      render: (v: string) => (
        <Tag color={marketColor(v)}>{v}</Tag>
      ),
    },
  ];

  const etfColumn = {
    title: 'T+0',
    dataIndex: 'is_t0',
    key: 'is_t0',
    width: 80,
    render: (v: boolean) => v ? <Tag color="blue">T+0</Tag> : null,
  };

  const stockColumn = {
    title: '出现次数',
    dataIndex: 'repeat_count',
    key: 'repeat_count',
    width: 100,
    sorter: (a: any, b: any) => a.repeat_count - b.repeat_count,
  };

  const columns = type === 'etf'
    ? [...baseColumns, etfColumn]
    : [...baseColumns, stockColumn];

  return (
    <Table
      columns={columns}
      dataSource={data}
      rowKey="code"
      loading={loading}
      pagination={{ pageSize: 20, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
      scroll={{ x: 1000 }}
      size="middle"
    />
  );
}
