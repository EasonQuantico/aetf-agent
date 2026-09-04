import { useState, useEffect } from 'react';
import { Card, Row, Col, Statistic, Tag, Space, Typography, Spin, Button, Divider, Table, Progress } from 'antd';
import {
  FundOutlined,
  BarChartOutlined,
  LineChartOutlined,
  StockOutlined,
  ReloadOutlined,
  SafetyOutlined,
  ThunderboltOutlined,
  RobotOutlined,
  CheckCircleOutlined,
  CloseCircleOutlined,
  WarningOutlined,
  DatabaseOutlined,
  ClockCircleOutlined,
} from '@ant-design/icons';
import { poolApi, dataHealthApi, type DataHealthOverall, type DataFreshnessResponse } from '../services/api';

const { Title, Text } = Typography;

// 专业金融配色
const colors = {
  bg: '#0a0e17',
  surface: '#111827',
  surfaceElevated: '#1a2332',
  border: '#1e293b',
  text: '#e2e8f0',
  textSecondary: '#94a3b8',
  accent: '#f59e0b',
  gain: '#10b981',
  loss: '#ef4444',
  neutral: '#6366f1',
  warning: '#f97316',
};

// 格式化时间
const formatTime = (iso: string | null) => {
  if (!iso) return '暂无';
  const date = new Date(iso);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffMins = Math.floor(diffMs / 60000);
  const diffHours = Math.floor(diffMs / 3600000);
  const diffDays = Math.floor(diffMs / 86400000);

  if (diffMins < 1) return '刚刚';
  if (diffMins < 60) return `${diffMins} 分钟前`;
  if (diffHours < 24) return `${diffHours} 小时前`;
  return `${diffDays} 天前`;
};

