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
  recommendation_counts?: Record<string, number>;
  industry_avg_score?: Record<string, number>;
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
  commission: number;
  transfer_fee: number;
  slippage: number;
}

export interface BacktestStrategySummary {
  strategy: string;
  annual_return: number;
  max_drawdown: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  calmar_ratio: number;
  win_rate: number;
  total_trades: number;
  total_commission: number;
  total_transfer_fee: number;
  total_slippage: number;
  total_fees: number;
}

export interface BacktestCompareResult {
  code: string;
  code_name?: string;
  start_date: string;
  end_date: string;
  data_points: number;
  strategies: BacktestStrategySummary[];
  curves: Record<string, [string, number][]>;
  csi300_curve: [string, number][];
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
  compare: (
    code: string,
    startDate?: string,
    endDate?: string,
    initialCapital = 1000000,
    reserveCashRatio = 0.10,
    buyAllocationRatio = 1.0,
    macdFast = 10,
    macdSlow = 20,
    macdSignal = 8,
    bollWindow = 20,
    bollStd = 2.0,
    gridMinChangePct = 0.0,
  ) =>
    api.post<BacktestCompareResult>('/backtest/compare', null, {
      params: {
        code,
        start_date: startDate,
        end_date: endDate,
        initial_capital: initialCapital,
        reserve_cash_ratio: reserveCashRatio,
        buy_allocation_ratio: buyAllocationRatio,
        macd_fast: macdFast,
        macd_slow: macdSlow,
        macd_signal: macdSignal,
        boll_window: bollWindow,
        boll_std: bollStd,
        grid_min_change_pct: gridMinChangePct,
      },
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

// ETF Scan API
export interface ETFScanItem {
  code: string;
  name: string;
  industry: string;
  sub_industry: string;
  current_price: number;
  change_pct: number;
  volume_amount: number;
  turnover_rate: number;
  market_cap: number | null;
  pe_ttm: number | null;
  pb: number | null;
  market: string;
  is_t0: boolean;
}

export interface ETFScanResult {
  total: number;
  industry_filter: string | null;
  sub_industry_filter: string | null;
  max_market_cap: number;
  top_n_per_sector: number;
  data: ETFScanItem[];
}

export interface ETFIndustries {
  industries: string[];
  categories: Record<string, string[]>;
  total_sub_industries: number;
}

export const etfScanApi = {
  scan: (params?: {
    industry?: string;
    sub_industry?: string;
    max_market_cap?: number;
    top_n?: number;
    sort_by?: string;
    sort_order?: string;
  }) => api.get<ETFScanResult>('/etf/scan', { params }),

  getIndustries: () =>
    api.get<ETFIndustries>('/etf/industries'),

  classify: (name: string) =>
    api.get<{ name: string; industry: string; sub_industry: string }>('/etf/classify', { params: { name } }),
};

// Data Health API
export interface DataSourceStats {
  name: string;
  success_count: number;
  failure_count: number;
  total_requests: number;
  success_rate: number;
  avg_response_time: number;
  status: 'healthy' | 'degraded' | 'down' | 'unknown';
  last_success: string | null;
  last_failure: string | null;
  last_error: string | null;
}

export interface DataFreshness {
  last_update: string | null;
  is_fresh: boolean;
  age_hours: number | null;
  file?: string;
}

export interface CacheStats {
  file_count: number;
  total_size_mb: number;
}

export interface DataHealthOverall {
  total_requests: number;
  total_success: number;
  total_failure: number;
  overall_success_rate: number;
  avg_response_time: number;
  healthy_sources: number;
  degraded_sources: number;
  down_sources: number;
  unknown_sources: number;
  total_sources: number;
  last_update: string;
  freshness?: Record<string, DataFreshness>;
  fresh_data_sources?: number;
  total_data_sources?: number;
  cache_stats?: Record<string, CacheStats>;
}

export interface DataHealthReport {
  overall: DataHealthOverall;
  sources: Record<string, DataSourceStats>;
  recent_failures: Array<{
    source: string;
    success: boolean;
    response_time: number;
    error: string | null;
    timestamp: string;
  }>;
  freshness?: Record<string, DataFreshness>;
  cache_stats?: Record<string, CacheStats>;
}

export interface DataFreshnessResponse {
  freshness: Record<string, DataFreshness>;
  cache_stats: Record<string, CacheStats>;
  summary: {
    fresh_count: number;
    total_count: number;
    all_fresh: boolean;
    checked_at: string;
  };
}

export const dataHealthApi = {
  getOverall: () =>
    api.get<DataHealthOverall>('/data-health/overall'),

  getReport: () =>
    api.get<DataHealthReport>('/data-health'),

  getFreshness: () =>
    api.get<DataFreshnessResponse>('/data-health/freshness'),

  getHistory: (limit = 50) =>
    api.get<{ history: Array<any>; total: number }>('/data-health/history', { params: { limit } }),

  reset: () =>
    api.post<{ message: string; status: string }>('/data-health/reset'),

  // ============================================================
  // API 数据源主动探测(监控看板)
  // ============================================================
  probe: (force = false) =>
    api.get<ApiProbeResponse>('/data-health/probe', { params: { force } }),
};

// API 探测结果类型
export interface ApiProbeSource {
  key: string;
  name: string;
  purpose: string;
  status: 'ok' | 'degraded' | 'down' | 'not_configured' | 'passive_only' | 'unknown';
  latency_ms: number | null;
  error: string | null;
  sample: string | null;
  auth: string;
  limits: string;
  detail: string;
  passive?: {
    total_requests: number;
    success_rate: number | null;
    failure_count: number;
    avg_response_ms: number | null;
    last_error: string | null;
  };
}

export interface ApiProbeResponse {
  summary: {
    total: number;
    ok: number;
    degraded: number;
    down: number;
    not_configured: number;
    passive_only: number;
    probe_elapsed_s: number;
  };
  sources: ApiProbeSource[];
  project_throttle: Record<string, string>;
  checked_at: string;
  cached: boolean;
}

// ============================================================
// LLM 凭证与连接检查 API
// 安全约定: 密钥以 password 输入, 仅存服务端内存, 响应一律脱敏
// ============================================================

export interface LLMProviderInfo {
  id: string;
  requires_key: boolean;
  default_base: string | null;
  default_model: string | null;
}

export interface CredentialStatus {
  configured: boolean;
  requires_key: boolean;
  masked_key: string | null;
  source: string | null;
}

export interface LLMStatusResponse {
  current_provider: string;
  safe_config: Record<string, any>;
  credentials: Record<string, CredentialStatus>;
}

export interface ConnectionCheckResult {
  ok: boolean;
  status: 'ok' | 'auth_failed' | 'unreachable' | 'timeout' | 'missing_key' | 'error';
  provider: string;
  model: string;
  base_url: string;
  masked_key: string | null;
  key_configured: boolean;
  latency_ms: number;
  message: string;
  models: string[];
  warning?: string;
  saved: boolean;
  checked_at: string;
}

export const llmApi = {
  /** 获取支持的模型服务商清单 */
  getProviders: () =>
    api.get<{ current_provider: string; providers: LLMProviderInfo[] }>('/llm/providers'),

  /** 查询当前凭证配置状态（脱敏） */
  getStatus: () =>
    api.get<LLMStatusResponse>('/llm/status'),

  /** 注入凭证（仅内存, 不落盘） */
  setCredential: (provider: string, apiKey: string) =>
    api.post<{ message: string; provider: string; status: CredentialStatus }>(
      '/llm/credentials',
      { provider, api_key: apiKey },
    ),

  /** 清除凭证 */
  clearCredential: (provider?: string) =>
    api.delete<{ message: string; credentials: Record<string, CredentialStatus> }>(
      '/llm/credentials',
      { params: provider ? { provider } : {} },
    ),

  /** 连接检查（可先测后存） */
  check: (payload: {
    provider?: string;
    api_key?: string;
    api_base?: string;
    model?: string;
    timeout?: number;
    save?: boolean;
  }) => api.post<ConnectionCheckResult>('/llm/check', payload),
};

export default api;
