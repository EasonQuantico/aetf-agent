"""测试股票行情获取功能"""

import sys
import io
from pathlib import Path

# 设置输出编码
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.data.astock.provider import get_data_provider


def test_stock_quote():
    """测试股票行情获取"""
    provider = get_data_provider()
    
    test_cases = [
        ("688981", "中芯国际（科创板）"),
        ("01810", "小米集团-W（港股）"),
        ("600036", "招商银行（A股主板）"),
        ("510300", "沪深300ETF"),
    ]
    
    results = []
    
    for code, desc in test_cases:
        print(f"\n{'='*50}")
        print(f"测试: {desc} - 代码: {code}")
        print('='*50)
        
        try:
            quote = provider.get_stock_quote(code)
            
            if quote:
                print(f"[OK] 获取成功!")
                print(f"  代码: {quote.get('code')}")
                print(f"  名称: {quote.get('name')}")
                print(f"  当前价: {quote.get('current_price')}")
                print(f"  涨跌幅: {quote.get('change_pct')}%")
                results.append((code, desc, "PASS", ""))
            else:
                print(f"[FAIL] 获取失败 - 返回空数据")
                results.append((code, desc, "FAIL", "返回空数据"))
                
        except Exception as e:
            print(f"[FAIL] 获取异常: {e}")
            results.append((code, desc, "FAIL", str(e)))
    
    # 汇总
    print(f"\n{'='*50}")
    print("测试结果汇总")
    print('='*50)
    
    passed = sum(1 for _, _, status, _ in results if status == "PASS")
    failed = sum(1 for _, _, status, _ in results if status == "FAIL")
    
    for code, desc, status, error in results:
        tag = "[OK]" if status == "PASS" else "[FAIL]"
        print(f"{tag} {desc} ({code}): {status} {error}")
    
    print(f"\n通过: {passed}/{len(results)}")
    
    return failed == 0


if __name__ == "__main__":
    success = test_stock_quote()
    sys.exit(0 if success else 1)
