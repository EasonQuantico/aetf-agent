# Phase 1: Frontend Migration + Data Pool Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Migrate the aetf-agent frontend from Streamlit to React + Vite, implement the ETF and stock data pool with Excel export, and simplify the hot stocks page.

**Architecture:** FastAPI backend serves REST APIs for data pool operations. React + Vite + TypeScript + Ant Design frontend consumes these APIs. Data pool logic lives in `core/data/pool/`, exposed via `app/api/pool.py`. Excel export uses openpyxl with color coding.

**Tech Stack:** React 18, Vite 5, TypeScript 5, Ant Design 5, ECharts, Axios, FastAPI, openpyxl, pandas

**Design Spec:** `docs/superpowers/specs/2026-05-29-aetf-optimization-design.md`

---

## File Structure

### New Files

| File | Responsibility |
|------|----------------|
| `app/api/pool.py` | Data pool API routes (ETF + Stock) |
| `frontend/package.json` | React project dependencies |
| `frontend/vite.config.ts` | Vite build config with API proxy |
| `frontend/tsconfig.json` | TypeScript config |
| `frontend/index.html` | HTML entry point |
| `frontend/src/main.tsx` | React entry point |
| `frontend/src/App.tsx` | Root component with routing |
| `frontend/src/services/api.ts` | Axios API client |
| `frontend/src/pages/Home.tsx` | Home page with system status |
| `frontend/src/pages/Pool.tsx` | Data pool page (ETF + Stock tabs) |
| `frontend/src/components/PoolTable.tsx` | Data pool table component |
| `frontend/src/components/IndustryPie.tsx` | Industry distribution pie chart |
| `frontend/src/components/ChangeHist.tsx` | Change % histogram |
| `frontend/src/styles/global.css` | Global styles |

### Modified Files

| File | Changes |
|------|---------|
| `core/data/pool/etf_pool.py` | Add field enrichment (industry, market, close, volume) |
| `core/data/pool/stock_pool.py` | Add market classification, field enrichment |
| `core/data/pool/exporter.py` | Update Excel styles (T+0 blue, market colors, change % gradient) |
| `app/main.py` | Register new pool router |
| `run.py` | Add `--frontend-react` flag for React dev server |

---

## Task 1: Initialize React + Vite Project

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`

- [ ] **Step 1: Create frontend directory and package.json**

```bash
mkdir -p K:/desktop/ETF-stock/aetf-agent/frontend/src
```

Create `K:/desktop/ETF-stock/aetf-agent/frontend/package.json`:
```json
{
  "name": "aetf-frontend",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.28.0",
    "antd": "^5.22.0",
    "@ant-design/icons": "^5.5.0",
    "axios": "^1.7.0",
    "echarts": "^5.5.0",
    "echarts-for-react": "^3.0.2",
    "dayjs": "^1.11.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.0",
    "typescript": "^5.6.0",
    "vite": "^5.4.0"
  }
}
```

- [ ] **Step 2: Create Vite config**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/vite.config.ts`:
```typescript
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: true,
  },
});
```

- [ ] **Step 3: Create TypeScript config**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/tsconfig.json`:
```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "isolatedModules": true,
    "moduleDetection": "force",
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "forceConsistentCasingInFileNames": true
  },
  "include": ["src"]
}
```

- [ ] **Step 4: Create HTML entry point**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/index.html`:
```html
<!DOCTYPE html>
<html lang="zh-CN">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>AETF Agent</title>
    <link rel="preconnect" href="https://fonts.googleapis.com" />
    <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+SC:wght@300;400;500;700&display=swap" rel="stylesheet" />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 5: Create React entry point**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/main.tsx`:
```tsx
import React from 'react';
import ReactDOM from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import App from './App';
import './styles/global.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <ConfigProvider locale={zhCN} theme={{
        token: {
          fontFamily: "'Noto Sans SC', -apple-system, sans-serif",
          borderRadius: 8,
          colorPrimary: '#1677ff',
        },
      }}>
        <App />
      </ConfigProvider>
    </BrowserRouter>
  </React.StrictMode>
);
```

