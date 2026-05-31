import { useEffect, useState } from 'react';
import { Card, Row, Col, Statistic, Spin, Alert, Tag } from 'antd';
import {
  FundOutlined,
  StockOutlined,
  BarChartOutlined,
  ClockCircleOutlined,
  RobotOutlined,
  LineChartOutlined,
  HistoryOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';

interface SystemStatus {
  status: string;
  prefetch_status: string;
  last_update: string;
}

const FeatureCard = ({ icon, title, desc, path, color }: {
  icon: React.ReactNode; title: string; desc: string; path: string; color: string;
}) => {
  const navigate = useNavigate();
  return (
    <Card
      hoverable
      onClick={() => navigate(path)}
      style={{ borderTop: `3px solid ${color}`, cursor: 'pointer' }}
    >
      <div style={{ fontSize: 28, marginBottom: 8 }}>{icon}</div>
      <div style={{ fontWeight: 600, fontSize: 16, marginBottom: 4 }}>{title}</div>
      <div style={{ color: '#666', fontSize: 13 }}>{desc}</div>
    </Card>
  );
};

export default function Home() {
  const [loading, setLoading] = useState(true);
  const [status, setStatus] = useState<SystemStatus | null>(null);

  useEffect(() => {
    api.get('/health')
      .then(res => setStatus(res.data))
      .catch(() => setStatus(null))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <Spin size="large" style={{ display: 'block', margin: '100px auto' }} />;

  return (
    <div>
      {/* 系统状态 */}
      <Row gutter={16} style={{ marginBottom: 24 }}>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="系统状态"
              value={status?.status || '未知'}
              prefix={<FundOutlined />}
              valueStyle={{ color: status?.status === 'healthy' ? '#52c41a' : '#ff4d4f' }}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="数据预取"
              value={status?.prefetch_status || '未知'}
              prefix={<StockOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="最近更新"
              value={status?.last_update || '--'}
              prefix={<ClockCircleOutlined />}
            />
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={6}>
          <Card>
            <Statistic
              title="评分模式"
              value="综合评分"
              prefix={<BarChartOutlined />}
              suffix={<Tag color="blue">量化+Agent</Tag>}
            />
          </Card>
        </Col>
      </Row>

      {/* 功能导航 */}
      <Card title="功能模块" style={{ marginBottom: 24 }}>
        <Row gutter={16}>
          <Col xs={24} sm={12} lg={6}>
            <FeatureCard
              icon={<FundOutlined />}
              title="数据池"
              desc="ETF涨幅排行前100 + 个股持仓穿透，支持Excel导出"
              path="/pool"
              color="#1677ff"
            />
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <FeatureCard
              icon={<RobotOutlined />}
              title="个股分析"
              desc="输入股票代码，Buffett+Munger Agent深度分析"
              path="/analysis"
              color="#722ed1"
            />
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <FeatureCard
              icon={<BarChartOutlined />}
              title="评分汇总"
              desc="量化评分+Agent评分，行业分布与推荐分析"
              path="/scoring"
              color="#13c2c2"
            />
          </Col>
          <Col xs={24} sm={12} lg={6}>
            <FeatureCard
              icon={<LineChartOutlined />}
              title="回测报告"
              desc="MACD/布林带/买入持有 多策略对比+沪深300基准"
              path="/backtest"
              color="#fa8c16"
            />
          </Col>
        </Row>
        <Row gutter={16} style={{ marginTop: 16 }}>
          <Col xs={24} sm={12} lg={6}>
            <FeatureCard
              icon={<HistoryOutlined />}
              title="历史记录"
              desc="个股分析报告、每日数据池快照、回测结果"
              path="/history"
              color="#52c41a"
            />
          </Col>
        </Row>
      </Card>

      {/* 使用指南 */}
      <Card title="使用指南">
        <Alert type="warning" showIcon style={{ marginBottom: 16 }}
          message="首次使用请先到「数据池」页面点击「刷新数据」加载今日数据" />
        <Row gutter={16}>
          <Col xs={24} md={12}>
            <Card size="small" title="日常操作流程">
              <ol style={{ paddingLeft: 20, lineHeight: 2 }}>
                <li>打开「数据池」→ 点击「刷新数据」获取最新行情</li>
                <li>查看「评分汇总」了解行业分布和评分排名</li>
                <li>在「个股分析」输入感兴趣的股票代码进行深度分析</li>
                <li>使用「回测报告」验证交易策略的历史表现</li>
                <li>在「历史记录」查看和管理历史数据</li>
              </ol>
            </Card>
          </Col>
          <Col xs={24} md={12}>
            <Card size="small" title="评分体系说明">
              <p><strong>量化评分</strong> = 动量*0.4 + 流动性*0.3 + 成交额*0.3</p>
              <p><strong>Agent评分</strong> = 估值*0.4 + 趋势*0.35 + 风险*0.25</p>
              <p><strong>综合评分</strong> = 量化*0.5 + Agent*0.5</p>
              <p style={{ marginTop: 8 }}>
                <Tag color="red">买入 ≥ 3.8</Tag>
                <Tag color="blue">持有 2.8-3.8</Tag>
                <Tag color="green">卖出 &lt; 2.8</Tag>
              </p>
            </Card>
          </Col>
        </Row>
      </Card>
    </div>
  );
}
