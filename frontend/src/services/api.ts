import axios from 'axios';

const api = axios.create({
  baseURL: '/api/v1',
  timeout: 120000,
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

// Pool Progress
export interface PoolProgress {
  task: string;
  current: number;
  total: number;
  message: string;
  is_running: boolean;
}

// Pool API
export const poolApi = {
  getProgress: () =>
    api.get<PoolProgress>('/pool/progress'),

  getETFPool: (n = 100, forceRefresh = false) =>
    api.get<PoolResponse<ETFPoolItem>>('/pool/etf', { params: { n, force_refresh: forceRefresh } }),

  getStockPool: (minRepeat = 3, n = 100, forceRefresh = false) =>
    api.get<PoolResponse<StockPoolItem>>('/pool/stock', { params: { min_repeat: minRepeat, n, force_refresh: forceRefresh } }),

  exportETFPool: () =>
    api.get<{ file_path: string }>('/pool/export/etf'),

  exportStockPool: () =>
    api.get<{ file_path: string }>('/pool/export/stock'),
};

export interface ScoringResult {
  type: string;
  total: number;
  items: any[];
  industry_distribution: Record<string, number>;
  industry_avg_change: Record<string, number>;
  generated_at: string;
}

export interface IndustryData {
  industry: string;
  count: number;
  avg_change: number;
  total_volume: number;
}

export interface StockAnalysisResult {
  code: string;
  name: string;
  quote: {
    current_price: number;
    change_pct: number;
    pe_ttm: number;
    pb: number;
    industry: string;
    market_cap: number | null;
    turnover_rate: number | null;
  };
  technical: {
    ma5: number | null;
    ma10: number | null;
    ma20: number | null;
    ma60: number | null;
    rsi_14: number | null;
    macd: string | null;
    macd_hist: number | null;
    boll_upper: number | null;
    boll_lower: number | null;
    atr: number | null;
  };
  risk: {
    volatility_30d: number | null;
    volatility_60d: number | null;
    max_drawdown_1y: number | null;
    liquidity_score: number | null;
    var_95: number | null;
  };
  fund_flow: {
    main_net: number | null;
    inflow: number | null;
    outflow: number | null;
  } | null;
  buffett: {
    signal: string;
    confidence: number;
    reasoning: string;
  };
  munger: {
    signal: string;
    confidence: number;
    reasoning: string;
  };
  recommendation: string;
  score: number;
}

export interface BacktestTrade {
  date: string;
  type: string;
  price: number;
  shares: number;
  amount: number;
}

export interface BacktestCompareResult {
  code: string;
  start_date: string;
  end_date: string;
  data_points: number;
  strategies: {
    strategy: string;
    annual_return: number;
    max_drawdown: number;
    sharpe_ratio: number;
    sortino_ratio: number;
    calmar_ratio: number;
    win_rate: number;
    total_trades: number;
  }[];
  curves: Record<string, number[]>;
  csi300_curve: number[];
  trades_detail: Record<string, {
    total_trades: number;
    trades: BacktestTrade[];
  }>;
}

export interface HistoryRecord {
  filename: string;
  saved_at: string;
  label: string;
  module_name: string;
  filepath: string;
}

// Scoring API
export const scoringApi = {
  getPool: (type: 'etf' | 'stock' = 'etf', n = 100, minRepeat = 3, useAgent = false) =>
    api.get<ScoringResult>('/scoring/pool', { params: { type, n, min_repeat: minRepeat, use_agent: useAgent } }),

  getIndustry: (type: 'etf' | 'stock' = 'etf') =>
    api.get<{ type: string; industries: IndustryData[] }>('/scoring/industry', { params: { type } }),
};

// Analysis API
export const analysisApi = {
  analyzeStock: (code: string) =>
    api.post<StockAnalysisResult>('/agent/stock', null, { params: { code } }),
};

// Backtest API
export const backtestApi = {
  compare: (code: string, startDate?: string, endDate?: string) =>
    api.post<BacktestCompareResult>('/backtest/compare', null, {
      params: { code, start_date: startDate, end_date: endDate },
    }),
};

// History API
export const historyApi = {
  list: (module: string, limit = 50) =>
    api.get<{ module: string; records: HistoryRecord[] }>(`/history/${module}`, { params: { limit } }),

  get: (module: string, filename: string) =>
    api.get(`/history/${module}/${filename}`),

  save: (module: string, label: string, data: any) =>
    api.post('/history/save', data, { params: { module, label } }),

  delete: (module: string, filename: string) =>
    api.delete(`/history/${module}/${filename}`),
};

export default api;