- [ ] **Step 6: Create root App component**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/App.tsx`:
```tsx
import { Routes, Route } from 'react-router-dom';
import { Layout, Menu } from 'antd';
import {
  HomeOutlined,
  FundOutlined,
  BarChartOutlined,
  HistoryOutlined,
} from '@ant-design/icons';
import { useNavigate, useLocation } from 'react-router-dom';
import Home from './pages/Home';
import Pool from './pages/Pool';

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
            {/* Phase 2 routes */}
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}
```

- [ ] **Step 7: Install dependencies and verify dev server**

```bash
cd K:/desktop/ETF-stock/aetf-agent/frontend && npm install
npm run dev
```

Expected: Dev server starts on http://localhost:5173, shows empty app shell with sidebar.

- [ ] **Step 8: Commit**

```bash
cd K:/desktop/ETF-stock/aetf-agent
git add frontend/
git commit -m "feat: initialize React + Vite frontend project"
```

---

## Task 2: Create API Client and Home Page

**Files:**
- Create: `frontend/src/services/api.ts`
- Create: `frontend/src/pages/Home.tsx`
- Create: `frontend/src/styles/global.css`

- [ ] **Step 1: Create API client**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/services/api.ts`:
```typescript
import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  timeout: 30000,
});

// Types
export interface ETFPoolItem {
  code: string;
  name: string;
  close: number;
  change_pct: number;
  volume_amount: number;
  turnover_rate: number;
  industry: string;
  market: string;
  is_t0: boolean;
}

export interface StockPoolItem {
  code: string;
  name: string;
  close: number;
  change_pct: number;
  volume_amount: number;
  turnover_rate: number;
  industry: string;
  market: string;
  repeat_count: number;
}

export interface PoolResponse<T> {
  items: T[];
  total: number;
  generated_at: string;
}

// Pool API
export const poolApi = {
  getETFPool: (n = 100) =>
    api.get<PoolResponse<ETFPoolItem>>('/pool/etf', { params: { n } }),

  getStockPool: (minRepeat = 3) =>
    api.get<PoolResponse<StockPoolItem>>('/pool/stock', { params: { min_repeat: minRepeat } }),

  exportETFPool: () =>
    api.get<{ file_path: string }>('/pool/export/etf'),

  exportStockPool: () =>
    api.get<{ file_path: string }>('/pool/export/stock'),
};

export default api;
```

- [ ] **Step 2: Create Home page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/Home.tsx`:
```tsx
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
```

- [ ] **Step 3: Create global styles**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/styles/global.css`:
```css
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: 'Noto Sans SC', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
  -webkit-font-smoothing: antialiased;
  background: #f5f5f5;
}

#root {
  min-height: 100vh;
}

/* Card hover effect */
.ant-card {
  transition: box-shadow 0.2s ease;
  border-radius: 12px !important;
}

.ant-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
}

/* Table styling */
.ant-table {
  border-radius: 12px !important;
  overflow: hidden;
}

/* Sidebar */
.ant-layout-sider {
  box-shadow: 2px 0 8px rgba(0, 0, 0, 0.03);
}

/* Responsive */
@media (max-width: 768px) {
  .ant-layout-sider {
    position: fixed !important;
    z-index: 100;
    height: 100vh;
  }
}
```

- [ ] **Step 4: Verify dev server renders Home page**

```bash
cd K:/desktop/ETF-stock/aetf-agent/frontend && npm run dev
```

Expected: App shell with sidebar and Home page content visible.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/
git commit -m "feat: add API client and Home page"
```

---

## Task 3: Enhance ETF Data Pool Backend

**Files:**
- Modify: `core/data/pool/etf_pool.py`
- Modify: `core/data/pool/exporter.py`

- [ ] **Step 1: Read current ETF pool implementation**

```bash
cat K:/desktop/ETF-stock/aetf-agent/core/data/pool/etf_pool.py
```

Verify the current `fetch_top_etfs()` method exists and returns ETF data.

- [ ] **Step 2: Enhance ETF pool with field enrichment**

Modify `core/data/pool/etf_pool.py` to add industry, market, close, volume, turnover fields. The `fetch_top_etfs()` method should:

1. Call `provider.get_etf_spot()` to get all ETF data
2. Sort by `change_pct` descending
3. Take top N (default 100)
4. For each ETF, classify market and T+0 status
5. Return enriched DataFrame with all required fields

Add method `_classify_etf_market(code)`:
- 5-digit numeric → 港股
- Contains letters → 美股
- 688 prefix → 科创板
- Default → A股

Add method `_is_t0_etf(name, code)`:
- Check if name contains 货币/跨境/商品/黄金/原油
- Return True for T+0 eligible ETFs

- [ ] **Step 3: Update Excel exporter with new styles**

Modify `core/data/pool/exporter.py` to support:

1. T+0 ETF blue marking (fill color `#D6E4FF`)
2. Market color coding for stocks:
   - 科创板 (688) → blue `#D6E4FF`
   - 港股 → orange `#FFE0B2`
   - 美股 → brown `#D7CCC8`
   - 其他 → grey `#E0E0E0`
