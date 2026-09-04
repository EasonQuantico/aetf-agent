import { useEffect, useState } from 'react';
import {
  Card,
  Select,
  Input,
  Button,
  Space,
  Alert,
  Tag,
  Table,
  Descriptions,
  Typography,
  Row,
  Col,
  Spin,
  Divider,
  App as AntApp,
} from 'antd';
import {
  ApiOutlined,
  SafetyCertificateOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  ExclamationCircleOutlined,
  DeleteOutlined,
} from '@ant-design/icons';
import { llmApi, type LLMProviderInfo, type ConnectionCheckResult, type LLMStatusResponse } from '../services/api';

const { Paragraph, Text } = Typography;

const STATUS_META: Record<string, { color: string; label: string; icon: JSX.Element }> = {
  ok: { color: 'success', label: '连接正常', icon: <CheckCircleOutlined /> },
  auth_failed: { color: 'error', label: '凭证无效', icon: <CloseCircleOutlined /> },
  unreachable: { color: 'error', label: '服务不可达', icon: <CloseCircleOutlined /> },
  timeout: { color: 'warning', label: '连接超时', icon: <ExclamationCircleOutlined /> },
  missing_key: { color: 'warning', label: '未配置凭证', icon: <ExclamationCircleOutlined /> },
  error: { color: 'error', label: '检查失败', icon: <CloseCircleOutlined /> },
};

const SOURCE_LABEL: Record<string, string> = {
  runtime: '运行时输入',
  env: '环境变量',
  env_file: '.env 文件',
  none: '未配置',
};

