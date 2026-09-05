import { useCallback, useEffect, useRef, useState } from 'react';
import {
  Alert, Button, Card, Col, Descriptions, Row, Space, Switch, Table, Tag, Tooltip, Typography,
} from 'antd';
import {
  ApiOutlined, CheckCircleOutlined, ExclamationCircleOutlined,
  ReloadOutlined, StopOutlined, WarningOutlined,
} from '@ant-design/icons';
import { dataHealthApi, ApiProbeResponse, ApiProbeSource } from '../services/api';

const { Text } = Typography;

// 状态 → 展示映射
const STATUS_META: Record<string, { color: string; icon: JSX.Element; label: string }> = {
  ok: { color: 'success', icon: <CheckCircleOutlined />, label: '正常' },
  degraded: { color: 'warning', icon: <WarningOutlined />, label: '降级' },
  down: { color: 'error', icon: <StopOutlined />, label: '异常' },
  not_configured: { color: 'default', icon: <ExclamationCircleOutlined />, label: '未配置' },
  passive_only: { color: 'processing', icon: <ApiOutlined />, label: '被动统计' },
  unknown: { color: 'default', icon: <ExclamationCircleOutlined />, label: '未知' },
};

function StatusTag({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? STATUS_META.unknown;
  return (
    <Tag color={meta.color} icon={meta.icon} style={{ marginInlineEnd: 0 }}>
      {meta.label}
    </Tag>
  );
}

export default function ApiMonitor() {
  const [data, setData] = useState<ApiProbeResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [errText, setErrText] = useState<string | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const load = useCallback(async (force = false) => {
    setLoading(true);
    setErrText(null);
    try {
      const res = await dataHealthApi.probe(force);
      setData(res.data);
    } catch (e: any) {
      setErrText(e?.response?.data?.detail || e?.message || '探测请求失败');
    } finally {
      setLoading(false);
    }
  }, []);

  // 首次加载(用缓存, 秒出)
  useEffect(() => { load(false); }, [load]);

  // 自动刷新(强制探测)
  useEffect(() => {
    if (timerRef.current) clearInterval(timerRef.current);
    if (autoRefresh) {
      timerRef.current = setInterval(() => load(true), 30_000);
      load(true);
    }
    return () => { if (timerRef.current) clearInterval(timerRef.current); };
  }, [autoRefresh, load]);

  const summary = data?.summary;
  const checkedAt = data ? new Date(data.checked_at).toLocaleTimeString() : '-';

  const columns = [
    {
      title: '数据源',
      dataIndex: 'name',
      width: 170,
      render: (_: string, r: ApiProbeSource) => (
        <div>
          <div style={{ fontWeight: 600 }}>{r.name}</div>
          <Text type="secondary" style={{ fontSize: 12 }}>{r.purpose}</Text>
        </div>
      ),
    },
    {
      title: '状态',
      dataIndex: 'status',
      width: 100,
      render: (s: string) => <StatusTag status={s} />,
    },
    {
      title: '延迟',
      dataIndex: 'latency_ms',
      width: 90,
      align: 'right' as const,
      render: (v: number | null) =>
        v == null ? '-' : <Text code={v > 2500}>{v.toFixed(0)} ms</Text>,
      sorter: (a: ApiProbeSource, b: ApiProbeSource) =>
        (a.latency_ms ?? 1e9) - (b.latency_ms ?? 1e9),
    },
    {
      title: '被动成功率',
      key: 'passive',
      width: 150,
      render: (_: unknown, r: ApiProbeSource) => {
        const p = r.passive;
        if (!p || p.total_requests === 0) return <Text type="secondary">暂无调用</Text>;
        const color = p.success_rate == null ? 'default'
          : p.success_rate >= 90 ? 'success' : p.success_rate >= 50 ? 'warning' : 'error';
        return (
          <Tooltip title={`共 ${p.total_requests} 次, 失败 ${p.failure_count} 次, 平均 ${p.avg_response_ms ?? '-'} ms`}>
            <Tag color={color} style={{ marginInlineEnd: 0 }}>
              {p.success_rate ?? '-'}% ({p.total_requests})
            </Tag>
          </Tooltip>
        );
      },
      sorter: (a: ApiProbeSource, b: ApiProbeSource) =>
        (a.passive?.total_requests ?? 0) - (b.passive?.total_requests ?? 0),
    },
    {
      title: '认证方式',
      dataIndex: 'auth',
      width: 200,
      render: (v: string) => <Text style={{ fontSize: 12 }}>{v || '无需凭证'}</Text>,
    },
    {
      title: '使用限制',
      dataIndex: 'limits',
      render: (v: string, r: ApiProbeSource) => v ? (
        <Tooltip title={<div style={{ maxWidth: 380 }}><p>{v}</p><p style={{ color: '#94a3b8' }}>{r.detail}</p></div>}>
          <div style={{ maxWidth: 320, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap', fontSize: 12 }}>
            {v}
          </div>
        </Tooltip>
      ) : <Text type="secondary">-</Text>,
    },
    {
      title: '最近错误',
      dataIndex: 'error',
      width: 180,
      render: (v: string | null) => v ? (
        <Tooltip title={v}>
          <Text type="danger" style={{ fontSize: 12 }}>{v}</Text>
        </Tooltip>
      ) : <Text type="secondary">-</Text>,
    },
  ];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
      <Card
        title={<Space><ApiOutlined />API 数据源监控</Space>}
        extra={
          <Space>
            <Text type="secondary" style={{ fontSize: 12 }}>
              {data ? `更新于 ${checkedAt}${data.cached ? ' (缓存)' : ''}` : ''}
            </Text>
            <Switch
              checkedChildren="自动刷新"
              unCheckedChildren="自动刷新"
              checked={autoRefresh}
              onChange={setAutoRefresh}
            />
            <Button
              type="primary" icon={<ReloadOutlined />}
              loading={loading} onClick={() => load(true)}
            >
              立即探测
            </Button>
          </Space>
        }
      >
        <Row gutter={16}>
          <Col span={4}><Card size="small"><Statistic2 title="数据源" value={summary?.total} /></Card></Col>
          <Col span={4}><Card size="small"><Statistic2 title="正常" value={summary?.ok} color="#52c41a" /></Card></Col>
          <Col span={4}><Card size="small"><Statistic2 title="降级" value={summary?.degraded} color="#faad14" /></Card></Col>
          <Col span={4}><Card size="small"><Statistic2 title="异常" value={summary?.down} color="#ff4d4f" /></Card></Col>
          <Col span={4}><Card size="small"><Statistic2 title="未配置" value={summary?.not_configured} color="#94a3b8" /></Card></Col>
          <Col span={4}><Card size="small"><Statistic2 title="探测耗时" value={summary?.probe_elapsed_s} suffix="s" /></Card></Col>
        </Row>
      </Card>

      {errText && (
        <Alert type="error" showIcon message="探测失败" description={errText} />
      )}

      <Card title="数据源状态明细" styles={{ body: { paddingTop: 8 } }}>
        <Table<ApiProbeSource>
          rowKey="key"
          size="middle"
          loading={loading && !data}
          dataSource={data?.sources ?? []}
          columns={columns}
          pagination={false}
        />
      </Card>

      <Card title="项目侧节流配置" size="small">
        <Descriptions
          column={2}
          size="small"
          items={Object.entries(data?.project_throttle ?? {}).map(([k, v]) => ({
            key: k, label: THROTTLE_LABELS[k] ?? k, children: v,
          }))}
        />
      </Card>
    </div>
  );
}

const THROTTLE_LABELS: Record<string, string> = {
  pool_rate_limit: '数据池限流',
  prefetch_backoff: '预取退避',
  quick_fail: '快速失败护栏',
  stock_quotes: '行情补齐护栏',
};

// 轻量统计块(避免引入 Statistic 的额外间距问题)
function Statistic2({ title, value, color, suffix }: {
  title: string; value?: number; color?: string; suffix?: string;
}) {
  return (
    <div>
      <Text type="secondary" style={{ fontSize: 12 }}>{title}</Text>
      <div style={{ fontSize: 26, fontWeight: 700, color: color ?? undefined, lineHeight: 1.3 }}>
        {value ?? '-'}{suffix ? <span style={{ fontSize: 13, marginLeft: 2 }}>{suffix}</span> : null}
      </div>
    </div>
  );
}