3. Change % gradient colors (红涨绿跌):
   - 10%+ → `#C62828` (深红)
   - 5~10% → `#E53935`
   - 3~5% → `#EF5350`
   - 0~3% → `#EF9A9A` (浅红)
   - 0 → white
   - 0~-3% → `#A5D6A7` (浅绿)
   - -3~-5% → `#66BB6A`
   - -5~-10% → `#43A047`
   - -10%+ → `#2E7D32` (深绿)

- [ ] **Step 4: Test ETF pool manually**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -c "
from core.data.pool.etf_pool import ETFPool
from core.data.astock.provider import AStockDataProvider
provider = AStockDataProvider()
pool = ETFPool(provider)
df = pool.fetch_top_etfs(n=10)
print(df.columns.tolist())
print(df.head())
"
```

Expected: DataFrame with columns `[code, name, close, change_pct, volume_amount, turnover_rate, industry, market, is_t0]`.

- [ ] **Step 5: Commit**

```bash
git add core/data/pool/etf_pool.py core/data/pool/exporter.py
git commit -m "feat: enhance ETF pool with field enrichment and T+0 marking"
```

---

## Task 4: Enhance Stock Data Pool Backend

**Files:**
- Modify: `core/data/pool/stock_pool.py`
- Modify: `core/data/pool/exporter.py`

- [ ] **Step 1: Read current stock pool implementation**

```bash
cat K:/desktop/ETF-stock/aetf-agent/core/data/pool/stock_pool.py
```

Verify the current `extract_stocks_from_etfs()` method exists.

- [ ] **Step 2: Enhance stock pool with market classification**

Modify `core/data/pool/stock_pool.py`:

1. Add `_classify_stock_market(code)` method:
   - 5-digit numeric → 港股 (orange)
   - Contains letters → 美股 (brown)
   - 688 prefix → 科创板 (blue)
   - Other 6-digit → A股 (default)

2. Add `_get_stock_industry(code)` method:
   - Try to get industry from the source ETF's industry field
   - Fallback to provider lookup if available

3. Ensure `extract_stocks_from_etfs()` returns all required fields:
   - code, name, close, change_pct, volume_amount, turnover_rate, industry, market, repeat_count

- [ ] **Step 3: Test stock pool manually**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -c "
from core.data.pool.stock_pool import StockPool
from core.data.astock.provider import AStockDataProvider
provider = AStockDataProvider()
pool = StockPool(provider)
df = pool.extract_stocks_from_etfs(min_repeat=3)
print(df.columns.tolist())
print(df.head())
"
```

Expected: DataFrame with all required columns.

- [ ] **Step 4: Commit**

```bash
git add core/data/pool/stock_pool.py
git commit -m "feat: enhance stock pool with market classification and field enrichment"
```

---

## Task 5: Create Data Pool API Endpoints

**Files:**
- Create: `app/api/pool.py`
- Modify: `app/main.py`

- [ ] **Step 1: Create pool API router**