export default function Settings() {
  const { message } = AntApp.useApp();

  const [providers, setProviders] = useState<LLMProviderInfo[]>([]);
  const [status, setStatus] = useState<LLMStatusResponse | null>(null);
  const [currentProvider, setCurrentProvider] = useState<string>('mimo');

  const [provider, setProvider] = useState<string>('mimo');
  const [apiKey, setApiKey] = useState<string>('');
  const [apiBase, setApiBase] = useState<string>('');
  const [model, setModel] = useState<string>('');

  const [loading, setLoading] = useState(false);
  const [checking, setChecking] = useState(false);
  const [saving, setSaving] = useState(false);
  const [result, setResult] = useState<ConnectionCheckResult | null>(null);

  // ------------------------------------------------------------------
  // 数据加载
  // ------------------------------------------------------------------

  /** 加载服务商清单与凭证状态
   *  @param resetSelection 是否用当前默认服务商覆盖用户已选（仅首次加载时为 true,
   *                        避免保存凭证后把用户正在操作的服务商重置掉）
   */
  const loadMeta = async (resetSelection = false) => {
    try {
      setLoading(true);
      const [provRes, statusRes] = await Promise.all([
        llmApi.getProviders(),
        llmApi.getStatus(),
      ]);
      setProviders(provRes.data.providers);
      setStatus(statusRes.data);
      setCurrentProvider(statusRes.data.current_provider);

      if (resetSelection) {
        const target = statusRes.data.current_provider;
        const meta = provRes.data.providers.find((p) => p.id === target);
        if (meta) {
          setProvider(target);
          setApiBase(meta.default_base || '');
          setModel(meta.default_model || '');
        }
      }
    } catch (e: any) {
      message.error(`加载模型配置失败: ${e?.message || e}`);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMeta(true);
  }, []);

  // 切换 provider 时带入默认值
  const handleProviderChange = (value: string) => {
    setProvider(value);
    setResult(null);
    const meta = providers.find((p) => p.id === value);
    setApiBase(meta?.default_base || '');
    setModel(meta?.default_model || '');
  };

  // ------------------------------------------------------------------
  // 操作
  // ------------------------------------------------------------------

  const runCheck = async (save: boolean) => {
    if (!apiKey.trim() && provider !== 'ollama') {
      message.warning('请先输入 API Key');
      return;
    }
    if (save) setSaving(true);
    else setChecking(true);

    try {
      const res = await llmApi.check({
        provider,
        api_key: apiKey.trim() || undefined,
        api_base: apiBase.trim() || undefined,
        model: model.trim() || undefined,
        timeout: 10,
        save,
      });
      setResult(res.data);

      if (res.data.ok) {
        message.success(save ? '连接正常，凭证已生效' : '连接正常');
        setApiKey(''); // 保存成功后立即清空输入框, 避免明文滞留前端
        await loadMeta();
      } else {
        message.error(res.data.message || '连接检查未通过');
      }
    } catch (e: any) {
      message.error(`检查失败: ${e?.response?.data?.detail || e?.message || e}`);
    } finally {
      setChecking(false);
      setSaving(false);
    }
  };

  const handleClear = async (target?: string) => {
    try {
      const res = await llmApi.clearCredential(target);
      message.success(res.data.message);
      setResult(null);
      await loadMeta();
    } catch (e: any) {
      message.error(`清除失败: ${e?.response?.data?.detail || e?.message || e}`);
    }
  };

  // ------------------------------------------------------------------
  // 渲染
  // ------------------------------------------------------------------

  const statusMeta = result ? STATUS_META[result.status] || STATUS_META.error : null;

  const credentialColumns = [
    {
      title: '服务商',
      dataIndex: 'provider',
      key: 'provider',
      render: (v: string) => (
        <Space>
          <ApiOutlined style={{ color: '#f59e0b' }} />
          <Text strong>{v}</Text>
          {v === currentProvider && <Tag color="gold">当前</Tag>}
        </Space>
      ),
    },
    {
      title: '状态',
      dataIndex: 'configured',
      key: 'configured',
      render: (configured: boolean, row: any) =>
        row.requires_key ? (
          configured ? (
            <Tag color="success" icon={<CheckCircleOutlined />}>已配置</Tag>
          ) : (
            <Tag color="default">未配置</Tag>
          )
        ) : (
          <Tag color="blue">无需密钥</Tag>
        ),
    },
    {
      title: '密钥（脱敏）',
      dataIndex: 'masked_key',
      key: 'masked_key',
      render: (v: string | null) =>
        v ? <Text code>{v}</Text> : <Text type="secondary">—</Text>,
    },
    {
      title: '来源',
      dataIndex: 'source',
      key: 'source',
      render: (v: string | null) => (
        <Text type="secondary">{SOURCE_LABEL[v || 'none']}</Text>
      ),
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, row: any) =>
        row.configured ? (
          <Button
            size="small"
            danger
            icon={<DeleteOutlined />}
            onClick={() => handleClear(row.provider)}
          >
            清除
          </Button>
        ) : null,
    },
  ];

  const credentialRows = status
    ? Object.entries(status.credentials).map(([k, v]) => ({
        key: k,
        provider: k,
        ...v,
      }))
    : [];

  return (
    <div style={{ padding: 24, maxWidth: 1100 }}>
      {/* 安全说明 */}
      <Alert
        type="info"
        showIcon
        icon={<SafetyCertificateOutlined />}
        message="密钥处理规则"
        description={
          <div style={{ fontSize: 13, lineHeight: 1.9 }}>
            <div>
              1. API Key 由你在此处输入，<Text strong>仅保存在服务端内存中</Text>，
              不写入 .env、数据库或任何文件。
            </div>
            <div>2. 服务重启后凭证失效，需重新输入 —— 这是刻意设计，避免密钥长期驻留。</div>
            <div>3. 所有状态展示与日志中的密钥均已脱敏，系统不会回显完整密钥。</div>
            <div>
              4. 若确需在无界面环境（如 CI）使用，可通过环境变量注入，
              优先级低于此处输入。
            </div>
          </div>
        }
        style={{ marginBottom: 20 }}
      />

      <Row gutter={20}>
        {/* 左: 配置与检查 */}
        <Col xs={24} lg={14}>
          <Card title={<Space><ApiOutlined />模型连接设置</Space>}>
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              <div>
                <div style={{ marginBottom: 6 }}>
                  <Text strong>模型服务商</Text>
                </div>
                <Select
                  value={provider}
                  onChange={handleProviderChange}
                  style={{ width: '100%' }}
                  options={providers.map((p) => ({
                    value: p.id,
                    label: `${p.id}${p.requires_key ? '' : '（本地部署，无需密钥）'}`,
                  }))}
                />
              </div>

              <div>
                <div style={{ marginBottom: 6 }}>
                  <Text strong>API Key</Text>
                  {provider === 'ollama' && (
                    <Text type="secondary" style={{ marginLeft: 8, fontSize: 12 }}>
                      本地部署无需填写
                    </Text>
                  )}
                </div>
                <Input.Password
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  placeholder="粘贴你的 API Key，提交后立即从输入框清除"
                  autoComplete="off"
                  disabled={provider === 'ollama'}
                />
              </div>

              <Row gutter={12}>
                <Col span={12}>
                  <div style={{ marginBottom: 6 }}>
                    <Text strong>API Base</Text>
                  </div>
                  <Input
                    value={apiBase}
                    onChange={(e) => setApiBase(e.target.value)}
                    placeholder="https://..."
                    autoComplete="off"
                  />
                </Col>
                <Col span={12}>
                  <div style={{ marginBottom: 6 }}>
                    <Text strong>模型名</Text>
                  </div>
                  <Input
                    value={model}
                    onChange={(e) => setModel(e.target.value)}
                    placeholder="如 mimo-v2.5"
                    autoComplete="off"
                  />
                </Col>
              </Row>

              <Space>
                <Button
                  onClick={() => runCheck(false)}
                  loading={checking}
                  disabled={saving}
                >
                  测试连接
                </Button>
                <Button
                  type="primary"
                  onClick={() => runCheck(true)}
                  loading={saving}
                  disabled={checking}
                >
                  测试并保存
                </Button>
                {status && Object.values(status.credentials).some((c) => c.configured) && (
                  <Button danger onClick={() => handleClear()}>
                    清除全部
                  </Button>
                )}
              </Space>

              <Text type="secondary" style={{ fontSize: 12 }}>
                建议先「测试连接」确认可用，再「测试并保存」——避免存入无效密钥而不自知。
              </Text>
            </Space>

            {/* 检查结果 */}
            {result && statusMeta && (
              <>
                <Divider />
                <Alert
                  type={result.ok ? 'success' : 'error'}
                  showIcon
                  icon={statusMeta.icon}
                  message={
                    <Space>
                      <Text strong>{statusMeta.label}</Text>
                      <Tag>{result.provider}</Tag>
                      {result.latency_ms > 0 && (
                        <Text type="secondary" style={{ fontSize: 12 }}>
                          耗时 {result.latency_ms}ms
                        </Text>
                      )}
                    </Space>
                  }
                  description={
                    <div style={{ fontSize: 13 }}>
                      <div>{result.message}</div>
                      {result.masked_key && (
                        <div style={{ marginTop: 4 }}>
                          使用密钥：<Text code>{result.masked_key}</Text>
                        </div>
                      )}
                      {result.warning && (
                        <div style={{ marginTop: 8 }}>
                          <Tag color="warning" icon={<ExclamationCircleOutlined />}>
                            注意
                          </Tag>
                          {result.warning}
                        </div>
                      )}
                      {result.models.length > 0 && (
                        <div style={{ marginTop: 8 }}>
                          <Text type="secondary">可用模型：</Text>
                          <div style={{ marginTop: 4, maxHeight: 160, overflowY: 'auto' }}>
                            {result.models.map((m) => (
                              <Tag key={m} style={{ marginBottom: 4 }}>{m}</Tag>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  }
                />
              </>
            )}
          </Card>
        </Col>

        {/* 右: 当前状态 */}
        <Col xs={24} lg={10}>
          <Card title="凭证状态" extra={
            <Button size="small" onClick={() => loadMeta()} loading={loading}>刷新</Button>
          }>
            {status ? (
              <>
                <Descriptions column={1} size="small" style={{ marginBottom: 16 }}>
                  <Descriptions.Item label="当前服务商">
                    <Tag color="gold">{status.current_provider}</Tag>
                  </Descriptions.Item>
                </Descriptions>
                <Table
                  dataSource={credentialRows}
                  columns={credentialColumns}
                  pagination={false}
                  size="small"
                />
              </>
            ) : (
              <div style={{ textAlign: 'center', padding: 24 }}>
                <Spin />
              </div>
            )}
          </Card>

          <Card title="使用提示" style={{ marginTop: 16 }}>
            <Paragraph style={{ fontSize: 13, color: '#94a3b8', marginBottom: 8 }}>
              · 未配置凭证时，系统的量化分析、回测等功能不受影响，
              仅 AI 增强解读（如个股研报摘要、情绪分析）会降级跳过。
            </Paragraph>
            <Paragraph style={{ fontSize: 13, color: '#94a3b8', marginBottom: 8 }}>
              · 凭证按服务商分别保存，可同时配置多个，
              通过 <Text code>.env</Text> 中的 <Text code>LLM_PROVIDER</Text> 切换默认。
            </Paragraph>
            <Paragraph style={{ fontSize: 13, color: '#94a3b8', marginBottom: 0 }}>
              · 若连接检查报「凭证无效」，请确认密钥未过期、
              且账户对该模型有访问权限。
            </Paragraph>
          </Card>
        </Col>
      </Row>
    </div>
  );
}
