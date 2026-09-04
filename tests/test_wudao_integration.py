"""
悟道 MCP 集成测试脚本

用于验证悟道 MCP 客户端和混合数据提供者的功能。
"""

import os
import sys

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()


def test_wudao_client():
    """测试悟道 MCP 客户端"""
    print("=" * 60)
    print("测试悟道 MCP 客户端")
    print("=" * 60)
    
    try:
        from core.data.wudao.client import WudaoMCPClient
        
        # 检查 API Key
        api_key = os.getenv("WUDAO_API_KEY")
        if not api_key:
            print("❌ WUDAO_API_KEY 未配置")
            print("   请在 .env 文件中配置 WUDAO_API_KEY")
            return False
        
        # 安全: 仅回显前4位与总长度, 不输出可复原的密钥片段
        print(f"✓ WUDAO_API_KEY 已配置: {api_key[:4]}{'*' * 8} (共 {len(api_key)} 位)")
        
        # 创建客户端
        client = WudaoMCPClient(api_key=api_key)
        print(f"✓ 客户端创建成功")
        print(f"  Base URL: {client.base_url}")
        
        # 测试工具列表
        print("\n测试获取工具列表...")
        tools = client.list_tools()
        if tools:
            print(f"✓ 获取到 {len(tools)} 个工具")
            print(f"  前5个工具: {[t.get('name') for t in tools[:5]]}")
        else:
            print("⚠ 未获取到工具列表")
        
        # 测试股票搜索
        print("\n测试股票搜索...")
        df = client.stock_search("招商银行")
        if not df.empty:
            print(f"✓ 搜索成功，返回 {len(df)} 条记录")
            print(df.head())
        else:
            print("⚠ 搜索返回空结果")
        
        # 测试K线获取
        print("\n测试K线获取...")
        df = client.kline("600036", days=5)
        if not df.empty:
            print(f"✓ K线获取成功，返回 {len(df)} 条记录")
            print(df.head())
        else:
            print("⚠ K线返回空结果")
        
        # 测试涨停梯队
        print("\n测试涨停梯队...")
        df = client.limit_up_ladder()
        if not df.empty:
            print(f"✓ 涨停梯队获取成功，返回 {len(df)} 条记录")
            print(df.head())
        else:
            print("⚠ 涨停梯队返回空结果（可能非交易时间）")
        
        client.close()
        print("\n✓ 悟道 MCP 客户端测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_hybrid_provider():
    """测试混合数据提供者"""
    print("\n" + "=" * 60)
    print("测试混合数据提供者")
    print("=" * 60)
    
    try:
        from core.data.hybrid_provider import HybridDataProvider
        
        # 创建提供者
        provider = HybridDataProvider()
        print(f"✓ 混合数据提供者创建成功")
        print(f"  悟道 MCP 启用: {provider.is_wudao_enabled}")
        
        # 测试获取行情
        print("\n测试获取个股行情...")
        quote = provider.get_stock_quote("600036")
        if quote:
            print(f"✓ 行情获取成功")
            print(f"  股票: {quote.get('name', 'N/A')}")
            print(f"  价格: {quote.get('current_price', 'N/A')}")
        else:
            print("⚠ 行情获取失败")
        
        # 测试获取K线
        print("\n测试获取K线数据...")
        df = provider.get_stock_hist("600036", days=5)
        if not df.empty:
            print(f"✓ K线获取成功，返回 {len(df)} 条记录")
        else:
            print("⚠ K线获取失败")
        
        # 测试悟道独有功能（如果启用）
        if provider.is_wudao_enabled:
            print("\n测试悟道独有功能...")
            
            # 涨停梯队
            df = provider.get_limit_up_ladder()
            if not df.empty:
                print(f"✓ 涨停梯队: {len(df)} 条")
            else:
                print("⚠ 涨停梯队为空")
            
            # 板块轮动
            df = provider.get_sector_analysis()
            if not df.empty:
                print(f"✓ 板块轮动: {len(df)} 条")
            else:
                print("⚠ 板块轮动为空")
        
        provider.close()
        print("\n✓ 混合数据提供者测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_api_import():
    """测试 API 路由导入"""
    print("\n" + "=" * 60)
    print("测试 API 路由导入")
    print("=" * 60)
    
    try:
        from app.api.wudao import router
        print(f"✓ 悟道 API 路由导入成功")
        print(f"  路由前缀: {router.prefix}")
        print(f"  路由数量: {len(router.routes)}")
        
        # 列出部分路由
        print("\n部分路由:")
        for route in router.routes[:10]:
            if hasattr(route, 'path') and hasattr(route, 'methods'):
                print(f"  {route.methods} {router.prefix}{route.path}")
        
        print("\n✓ API 路由测试完成")
        return True
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主测试函数"""
    print("AETF-Agent 悟道 MCP 集成测试")
    print("=" * 60)
    
    results = []
    
    # 测试悟道客户端
    results.append(("悟道 MCP 客户端", test_wudao_client()))
    
    # 测试混合提供者
    results.append(("混合数据提供者", test_hybrid_provider()))
    
    # 测试 API 导入
    results.append(("API 路由", test_api_import()))
    
    # 汇总结果
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    for name, result in results:
        status = "✓ 通过" if result else "❌ 失败"
        print(f"{name}: {status}")
    
    all_passed = all(r for _, r in results)
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有测试通过！")
    else:
        print("⚠ 部分测试失败，请检查配置")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