Create `K:/desktop/ETF-stock/aetf-agent/app/api/pool.py`:
```python
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import FileResponse
from typing import Optional
import os
from datetime import datetime

from core.data.astock.provider import AStockDataProvider
from core.data.pool.etf_pool import ETFPool
from core.data.pool.stock_pool import StockPool
from core.data.pool.exporter import ExcelExporter

router = APIRouter(prefix="/api/pool", tags=["pool"])

provider = AStockDataProvider()
etf_pool = ETFPool(provider)
stock_pool = StockPool(provider)
exporter = ExcelExporter()


@router.get("/etf")
async def get_etf_pool(n: int = Query(100, ge=1, le=500)):
    """获取 ETF 数据池"""
    try:
        df = etf_pool.fetch_top_etfs(n=n)
        items = df.to_dict(orient="records")
        return {
            "items": items,
            "total": len(items),
            "generated_at": datetime.now().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stock")
async def get_stock_pool(min_repeat: int = Query(3, ge=1)):
    """获取个股数据池"""
    try:
        df = stock_pool.extract_stocks_from_etfs(min_repeat=min_repeat)
        items = df.to_dict(orient="records")
        return {
            "items": items,
            "total": len(items),
            "generated_at": datetime.now().isoformat(),
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/etf")
async def export_etf_pool():
    """导出 ETF 数据池 Excel"""
    try:
        df = etf_pool.fetch_top_etfs(n=100)
        date_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"{date_str}ETF.xlsx"
        filepath = os.path.join("exports", filename)
        os.makedirs("exports", exist_ok=True)
        exporter.export_etf_pool(df, filepath)
        return {"file_path": filepath, "filename": filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/stock")
async def export_stock_pool():
    """导出个股数据池 Excel"""
    try:
        df = stock_pool.extract_stocks_from_etfs(min_repeat=3)
        date_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"{date_str}Stocks.xlsx"
        filepath = os.path.join("exports", filename)
        os.makedirs("exports", exist_ok=True)
        exporter.export_stock_pool(df, filepath)
        return {"file_path": filepath, "filename": filename}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/export/download/{filename}")
async def download_export(filename: str):
    """下载导出的 Excel 文件"""
    filepath = os.path.join("exports", filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(filepath, filename=filename)
```

- [ ] **Step 2: Register pool router in main.py**

Modify `K:/desktop/ETF-stock/aetf-agent/app/main.py` to add:
```python
from app.api.pool import router as pool_router
app.include_router(pool_router)
```

- [ ] **Step 3: Test API endpoints**

Start the FastAPI server and test:
```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m uvicorn app.main:app --reload --port 8000
```

In another terminal:
```bash
curl http://localhost:8000/api/pool/etf?n=5
curl http://localhost:8000/api/pool/stock?min_repeat=3
```

Expected: JSON responses with pool data.

- [ ] **Step 4: Commit**

```bash
git add app/api/pool.py app/main.py
git commit -m "feat: add data pool API endpoints"
```

---

## Task 6: Build Data Pool Frontend Page

**Files:**
- Create: `frontend/src/pages/Pool.tsx`
- Create: `frontend/src/components/PoolTable.tsx`
- Create: `frontend/src/components/IndustryPie.tsx`
- Create: `frontend/src/components/ChangeHist.tsx`