export default function Home() {
  const [loading, setLoading] = useState(true);
  const [healthData, setHealthData] = useState<DataHealthOverall | null>(null);
  const [freshnessData, setFreshnessData] = useState<DataFreshnessResponse | null>(null);
  const [etfCount, setEtfCount] = useState<number>(0);
  const [stockCount, setStockCount] = useState<number>(0);
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    loadData();
  }, []);

  const loadData = async () => {
    setLoading(true);
    try {
      const [healthRes, freshnessRes, etfRes, stockRes] = await Promise.allSettled([
        dataHealthApi.getOverall(),
        dataHealthApi.getFreshness(),
        poolApi.getETFPool(100),
        poolApi.getStockPool(3, 100),
      ]);

      if (healthRes.status === 'fulfilled') setHealthData(healthRes.value.data);
      if (freshnessRes.status === 'fulfilled') setFreshnessData(freshnessRes.value.data);
      if (etfRes.status === 'fulfilled') setEtfCount(etfRes.value.data.total || 0);
      if (stockRes.status === 'fulfilled') setStockCount(stockRes.value.data.total || 0);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const handleRefresh = async () => {
    setRefreshing(true);
    await loadData();
    setRefreshing(false);
  };

  if (loading) {
    return (
      <div style={{
        display: 'flex',
        justifyContent: 'center',
        alignItems: 'center',
        minHeight: '60vh',
        background: colors.bg,
      }}>
        <Spin size="large" />
      </div>
    );
  }

  // 新鲜度数据表格列
  const freshnessColumns = [
    {
      title: '数据类型',
      dataIndex: 'type',
      key: 'type',
      render: (type: string) => {
        const labels: Record<string, string> = {
          etf_pool: 'ETF 数据池',
          stock_pool: '个股数据池',
          prefetch: '预加载数据',
        };
        return (
          <Space>
            <DatabaseOutlined style={{ color: colors.neutral }} />
            <Text style={{ color: colors.text }}>{labels[type] || type}</Text>
          </Space>
        );
      },
    },
    {
      title: '状态',
      key: 'fresh',
      render: (_: any, record: any) => (
        <Tag color={record.is_fresh ? 'green' : 'red'} icon={record.is_fresh ? <CheckCircleOutlined /> : <CloseCircleOutlined />}>
          {record.is_fresh ? '新鲜' : '过期'}
        </Tag>
      ),
    },
    {
      title: '数据年龄',
      dataIndex: 'age_hours',
      key: 'age_hours',
      render: (hours: number | null) => {
        if (hours === null) return '暂无数据';
        if (hours < 1) return `${(hours * 60).toFixed(0)} 分钟`;
        if (hours < 24) return `${hours.toFixed(1)} 小时`;
        return `${(hours / 24).toFixed(1)} 天`;
      },
    },
    {
      title: '最后更新',
      dataIndex: 'last_update',
      key: 'last_update',
      render: (time: string | null) => formatTime(time),
    },
  ];

  // 准备新鲜度表格数据
  const freshnessTableData = freshnessData ? Object.entries(freshnessData.freshness).map(([key, value]) => ({
    key,
    type: key,
    ...value,
  })) : [];

  return (
    <div style={{ background: colors.bg, minHeight: '100vh', padding: '24px' }}>
      {/* Header */}
      <div style={{ marginBottom: 40, display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start' }}>
        <div>
          <Space align="center" style={{ marginBottom: 8 }}>
            <StockOutlined style={{ fontSize: 28, color: colors.accent }} />
            <Title level={2} style={{ margin: 0, color: colors.text, fontWeight: 600, letterSpacing: '-0.02em' }}>
              AETF Agent
            </Title>
          </Space>
          <Text style={{ color: colors.textSecondary, fontSize: 16 }}>
            AI 多智能体驱动的 A 股行业 ETF 研究与策略验证平台
          </Text>
        </div>
        <Button
          icon={<ReloadOutlined spin={refreshing} />}
          onClick={handleRefresh}
          loading={refreshing}
          style={{ borderColor: colors.border, color: colors.text }}
        >
          刷新数据
        </Button>
      </div>

      {/* 核心指标卡片 */}
      <Row gutter={[16, 16]} style={{ marginBottom: 32 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
            }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Space direction="vertical" size={4} style={{ width: '100%' }}>
              <Text style={{ color: colors.textSecondary, fontSize: 13 }}>
                <FundOutlined style={{ marginRight: 8 }} />
                ETF 数据池
              </Text>
              <Statistic
                value={etfCount}
                suffix="只"
                valueStyle={{ color: colors.text, fontSize: 28, fontWeight: 600 }}
              />
              <Tag color="green" style={{ margin: 0 }}>实时更新</Tag>
            </Space>
          </Card>
        </Col>

        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
            }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Space direction="vertical" size={4} style={{ width: '100%' }}>
              <Text style={{ color: colors.textSecondary, fontSize: 13 }}>
                <BarChartOutlined style={{ marginRight: 8 }} />
                个股穿透
              </Text>
              <Statistic
                value={stockCount}
                suffix="只"
                valueStyle={{ color: colors.text, fontSize: 28, fontWeight: 600 }}
              />
              <Tag color="blue" style={{ margin: 0 }}>持仓分析</Tag>
            </Space>
          </Card>
        </Col>

        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
            }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Space direction="vertical" size={4} style={{ width: '100%' }}>
              <Text style={{ color: colors.textSecondary, fontSize: 13 }}>
                <LineChartOutlined style={{ marginRight: 8 }} />
                回测策略
              </Text>
              <Statistic
                value={4}
                suffix="种"
                valueStyle={{ color: colors.text, fontSize: 28, fontWeight: 600 }}
              />
              <Tag color="orange" style={{ margin: 0 }}>MACD / 布林带 / 网格 / 持有</Tag>
            </Space>
          </Card>
        </Col>

        <Col xs={24} sm={12} lg={6}>
          <Card
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
            }}
            styles={{ body: { padding: '20px 24px' } }}
          >
            <Space direction="vertical" size={4} style={{ width: '100%' }}>
              <Text style={{ color: colors.textSecondary, fontSize: 13 }}>
                <RobotOutlined style={{ marginRight: 8 }} />
                Agent 体系
              </Text>
              <Statistic
                value={6}
                suffix="个"
                valueStyle={{ color: colors.text, fontSize: 28, fontWeight: 600 }}
              />
              <Tag color="purple" style={{ margin: 0 }}>巴菲特 / 芒格 / 技术 / 风险</Tag>
            </Space>
          </Card>
        </Col>
      </Row>

      {/* 系统状态区域 */}
      <Row gutter={[16, 16]} style={{ marginBottom: 32 }}>
        {/* 数据源健康度 */}
        <Col xs={24} lg={12}>
          <Card
            title={
              <Space>
                <SafetyOutlined style={{ color: colors.gain }} />
                <span style={{ color: colors.text }}>数据源健康度</span>
              </Space>
            }
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
              height: '100%',
            }}
            styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
          >
            <Space direction="vertical" size={20} style={{ width: '100%' }}>
              {/* 整体成功率 */}
              <div>
                <Text style={{ color: colors.textSecondary, fontSize: 13, marginBottom: 8, display: 'block' }}>
                  整体成功率
                </Text>
                <Progress
                  percent={healthData?.overall_success_rate || 0}
                  strokeColor={{
                    '0%': colors.accent,
                    '100%': colors.gain,
                  }}
                  style={{ marginBottom: 8 }}
                />
                <Row gutter={16}>
                  <Col span={8}>
                    <Statistic
                      title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>健康</Text>}
                      value={healthData?.healthy_sources || 0}
                      valueStyle={{ color: colors.gain, fontSize: 20 }}
                      prefix={<CheckCircleOutlined />}
                    />
                  </Col>
                  <Col span={8}>
                    <Statistic
                      title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>降级</Text>}
                      value={healthData?.degraded_sources || 0}
                      valueStyle={{ color: colors.warning, fontSize: 20 }}
                      prefix={<WarningOutlined />}
                    />
                  </Col>
                  <Col span={8}>
                    <Statistic
                      title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>离线</Text>}
                      value={healthData?.down_sources || 0}
                      valueStyle={{ color: colors.loss, fontSize: 20 }}
                      prefix={<CloseCircleOutlined />}
                    />
                  </Col>
                </Row>
              </div>

              <Divider style={{ margin: 0, borderColor: colors.border }} />

              {/* 请求统计 */}
              <Row gutter={16}>
                <Col span={8}>
                  <Statistic
                    title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>总请求</Text>}
                    value={healthData?.total_requests || 0}
                    valueStyle={{ color: colors.text, fontSize: 18 }}
                  />
                </Col>
                <Col span={8}>
                  <Statistic
                    title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>成功</Text>}
                    value={healthData?.total_success || 0}
                    valueStyle={{ color: colors.gain, fontSize: 18 }}
                  />
                </Col>
                <Col span={8}>
                  <Statistic
                    title={<Text style={{ color: colors.textSecondary, fontSize: 12 }}>失败</Text>}
                    value={healthData?.total_failure || 0}
                    valueStyle={{ color: colors.loss, fontSize: 18 }}
                  />
                </Col>
              </Row>
            </Space>
          </Card>
        </Col>

        {/* 数据新鲜度 */}
        <Col xs={24} lg={12}>
          <Card
            title={
              <Space>
                <ClockCircleOutlined style={{ color: colors.accent }} />
                <span style={{ color: colors.text }}>数据新鲜度</span>
              </Space>
            }
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
              height: '100%',
            }}
            styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
          >
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              {/* 新鲜度概览 */}
              <div style={{ textAlign: 'center', padding: '16px 0' }}>
                <div style={{
                  width: 80,
                  height: 80,
                  borderRadius: '50%',
                  background: freshnessData?.summary.all_fresh
                    ? `${colors.gain}20`
                    : `${colors.warning}20`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  margin: '0 auto 12px',
                }}>
                  {freshnessData?.summary.all_fresh ? (
                    <CheckCircleOutlined style={{ fontSize: 40, color: colors.gain }} />
                  ) : (
                    <WarningOutlined style={{ fontSize: 40, color: colors.warning }} />
                  )}
                </div>
                <Text style={{ color: colors.text, fontSize: 18, fontWeight: 600 }}>
                  {freshnessData?.summary.all_fresh ? '数据全部新鲜' : '部分数据需要更新'}
                </Text>
                <div style={{ marginTop: 8 }}>
                  <Text style={{ color: colors.textSecondary }}>
                    {freshnessData?.summary.fresh_count || 0} / {freshnessData?.summary.total_count || 0} 数据源处于新鲜状态
                  </Text>
                </div>
              </div>

              <Divider style={{ margin: 0, borderColor: colors.border }} />

              {/* 各数据源新鲜度 */}
              <Table
                dataSource={freshnessTableData}
                columns={freshnessColumns}
                pagination={false}
                size="small"
                style={{ background: 'transparent' }}
              />
            </Space>
          </Card>
        </Col>
      </Row>

      {/* 缓存统计 */}
      <Card
        title={
          <Space>
            <DatabaseOutlined style={{ color: colors.neutral }} />
            <span style={{ color: colors.text }}>缓存统计</span>
          </Space>
        }
        style={{
          background: colors.surface,
          border: `1px solid ${colors.border}`,
          borderRadius: 12,
          marginBottom: 32,
        }}
        styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
      >
        <Row gutter={[24, 24]}>
          {freshnessData?.cache_stats && Object.entries(freshnessData.cache_stats).map(([key, stats]) => {
            const labels: Record<string, string> = {
              daily_cache: '每日缓存',
              prefetch: '预加载缓存',
              score_cache: '评分缓存',
            };
            return (
              <Col xs={24} sm={8} key={key}>
                <div style={{
                  padding: '16px',
                  background: colors.surfaceElevated,
                  borderRadius: 8,
                  border: `1px solid ${colors.border}`,
                }}>
                  <Text style={{ color: colors.textSecondary, fontSize: 13, marginBottom: 12, display: 'block' }}>
                    {labels[key] || key}
                  </Text>
                  <Row gutter={16}>
                    <Col span={12}>
                      <Statistic
                        title={<Text style={{ color: colors.textSecondary, fontSize: 11 }}>文件数</Text>}
                        value={stats.file_count}
                        valueStyle={{ color: colors.text, fontSize: 20 }}
                      />
                    </Col>
                    <Col span={12}>
                      <Statistic
                        title={<Text style={{ color: colors.textSecondary, fontSize: 11 }}>大小</Text>}
                        value={stats.total_size_mb}
                        suffix="MB"
                        valueStyle={{ color: colors.text, fontSize: 20 }}
                      />
                    </Col>
                  </Row>
                </div>
              </Col>
            );
          })}
        </Row>
      </Card>

      {/* 评分系统 */}
      <Row gutter={[16, 16]} style={{ marginBottom: 32 }}>
        <Col xs={24} lg={16}>
          <Card
            title={
              <Space>
                <ThunderboltOutlined style={{ color: colors.accent }} />
                <span style={{ color: colors.text }}>评分系统</span>
              </Space>
            }
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
            }}
            styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
          >
            <div style={{ padding: '16px 0' }}>
              <Title level={4} style={{ color: colors.text, marginBottom: 24 }}>
                多因子量化评分体系
              </Title>

              <Row gutter={[24, 24]}>
                <Col span={8}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{
                      width: 80,
                      height: 80,
                      borderRadius: '50%',
                      background: `conic-gradient(${colors.accent} 0deg, ${colors.accent} 252deg, ${colors.border} 252deg)`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      margin: '0 auto 12px',
                    }}>
                      <div style={{
                        width: 64,
                        height: 64,
                        borderRadius: '50%',
                        background: colors.surface,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}>
                        <Text style={{ color: colors.accent, fontSize: 20, fontWeight: 700 }}>70%</Text>
                      </div>
                    </div>
                    <Text style={{ color: colors.text, fontWeight: 600 }}>量化因子</Text>
                    <div style={{ marginTop: 8 }}>
                      <Text style={{ color: colors.textSecondary, fontSize: 12 }}>
                        动量 · 估值 · 资金 · 趋势 · 波动
                      </Text>
                    </div>
                  </div>
                </Col>

                <Col span={8}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{
                      width: 80,
                      height: 80,
                      borderRadius: '50%',
                      background: `conic-gradient(${colors.neutral} 0deg, ${colors.neutral} 72deg, ${colors.border} 72deg)`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      margin: '0 auto 12px',
                    }}>
                      <div style={{
                        width: 64,
                        height: 64,
                        borderRadius: '50%',
                        background: colors.surface,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}>
                        <Text style={{ color: colors.neutral, fontSize: 20, fontWeight: 700 }}>20%</Text>
                      </div>
                    </div>
                    <Text style={{ color: colors.text, fontWeight: 600 }}>Agent 意见</Text>
                    <div style={{ marginTop: 8 }}>
                      <Text style={{ color: colors.textSecondary, fontSize: 12 }}>
                        巴菲特 · 芒格 · 格雷厄姆 · 林奇
                      </Text>
                    </div>
                  </div>
                </Col>

                <Col span={8}>
                  <div style={{ textAlign: 'center' }}>
                    <div style={{
                      width: 80,
                      height: 80,
                      borderRadius: '50%',
                      background: `conic-gradient(${colors.gain} 0deg, ${colors.gain} 36deg, ${colors.border} 36deg)`,
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      margin: '0 auto 12px',
                    }}>
                      <div style={{
                        width: 64,
                        height: 64,
                        borderRadius: '50%',
                        background: colors.surface,
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}>
                        <Text style={{ color: colors.gain, fontSize: 20, fontWeight: 700 }}>10%</Text>
                      </div>
                    </div>
                    <Text style={{ color: colors.text, fontWeight: 600 }}>情绪微调</Text>
                    <div style={{ marginTop: 8 }}>
                      <Text style={{ color: colors.textSecondary, fontSize: 12 }}>
                        新闻 · 舆情 · 市场情绪
                      </Text>
                    </div>
                  </div>
                </Col>
              </Row>
            </div>
          </Card>
        </Col>

        <Col xs={24} lg={8}>
          <Card
            title={
              <Space>
                <ClockCircleOutlined style={{ color: colors.textSecondary }} />
                <span style={{ color: colors.text }}>系统信息</span>
              </Space>
            }
            style={{
              background: colors.surface,
              border: `1px solid ${colors.border}`,
              borderRadius: 12,
              height: '100%',
            }}
            styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
          >
            <Space direction="vertical" size={16} style={{ width: '100%' }}>
              <div>
                <Text style={{ color: colors.textSecondary, fontSize: 12 }}>平均响应时间</Text>
                <div style={{ marginTop: 4 }}>
                  <Text style={{ color: colors.text, fontSize: 24, fontWeight: 600 }}>
                    {healthData?.avg_response_time ? (healthData.avg_response_time * 1000).toFixed(0) : 0}ms
                  </Text>
                </div>
              </div>

              <Divider style={{ margin: 0, borderColor: colors.border }} />

              <div>
                <Text style={{ color: colors.textSecondary, fontSize: 12 }}>数据源总数</Text>
                <div style={{ marginTop: 4 }}>
                  <Text style={{ color: colors.text, fontSize: 24, fontWeight: 600 }}>
                    {healthData?.total_sources || 0}
                  </Text>
                </div>
              </div>

              <Divider style={{ margin: 0, borderColor: colors.border }} />

              <div>
                <Text style={{ color: colors.textSecondary, fontSize: 12 }}>最后更新</Text>
                <div style={{ marginTop: 4 }}>
                  <Text style={{ color: colors.text }}>
                    {healthData?.last_update ? formatTime(healthData.last_update) : '暂无数据'}
                  </Text>
                </div>
              </div>
            </Space>
          </Card>
        </Col>
      </Row>

      {/* 快速导航 */}
      <Card
        title={
          <Space>
            <FundOutlined style={{ color: colors.accent }} />
            <span style={{ color: colors.text }}>快速导航</span>
          </Space>
        }
        style={{
          background: colors.surface,
          border: `1px solid ${colors.border}`,
          borderRadius: 12,
        }}
        styles={{ header: { borderBottom: `1px solid ${colors.border}` } }}
      >
        <Row gutter={[16, 16]}>
          {[
            { title: '数据池', desc: 'ETF Top 100 + 个股穿透', icon: <FundOutlined />, path: '/pool', color: colors.accent },
            { title: 'ETF 筛选', desc: '8 大行业 x 36 赛道', icon: <BarChartOutlined />, path: '/scan', color: colors.neutral },
            { title: '个股分析', desc: 'Buffett + Munger Agent', icon: <RobotOutlined />, path: '/analysis', color: colors.gain },
            { title: '评分汇总', desc: '多因子量化评分', icon: <ThunderboltOutlined />, path: '/scoring', color: '#8b5cf6' },
            { title: '回测报告', desc: '4 种策略对比', icon: <LineChartOutlined />, path: '/backtest', color: '#ec4899' },
            { title: '历史记录', desc: '分析结果管理', icon: <StockOutlined />, path: '/history', color: '#14b8a6' },
          ].map((item, index) => (
            <Col xs={12} sm={8} lg={4} key={index}>
              <Card
                hoverable
                style={{
                  background: colors.surfaceElevated,
                  border: `1px solid ${colors.border}`,
                  borderRadius: 8,
                  cursor: 'pointer',
                }}
                styles={{ body: { padding: '16px', textAlign: 'center' } }}
                onClick={() => window.location.hash = item.path}
              >
                <div style={{
                  width: 48,
                  height: 48,
                  borderRadius: 12,
                  background: `${item.color}20`,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  margin: '0 auto 12px',
                  fontSize: 24,
                  color: item.color,
                }}>
                  {item.icon}
                </div>
                <div style={{ color: colors.text, fontWeight: 600, marginBottom: 4 }}>
                  {item.title}
                </div>
                <div style={{ color: colors.textSecondary, fontSize: 12 }}>
                  {item.desc}
                </div>
              </Card>
            </Col>
          ))}
        </Row>
      </Card>

      {/* 免责声明 */}
      <div style={{
        marginTop: 40,
        padding: '16px 24px',
        background: colors.surface,
        borderRadius: 8,
        border: `1px solid ${colors.border}`,
      }}>
        <Text style={{ color: colors.textSecondary, fontSize: 12 }}>
          免责声明：本平台仅提供数据获取工具与分析辅助研究框架，不构成任何投资建议。
          所有 Agent 分析信号仅为量化研究参考，不代表任何交易推荐。
          股市有风险，投资需谨慎。过往回测表现不代表未来收益。
        </Text>
      </div>
    </div>
  );
}
