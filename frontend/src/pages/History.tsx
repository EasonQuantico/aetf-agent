import { useState, useEffect } from 'react';
import { Card, Table, Tabs, Button, Popconfirm, message, Empty, Alert } from 'antd';
import { DeleteOutlined, ReloadOutlined } from '@ant-design/icons';
import { historyApi, type HistoryRecord } from '../services/api';

const modules = [
  { key: 'stock_analysis', label: '个股分析' },
  { key: 'etf_pool', label: 'ETF数据池' },
  { key: 'stock_pool', label: '个股数据池' },
  { key: 'hot_stocks', label: '热门选股' },
  { key: 'backtest', label: '回测报告' },
];

export default function History() {
  const [activeModule, setActiveModule] = useState('stock_analysis');
  const [records, setRecords] = useState<HistoryRecord[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchRecords = async () => {
    setLoading(true);
    try {
      const res = await historyApi.list(activeModule);
      setRecords(res.data.records);
    } catch {
      message.error('获取历史记录失败');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchRecords(); }, [activeModule]);

  const handleDelete = async (filename: string) => {
    try {
      await historyApi.delete(activeModule, filename);
      message.success('已删除');
      fetchRecords();
    } catch {
      message.error('删除失败');
    }
  };

  const columns = [
    { title: '文件名', dataIndex: 'filename', key: 'filename' },
    { title: '标签', dataIndex: 'label', key: 'label', render: (v: string) => v || '--' },
    { title: '保存时间', dataIndex: 'saved_at', key: 'saved_at' },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: HistoryRecord) => (
        <Popconfirm title="确定删除？" onConfirm={() => handleDelete(record.filename)}>
          <Button icon={<DeleteOutlined />} size="small" danger />
        </Popconfirm>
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
        message="历史记录使用说明"
        description={
          <div>
            <p><strong>功能：</strong>查看和管理历史数据记录，包括个股分析报告、每日数据池快照、回测结果等。</p>
            <p><strong>操作：</strong>选择模块标签查看对应记录 → 点击「刷新」更新列表 → 点击删除按钮移除记录。</p>
            <p><strong>自动保存：</strong>每日数据池刷新后自动保存，个股分析完成后可手动保存。</p>
          </div>
        }
      />
      <Card>
        <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between' }}>
          <Tabs
            activeKey={activeModule}
            onChange={setActiveModule}
            items={modules.map(m => ({ key: m.key, label: m.label }))}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRecords}>刷新</Button>
        </div>
        <Table
          columns={columns}
          dataSource={records}
          rowKey="filename"
          loading={loading}
          locale={{ emptyText: <Empty description="暂无历史记录" /> }}
        />
      </Card>
    </div>
  );
}