- [ ] **Step 1: Create PoolTable component**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/components/PoolTable.tsx`:
```tsx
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
        if (v >= 1e8) return `${(v / 1e8).toFixed(2)}亿`;
        if (v >= 1e4) return `${(v / 1e4).toFixed(2)}万`;
        return v?.toFixed(0);
      },
    },
    {
      title: '换手率',
      dataIndex: 'turnover_rate',
      key: 'turnover_rate',
      width: 100,
      render: (v: number) => `${v?.toFixed(2)}%`,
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
```

- [ ] **Step 2: Create IndustryPie component**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/components/IndustryPie.tsx`:
```tsx
import ReactECharts from 'echarts-for-react';

interface IndustryPieProps {
  data: Record<string, number>;
  title?: string;
}

export default function IndustryPie({ data, title = '行业分布' }: IndustryPieProps) {
  const option = {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    series: [{
      type: 'pie',
      radius: ['35%', '65%'],
      avoidLabelOverlap: true,
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      label: { show: true, formatter: '{b}\n{d}%' },
      data: Object.entries(data).map(([name, value]) => ({ name, value })),
    }],
  };

  return <ReactECharts option={option} style={{ height: 300 }} />;
}
```

- [ ] **Step 3: Create ChangeHist component**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/components/ChangeHist.tsx`:
```tsx
import ReactECharts from 'echarts-for-react';

interface ChangeHistProps {
  data: number[];
  title?: string;
}

export default function ChangeHist({ data, title = '涨跌幅分布' }: ChangeHistProps) {
  const bins = [
    { min: -Infinity, max: -10, label: '<-10%', color: '#2E7D32' },
    { min: -10, max: -5, label: '-10~-5%', color: '#43A047' },
    { min: -5, max: -3, label: '-5~-3%', color: '#66BB6A' },
    { min: -3, max: 0, label: '-3~0%', color: '#A5D6A7' },
    { min: 0, max: 0, label: '0%', color: '#ffffff' },
    { min: 0, max: 3, label: '0~3%', color: '#EF9A9A' },
    { min: 3, max: 5, label: '3~5%', color: '#EF5350' },
    { min: 5, max: 10, label: '5~10%', color: '#E53935' },
    { min: 10, max: Infinity, label: '>10%', color: '#C62828' },
  ];

  const counts = bins.map(bin => ({
    ...bin,
    count: data.filter(v => v > bin.min && v <= bin.max).length,
  }));

  const option = {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: counts.map(c => c.label),
      axisLabel: { rotate: 45, fontSize: 11 },
    },
    yAxis: { type: 'value', name: '数量' },
    series: [{
      type: 'bar',
      data: counts.map(c => ({
        value: c.count,
        itemStyle: { color: c.color },
      })),
      barWidth: '60%',
    }],
  };

  return <ReactECharts option={option} style={{ height: 300 }} />;
}
```

- [ ] **Step 4: Create Pool page**

Create `K:/desktop/ETF-stock/aetf-agent/frontend/src/pages/Pool.tsx`:
```tsx
import { useState, useEffect, useMemo } from 'react';
import { Card, Row, Col, Select, Button, Space, Tabs, message, Spin } from 'antd';
import { DownloadOutlined, ReloadOutlined } from '@ant-design/icons';
import { poolApi, type ETFPoolItem, type StockPoolItem } from '../services/api';
import PoolTable from '../components/PoolTable';
import IndustryPie from '../components/IndustryPie';
import ChangeHist from '../components/ChangeHist';

export default function Pool() {
  const [etfData, setEtfData] = useState<ETFPoolItem[]>([]);
  const [stockData, setStockData] = useState<StockPoolItem[]>([]);
  const [etfLoading, setEtfLoading] = useState(false);
  const [stockLoading, setStockLoading] = useState(false);
  const [etfCount, setEtfCount] = useState(100);
  const [stockMinRepeat, setStockMinRepeat] = useState(3);
  const [activeTab, setActiveTab] = useState('etf');

  const fetchETF = async () => {
    setEtfLoading(true);
    try {
      const res = await poolApi.getETFPool(etfCount);
      setEtfData(res.data.items);
    } catch {
      message.error('获取 ETF 数据池失败');
    } finally {
      setEtfLoading(false);
    }
  };

  const fetchStock = async () => {
    setStockLoading(true);
    try {
      const res = await poolApi.getStockPool(stockMinRepeat);
      setStockData(res.data.items);
    } catch {
      message.error('获取个股数据池失败');
    } finally {
      setStockLoading(false);
    }
  };

  useEffect(() => { fetchETF(); }, [etfCount]);
  useEffect(() => { fetchStock(); }, [stockMinRepeat]);

  const etfIndustry = useMemo(() => {
    const counts: Record<string, number> = {};
    etfData.forEach(item => {
      counts[item.industry || '未知'] = (counts[item.industry || '未知'] || 0) + 1;
    });
    return counts;
  }, [etfData]);

  const stockIndustry = useMemo(() => {
    const counts: Record<string, number> = {};
    stockData.forEach(item => {
      counts[item.industry || '未知'] = (counts[item.industry || '未知'] || 0) + 1;
    });
    return counts;
  }, [stockData]);

  const etfChanges = useMemo(() => etfData.map(d => d.change_pct), [etfData]);
  const stockChanges = useMemo(() => stockData.map(d => d.change_pct), [stockData]);

  const handleExport = async (type: 'etf' | 'stock') => {
    try {
      const res = type === 'etf' ? await poolApi.exportETFPool() : await poolApi.exportStockPool();
      message.success(`导出成功: ${res.data.filename}`);
    } catch {
      message.error('导出失败');
    }
  };

  const tabItems = [
    {
      key: 'etf',
      label: `ETF 数据池 (${etfData.length})`,
      children: (
        <>
          <Space style={{ marginBottom: 16 }}>
            <span>显示数量:</span>
            <Select value={etfCount} onChange={setEtfCount} style={{ width: 120 }}
              options={[10, 20, 50, 100].map(n => ({ value: n, label: `前 ${n}` }))} />
            <Button icon={<ReloadOutlined />} onClick={fetchETF}>刷新</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('etf')}>导出 Excel</Button>
          </Space>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} md={12}>
              <Card><IndustryPie data={etfIndustry} title="ETF 行业分布" /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card><ChangeHist data={etfChanges} title="ETF 涨跌幅分布" /></Card>
            </Col>
          </Row>
          <Card>
            <PoolTable data={etfData} type="etf" loading={etfLoading} />
          </Card>
        </>
      ),
    },
    {
      key: 'stock',
      label: `个股数据池 (${stockData.length})`,
      children: (
        <>
          <Space style={{ marginBottom: 16 }}>
            <span>最低出现次数:</span>
            <Select value={stockMinRepeat} onChange={setStockMinRepeat} style={{ width: 120 }}
              options={[3, 5, 10, 20].map(n => ({ value: n, label: `≥ ${n} 次` }))} />
            <Button icon={<ReloadOutlined />} onClick={fetchStock}>刷新</Button>
            <Button icon={<DownloadOutlined />} onClick={() => handleExport('stock')}>导出 Excel</Button>
          </Space>
          <Row gutter={16} style={{ marginBottom: 16 }}>
            <Col xs={24} md={12}>
              <Card><IndustryPie data={stockIndustry} title="个股行业分布" /></Card>
            </Col>
            <Col xs={24} md={12}>
              <Card><ChangeHist data={stockChanges} title="个股涨跌幅分布" /></Card>
            </Col>
          </Row>
          <Card>
            <PoolTable data={stockData} type="stock" loading={stockLoading} />
          </Card>
        </>
      ),
    },
  ];

  return (
    <div>
      <Tabs activeKey={activeTab} onChange={setActiveTab} items={tabItems} />
    </div>
  );
}
```

- [ ] **Step 5: Update App.tsx routes**

Modify `K:/desktop/ETF-stock/aetf-agent/frontend/src/App.tsx` to add Pool route (already included in Task 1 Step 6, verify it's there).

- [ ] **Step 6: Test frontend with backend**

Start both servers:
```bash
# Terminal 1: Backend
cd K:/desktop/ETF-stock/aetf-agent && python -m uvicorn app.main:app --reload --port 8000

