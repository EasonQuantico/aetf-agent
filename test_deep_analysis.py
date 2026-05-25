"""测试深度分析和增强前后对比显示"""
import asyncio
import sys
from pathlib import Path

# 添加项目根目录到路径
_PROJECT_ROOT = str(Path(__file__).resolve().parent)
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from core.data.schema import ETFState, BasicInfo, MarketData, ValuationData
from core.agents.hybrid.buffett_agent import BuffettAgent
from core.agents.hybrid.munger_agent import MungerAgent
from core.agents.hybrid.graham_agent import GrahamAgent
from core.agents.hybrid.lynch_agent import LynchAgent

async def test_agents():
    """测试所有混合Agent的深度分析"""
    
    # 创建测试状态
    state = ETFState(
        basic_info=BasicInfo(
            code="510300",
            name="沪深300ETF",
            industry="金融",
            sub_industry="ETF",
            market_cap=100.0,
        ),
        market_data=MarketData(
            current_price=4.5,
            change_pct=2.5,
            volume=1000000,
            amount=4500000,
        ),
        valuation_data=ValuationData(
            pe_ttm=12.5,
            pb=1.2,
            peg=0.8,
        ),
    )
    
    agents = [
        ("Buffett", BuffettAgent()),
        ("Munger", MungerAgent()),
        ("Graham", GrahamAgent()),
        ("Lynch", LynchAgent()),
    ]
    
    print("="*80)
    print("深度分析测试 - 验证增强前后对比")
    print("="*80)
    
    results = {}
    
    for name, agent in agents:
        print(f"\n{'='*80}")
        print(f"测试 {name} Agent")
        print('='*80)
        
        try:
            # 运行分析
            signal = await agent.analyze(state)
            
            print(f"\n信号: {signal.signal}")
            print(f"置信度: {signal.confidence}")
            print(f"\n完整推理过程:")
            print(signal.reasoning)
            
            # 解析 reasoning
            reasoning = signal.reasoning
            rule_analysis = ""
            llm_analysis = ""
            
            if "[规则分析]" in reasoning:
                parts = reasoning.split("[规则分析]")
                if len(parts) > 1:
                    rule_part = parts[1]
                    if "[LLM深度分析]" in rule_part:
                        rule_analysis = rule_part.split("[LLM深度分析]")[0].strip()
                        llm_analysis = rule_part.split("[LLM深度分析]")[1].strip()
                    elif "[LLM增强不可用]" in rule_part:
                        rule_analysis = rule_part.split("[LLM增强不可用]")[0].strip()
                        llm_analysis = ""
                    else:
                        rule_analysis = rule_part.strip()
            
            print(f"\n{'─'*40}")
            print("解析结果:")
            print(f"{'─'*40}")
            print(f"[规则分析] 长度: {len(rule_analysis)} 字符")
            print(f"[LLM深度分析] 长度: {len(llm_analysis)} 字符")
            
            if rule_analysis:
                print(f"\n规则分析内容:")
                print(rule_analysis[:200] + "..." if len(rule_analysis) > 200 else rule_analysis)
            
            if llm_analysis:
                print(f"\nLLM深度分析内容:")
                print(llm_analysis[:200] + "..." if len(llm_analysis) > 200 else llm_analysis)
            else:
                print("\nLLM深度分析: 不可用")
            
            results[name] = {
                "signal": signal.signal,
                "confidence": signal.confidence,
                "rule_analysis": rule_analysis,
                "llm_analysis": llm_analysis,
                "has_llm": bool(llm_analysis),
            }
            
        except Exception as e:
            print(f"测试失败: {e}")
            import traceback
            traceback.print_exc()
            results[name] = {"error": str(e)}
    
    # 汇总
    print(f"\n\n{'='*80}")
    print("测试汇总")
    print('='*80)
    
    for name, result in results.items():
        if "error" in result:
            print(f"{name}: ❌ 错误 - {result['error']}")
        else:
            status = "✅ 有LLM增强" if result["has_llm"] else "⚠️ 无LLM增强"
            print(f"{name}: {status} | 信号: {result['signal']} | 置信度: {result['confidence']:.2%}")

if __name__ == '__main__':
    asyncio.run(test_agents())
