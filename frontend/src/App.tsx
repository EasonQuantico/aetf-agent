import { Routes, Route, useNavigate, useLocation } from 'react-router-dom';
import { Layout, Menu, App as AntApp, ConfigProvider, theme } from 'antd';
import {
  HomeOutlined,
  FundOutlined,
  BarChartOutlined,
  HistoryOutlined,
  FilterOutlined,
  StockOutlined,
  SettingOutlined,
  DashboardOutlined,
} from '@ant-design/icons';
import Home from './pages/Home';
import Pool from './pages/Pool';
import Analysis from './pages/Analysis';
import Scoring from './pages/Scoring';
import Backtest from './pages/Backtest';
import History from './pages/History';
import Scan from './pages/Scan';
import SettingsPage from './pages/Settings';
import ApiMonitor from './pages/ApiMonitor';

const { Header, Content, Sider } = Layout;

const menuItems = [
  { key: '/', icon: <HomeOutlined />, label: '首页' },
  { key: '/pool', icon: <FundOutlined />, label: '数据池' },
  { key: '/scan', icon: <FilterOutlined />, label: 'ETF筛选' },
  { key: '/analysis', icon: <BarChartOutlined />, label: '个股分析' },
  { key: '/scoring', icon: <BarChartOutlined />, label: '评分汇总' },
  { key: '/backtest', icon: <BarChartOutlined />, label: '回测报告' },
  { key: '/history', icon: <HistoryOutlined />, label: '历史记录' },
  { key: '/apimonitor', icon: <DashboardOutlined />, label: 'API监控' },
  { key: '/settings', icon: <SettingOutlined />, label: '模型设置' },
];

// 金融主题配色
const darkTheme = {
  algorithm: theme.darkAlgorithm,
  token: {
    colorPrimary: '#f59e0b',
    colorBgContainer: '#111827',
    colorBgElevated: '#1a2332',
    colorBgLayout: '#0a0e17',
    colorBorder: '#1e293b',
    colorBorderSecondary: '#1e293b',
    colorText: '#e2e8f0',
    colorTextSecondary: '#94a3b8',
    colorTextTertiary: '#64748b',
    borderRadius: 8,
    fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif",
  },
  components: {
    Layout: {
      siderBg: '#111827',
      headerBg: '#111827',
      bodyBg: '#0a0e17',
    },
    Menu: {
      darkItemBg: '#111827',
      darkItemSelectedBg: '#1a2332',
      darkItemHoverBg: '#1a2332',
      darkItemSelectedColor: '#f59e0b',
    },
    Card: {
      colorBgContainer: '#111827',
    },
    Table: {
      colorBgContainer: '#111827',
      headerBg: '#1a2332',
    },
  },
};

export default function App() {
  const navigate = useNavigate();
  const location = useLocation();

  return (
    <ConfigProvider theme={darkTheme}>
      <AntApp>
        <Layout style={{ minHeight: '100vh' }}>
          <Sider
            breakpoint="lg"
            collapsedWidth="0"
            style={{
              borderRight: '1px solid #1e293b',
            }}
          >
            <div style={{
              padding: '20px 24px',
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              borderBottom: '1px solid #1e293b',
            }}>
              <StockOutlined style={{ fontSize: 24, color: '#f59e0b' }} />
              <span style={{
                fontWeight: 700,
                fontSize: 18,
                color: '#e2e8f0',
                letterSpacing: '-0.02em',
              }}>
                AETF Agent
              </span>
            </div>
            <Menu
              mode="inline"
              selectedKeys={[location.pathname]}
              items={menuItems}
              onClick={({ key }) => navigate(key)}
              style={{ borderRight: 'none' }}
            />
          </Sider>
          <Layout>
            <Header style={{
              background: '#111827',
              padding: '0 24px',
              borderBottom: '1px solid #1e293b',
              display: 'flex',
              alignItems: 'center',
            }}>
              <h2 style={{
                margin: 0,
                fontSize: 16,
                fontWeight: 500,
                color: '#e2e8f0',
              }}>
                {menuItems.find(m => m.key === location.pathname)?.label || 'AETF Agent'}
              </h2>
            </Header>
            <Content style={{ padding: 0, background: '#0a0e17' }}>
              <Routes>
                <Route path="/" element={<Home />} />
                <Route path="/pool" element={<Pool />} />
                <Route path="/scan" element={<Scan />} />
                <Route path="/analysis" element={<Analysis />} />
                <Route path="/scoring" element={<Scoring />} />
                <Route path="/backtest" element={<Backtest />} />
                <Route path="/history" element={<History />} />
                <Route path="/apimonitor" element={<ApiMonitor />} />
                <Route path="/settings" element={<SettingsPage />} />
              </Routes>
            </Content>
          </Layout>
        </Layout>
      </AntApp>
    </ConfigProvider>
  );
}
