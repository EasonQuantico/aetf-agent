import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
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
