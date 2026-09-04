import { useState, useEffect } from 'react';
import { Card, Table, Tabs, Button, Popconfirm, message, Empty, Alert, Tag, Space } from 'antd';
import { DeleteOutlined, ReloadOutlined, CloudOutlined, SaveOutlined } from '@ant-design/icons';
import { historyApi, type HistoryRecord } from '../services/api';

const modules = [
  { key: 'etf_pool', label: 'ETF数据池', autoSave: true },
  { key: 'stock_pool', label: '个股数据池', autoSave: true },
  { key: 'stock_analysis', label: '个股分析', autoSave: false },
  { key: 'score_table', label: '评分汇总', autoSave: false },
  { key: 'backtest', label: '回测报告', autoSave: false },
];

export default function History() {
  const [activeModule, setActiveModule] = useState('etf_pool');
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

  const currentModule = modules.find(m => m.key === activeModule);
  const isAutoSave = currentModule?.autoSave ?? false;

  const columns = [
    { title: '文件名', dataIndex: 'filename', key: 'filename' },
    { title: '标签', dataIndex: 'label', key: 'label', render: (v: string) => v || '--' },
    { title: '保存时间', dataIndex: 'saved_at', key: 'saved_at' },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: HistoryRecord) => (
        <Space>
          <Popconfirm title="确定删除？" onConfirm={() => handleDelete(record.filename)}>
            <Button icon={<DeleteOutlined />} size="small" danger />
          </Popconfirm>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Alert
        type="info"
        showIcon
        style={{ marginBottom: 16 }}
        message="历史记录使用说明"
        description={
          <div>
            <p><strong>数据池（ETF/个股）：</strong>每日收盘后自动更新，保存最近A股交易日数据。</p>
            <p><strong>其他模块（个股分析/评分汇总/回测报告）：</strong>在对应功能页面查询后，点击「保存」按钮手动保存结果。可自由保存或删除。</p>
            <p><strong>操作：</strong>选择模块标签查看记录 → 点击「刷新」更新列表 → 点击删除按钮移除记录。</p>
          </div>
        }
      />
      <Card>
        <div style={{ marginBottom: 16, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Tabs
            activeKey={activeModule}
            onChange={setActiveModule}
            items={modules.map(m => ({
              key: m.key,
              label: (
                <Space>
                  {m.label}
                  {m.autoSave && <Tag color="green" style={{ marginLeft: 4 }}>自动</Tag>}
                </Space>
              ),
            }))}
          />
          <Button icon={<ReloadOutlined />} onClick={fetchRecords}>刷新</Button>
        </div>
        {isAutoSave && (
          <Alert
            type="success"
            showIcon
            icon={<CloudOutlined />}
            message="该数据池每日收盘后自动更新"
            description="系统会在每个交易日收盘后自动获取最新数据并保存，无需手动操作。"
            style={{ marginBottom: 16 }}
            closable
          />
        )}
        {!isAutoSave && (
          <Alert
            type="warning"
            showIcon
            icon={<SaveOutlined />}
            message="手动保存模式"
            description="请在对应功能页面（个股分析/评分汇总/回测报告）查询数据后，点击页面上的「保存到历史」按钮保存结果。"
            style={{ marginBottom: 16 }}
            closable
          />
        )}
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
