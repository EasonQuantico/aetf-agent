"""模拟个股分析页面的完整流程"""
import sys
import io
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.data.astock.provider import get_data_provider, _clean_code

provider = get_data_provider()

test_inputs = [
    "688981",
    "01810",
    "600036",
    "510300",
    "招商银行",
]

for stock_input in test_inputs:
    print(f"\n{'='*50}")
    print(f"输入: '{stock_input}'")
    print('='*50)

    raw_code = stock_input.strip()
    clean_input = _clean_code(raw_code)
    clean_no_prefix = raw_code.replace("sz", "").replace("sh", "").replace("SZ", "").replace("SH", "").strip()
    is_hk_input = clean_no_prefix.isdigit() and len(clean_no_prefix) == 5

    print(f"  raw_code: '{raw_code}'")
    print(f"  clean_input (zfill6): '{clean_input}'")
    print(f"  is_hk_input: {is_hk_input}")

    quote = provider.get_stock_quote(stock_input)

    if quote:
        print(f"  [OK] 名称: {quote.get('name')}")
        print(f"       代码: {quote.get('code')}")
        print(f"       当前价: {quote.get('current_price')}")
    else:
        print(f"  [FAIL] 未找到 — get_stock_quote 返回空")
        # 尝试按名称匹配 ETF
        try:
            etf_df = provider.get_etf_spot()
            if etf_df is not None and not etf_df.empty:
                name_mask = etf_df["name"].str.contains(stock_input, na=False)
                matched = etf_df[name_mask]
                if not matched.empty:
                    r = matched.iloc[0]
                    print(f"  [ETF名称匹配] {r.get('name')} ({r.get('code')})")
                else:
                    print(f"  [FAIL] ETF 名称匹配也未找到")
        except Exception as e:
            print(f"  [ERR] ETF 搜索异常: {e}")

print("\n" + "="*50)
print("完成")
