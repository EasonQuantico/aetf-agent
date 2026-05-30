import { Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu } from 'antd';
import {
  HomeOutlined,
  FundOutlined,
  BarChartOutlined,
  HistoryOutlined,
} from '@ant-design/icons';
import Home from './pages/Home';
import Pool from './pages/Pool';
import Analysis from './pages/Analysis';
import Scoring from './pages/Scoring';
import Backtest from './pages/Backtest';
import History from './pages/History';

const { Header, Content, Sider } = Layout;

const menuItems = [
  { key: '/', icon: <HomeOutlined />, label: '首页' },
  { key: '/pool', icon: <FundOutlined />, label: '数据池' },
  { key: '/analysis', icon: <BarChartOutlined />, label: '个股分析' },
  { key: '/scoring', icon: <BarChartOutlined />, label: '评分汇总' },
  { key: '/backtest', icon: <BarChartOutlined />, label: '回测报告' },
  { key: '/history', icon: <HistoryOutlined />, label: '历史记录' },
];

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider breakpoint="lg" collapsedWidth="0" theme="light">
        <div style={{ padding: '16px 24px', fontWeight: 700, fontSize: 18 }}>
          AETF Agent
        </div>
        <Menu
          mode="inline"
          selectedKeys={[location.pathname]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header style={{
          background: '#fff',
          padding: '0 24px',
          borderBottom: '1px solid #f0f0f0',
          display: 'flex',
          alignItems: 'center',
        }}>
          <h2 style={{ margin: 0, fontSize: 16, fontWeight: 500 }}>
            {menuItems.find(m => m.key === location.pathname)?.label || 'AETF Agent'}
          </h2>
        </Header>
        <Content style={{ padding: 24, background: '#f5f5f5' }}>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/pool" element={<Pool />} />
            <Route path="/analysis" element={<Analysis />} />
            <Route path="/scoring" element={<Scoring />} />
            <Route path="/backtest" element={<Backtest />} />
            <Route path="/history" element={<History />} />
            {/* Phase 2 routes */}
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}
