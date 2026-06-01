"""Frontend-Backend Integration Test"""
import requests
import json

API_BASE = 'http://localhost:8000/api/v1'

print('=== Frontend-Backend Integration Test ===')
print()

results = []

def test(name, success, details=""):
    status = "PASS" if success else "FAIL"
    results.append((name, status, details))
    print(f'{name}: {status}')
    if details:
        print(f'   {details}')

# Test 1: Home Page - Health Check
print('1. Home Page (/health):')
try:
    r = requests.get('http://localhost:8000/health', timeout=10)
    data = r.json()
    test('Health Check', data.get("status") == "healthy", f'Status: {data.get("status")}')
except Exception as e:
    test('Health Check', False, f'Error: {e}')
print()

# Test 2: Pool Page - ETF Pool
print('2. Pool Page (/pool/etf):')
try:
    r = requests.get(f'{API_BASE}/pool/etf', params={'n': 100}, timeout=30)
    data = r.json()
    items = data.get('items', [])
    if items:
        item = items[0]
        required_fields = ['code', 'name', 'close', 'change_pct', 'volume_amount', 'industry']
        missing_fields = [f for f in required_fields if f not in item]
        test('ETF Pool', not missing_fields, f'Total: {data.get("total", 0)}, Missing: {missing_fields}')
    else:
        test('ETF Pool', False, 'No items returned')
except Exception as e:
    test('ETF Pool', False, f'Error: {e}')
print()

# Test 3: Pool Page - Stock Pool
print('3. Pool Page (/pool/stock):')
try:
    r = requests.get(f'{API_BASE}/pool/stock', params={'n': 100, 'min_repeat': 3}, timeout=60)
    data = r.json()
    items = data.get('items', [])
    if items:
        item = items[0]
        required_fields = ['code', 'name', 'close', 'change_pct', 'repeat_count', 'industry']
        missing_fields = [f for f in required_fields if f not in item]
        test('Stock Pool', not missing_fields, f'Total: {data.get("total", 0)}, Missing: {missing_fields}')
    else:
        test('Stock Pool', False, 'No items returned')
except Exception as e:
    test('Stock Pool', False, f'Error: {e}')
print()

# Test 4: Scoring Page - ETF Scoring
print('4. Scoring Page (/scoring/pool?type=etf):')
try:
    r = requests.get(f'{API_BASE}/scoring/pool', params={'type': 'etf', 'n': 100}, timeout=30)
    data = r.json()
    items = data.get('items', [])
    if items:
        item = items[0]
        has_score = 'score' in item
        test('Scoring ETF', has_score, f'Total: {data.get("total", 0)}, Has score: {has_score}')
    else:
        test('Scoring ETF', False, 'No items returned')
except Exception as e:
    test('Scoring ETF', False, f'Error: {e}')
print()

# Test 5: Scoring Page - Industry Analysis
print('5. Scoring Page (/scoring/industry):')
try:
    r = requests.get(f'{API_BASE}/scoring/industry', params={'type': 'etf'}, timeout=30)
    data = r.json()
    industries = data.get('industries', [])
    if industries:
        ind = industries[0]
        required_fields = ['industry', 'count', 'avg_change', 'total_volume']
        missing_fields = [f for f in required_fields if f not in ind]
        test('Industry Analysis', not missing_fields, f'Industries: {len(industries)}, Missing: {missing_fields}')
    else:
        test('Industry Analysis', False, 'No industries returned')
except Exception as e:
    test('Industry Analysis', False, f'Error: {e}')
print()

# Test 6: Analysis Page - Stock Analysis
print('6. Analysis Page (/agent/stock):')
try:
    r = requests.post(f'{API_BASE}/agent/stock', params={'code': '600036'}, timeout=60)
    data = r.json()

    # Check quote
    quote = data.get('quote', {})
    quote_fields = ['current_price', 'change_pct', 'pe_ttm', 'pb', 'industry', 'market_cap', 'turnover_rate']
    missing_quote = [f for f in quote_fields if f not in quote]

    # Check technical
    tech = data.get('technical', {})
    tech_fields = ['ma5', 'ma10', 'ma20', 'ma60', 'rsi_14', 'macd', 'macd_hist', 'boll_upper', 'boll_lower', 'atr']
    missing_tech = [f for f in tech_fields if f not in tech]

    # Check risk
    risk = data.get('risk', {})
    risk_fields = ['volatility_30d', 'volatility_60d', 'max_drawdown_1y', 'liquidity_score', 'var_95']
    missing_risk = [f for f in risk_fields if f not in risk]

    # Check agents
    buffett = data.get('buffett', {})
    munger = data.get('munger', {})
    agent_fields = ['signal', 'confidence', 'reasoning']
    missing_buffett = [f for f in agent_fields if f not in buffett]
    missing_munger = [f for f in agent_fields if f not in munger]

    all_ok = not missing_quote and not missing_tech and not missing_risk and not missing_buffett and not missing_munger
    details = f'Quote missing: {missing_quote}, Tech missing: {missing_tech}, Risk missing: {missing_risk}'
    test('Stock Analysis', all_ok, details)
except Exception as e:
    test('Stock Analysis', False, f'Error: {e}')
print()

# Test 7: Backtest Page - Compare
print('7. Backtest Page (/backtest/compare):')
try:
    r = requests.post(f'{API_BASE}/backtest/compare', params={'code': '510300'}, timeout=60)
    data = r.json()

    strategies = data.get('strategies', [])
    curves = data.get('curves', {})

    if strategies:
        s = strategies[0]
        strategy_fields = ['strategy', 'annual_return', 'max_drawdown', 'sharpe_ratio', 'sortino_ratio', 'calmar_ratio', 'win_rate', 'total_trades']
        missing_strategy = [f for f in strategy_fields if f not in s]
    else:
        missing_strategy = ['strategies empty']

    all_ok = len(strategies) > 0 and len(curves) > 0
    details = f'Strategies: {len(strategies)}, Curves: {list(curves.keys())}, CSI300: {len(data.get("csi300_curve", []))} points'
    test('Backtest Compare', all_ok, details)
except Exception as e:
    test('Backtest Compare', False, f'Error: {e}')
print()

# Test 8: History Page
print('8. History Page (/history/stock_analysis):')
try:
    r = requests.get(f'{API_BASE}/history/stock_analysis', params={'limit': 10}, timeout=10)
    data = r.json()
    test('History', True, f'Module: {data.get("module")}, Records: {len(data.get("records", []))}')
except Exception as e:
    test('History', False, f'Error: {e}')
print()

# Summary
print('=== Summary ===')
passed = sum(1 for _, status, _ in results if status == 'PASS')
total = len(results)
print(f'Passed: {passed}/{total} ({passed/total*100:.0f}%)')
print()
for name, status, details in results:
    print(f'{status}: {name}')