# Terminal 2: Frontend
cd K:/desktop/ETF-stock/aetf-agent/frontend && npm run dev
```

Navigate to http://localhost:5173/pool. Verify:
- ETF tab shows data table with color coding
- Stock tab shows data table with market tags
- Charts render correctly
- Export button works

- [ ] **Step 7: Commit**

```bash
git add frontend/src/
git commit -m "feat: build data pool page with table, charts, and export"
```

---

## Task 7: Add Data Pool Tests

**Files:**
- Create: `tests/test_pool_api.py`

- [ ] **Step 1: Write pool API tests**

Create `K:/desktop/ETF-stock/aetf-agent/tests/test_pool_api.py`:
```python
import pytest
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


class TestPoolAPI:
    def test_get_etf_pool_default(self):
        """Test ETF pool with default parameters"""
        response = client.get("/api/pool/etf")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert "total" in data
        assert "generated_at" in data
        assert isinstance(data["items"], list)

    def test_get_etf_pool_custom_n(self):
        """Test ETF pool with custom count"""
        response = client.get("/api/pool/etf?n=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) <= 10

    def test_get_etf_pool_fields(self):
        """Test ETF pool item has all required fields"""
        response = client.get("/api/pool/etf?n=5")
        data = response.json()
        if data["items"]:
            item = data["items"][0]
            required_fields = ["code", "name", "close", "change_pct",
                             "volume_amount", "turnover_rate", "industry", "market", "is_t0"]
            for field in required_fields:
                assert field in item, f"Missing field: {field}"

    def test_get_stock_pool_default(self):
        """Test stock pool with default parameters"""
        response = client.get("/api/pool/stock")
        assert response.status_code == 200
        data = response.json()
        assert "items" in data
        assert isinstance(data["items"], list)

    def test_get_stock_pool_min_repeat(self):
        """Test stock pool filters by repeat count"""
        response = client.get("/api/pool/stock?min_repeat=5")
        assert response.status_code == 200
        data = response.json()
        for item in data["items"]:
            assert item["repeat_count"] >= 5

    def test_get_stock_pool_fields(self):
        """Test stock pool item has all required fields"""
        response = client.get("/api/pool/stock?min_repeat=3")
        data = response.json()
        if data["items"]:
            item = data["items"][0]
            required_fields = ["code", "name", "close", "change_pct",
                             "volume_amount", "turnover_rate", "industry", "market", "repeat_count"]
            for field in required_fields:
                assert field in item, f"Missing field: {field}"

    def test_etf_pool_invalid_n(self):
        """Test ETF pool rejects invalid n parameter"""
        response = client.get("/api/pool/etf?n=0")
        assert response.status_code == 422

    def test_stock_pool_invalid_repeat(self):
        """Test stock pool rejects invalid min_repeat parameter"""
        response = client.get("/api/pool/stock?min_repeat=0")
        assert response.status_code == 422

    def test_export_etf(self):
        """Test ETF pool export endpoint"""
        response = client.get("/api/pool/export/etf")
        assert response.status_code == 200
        data = response.json()
        assert "file_path" in data
        assert "filename" in data
        assert data["filename"].endswith("ETF.xlsx")

    def test_export_stock(self):
        """Test stock pool export endpoint"""
        response = client.get("/api/pool/export/stock")
        assert response.status_code == 200
        data = response.json()
        assert "file_path" in data
        assert "filename" in data
        assert data["filename"].endswith("Stocks.xlsx")
```

- [ ] **Step 2: Run tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m pytest tests/test_pool_api.py -v
```

Expected: All tests pass (may need network access for actual data).

- [ ] **Step 3: Commit**

```bash
git add tests/test_pool_api.py
git commit -m "test: add data pool API tests"
```

---

## Task 8: Update run.py for React Frontend

**Files:**
- Modify: `run.py`

- [ ] **Step 1: Add React frontend launch option**

Modify `K:/desktop/ETF-stock/aetf-agent/run.py` to add `--frontend-react` flag:

```python
# Add to argument parser
parser.add_argument("--frontend-react", action="store_true",
                    help="Start React frontend (Vite dev server)")

# In main function, add React frontend handling:
if args.frontend-react:
    frontend_proc = subprocess.Popen(
        ["npm", "run", "dev"],
        cwd=os.path.join(project_root, "frontend"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
```

- [ ] **Step 2: Test launch**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python run.py --frontend-react --api-only
```

Expected: Both FastAPI (port 8000) and Vite dev server (port 5173) start.

- [ ] **Step 3: Commit**

```bash
git add run.py
git commit -m "feat: add --frontend-react launch option"
```

---

## Task 9: Final Integration Test

- [ ] **Step 1: Start full stack**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python run.py --frontend-react --api-only --no-browser
```

- [ ] **Step 2: Verify all pages**

1. Open http://localhost:5173 — Home page loads
2. Navigate to /pool — ETF tab shows data
3. Switch to Stock tab — Stock data loads
4. Click "刷新" — Data refreshes
5. Click "导出 Excel" — Success message appears
6. Check exports/ directory — Excel files generated

- [ ] **Step 3: Verify Excel output**

```bash
ls -la K:/desktop/ETF-stock/aetf-agent/exports/*.xlsx
```

Expected: Files named `2026-05-29ETF.xlsx` and `2026-05-29Stocks.xlsx` exist.

- [ ] **Step 4: Run all tests**

```bash
cd K:/desktop/ETF-stock/aetf-agent
python -m pytest tests/ -v --timeout=60
```

Expected: All existing tests still pass, new pool API tests pass.

- [ ] **Step 5: Final commit**

```bash
git add -A
git commit -m "feat: complete Phase 1 - frontend migration and data pool"
```

---

## Summary

Phase 1 delivers:
- React + Vite frontend with Ant Design
- ETF data pool (top 100, T+0 marking, Excel export)
- Stock data pool (holdings penetration, market colors, change % gradient)
- Data pool visualization (table, charts, export)
- API endpoints for all pool operations
- Test coverage for pool APIs

Next: Phase 2 (scoring analysis, individual stock analysis, backtest enhancement) and Phase 3 (history system, testing, README update).
