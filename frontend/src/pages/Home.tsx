import { useEffect, useState } from 'react';
import { Card, Row, Col, Statistic, Spin } from 'antd';
import {
  FundOutlined,
  StockOutlined,
  BarChartOutlined,
  ClockCircleOutlined,
} from '@ant-design/icons';
import api from '../services/api';

interface SystemStatus {
  status: string;
  prefetch_status: string;
  last_update: string;
}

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
      <Row gutter={[16, 16]}>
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
              value="QuickScorer"
              prefix={<BarChartOutlined />}
            />
          </Card>
        </Col>
      </Row>

      <Card style={{ marginTop: 16 }}>
        <h3>快速开始</h3>
        <p>前往 <strong>数据池</strong> 页面查看今日 ETF 和个股数据池。</p>
        <p>前往 <strong>个股分析</strong> 页面输入股票代码进行深度分析。</p>
        <p>前往 <strong>回测报告</strong> 页面进行多策略回测对比。</p>
      </Card>
    </div>
  );
}
