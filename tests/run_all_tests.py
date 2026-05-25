"""合并两阶段测试报告为最终完整报告"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_comprehensive import runner, TestResult

# 重新运行所有测试以生成完整报告
from tests.test_comprehensive import (
    test_schema, test_classifier, test_transformer,
    test_rule_based_agents, test_scoring_system,
    test_frontend_rendering, test_config, test_edge_cases,
    test_data_provider,
    test_hybrid_agents, test_llm_client, test_llm_agents, test_portfolio_manager,
)

import asyncio

print("=" * 60)
print("AETF-Agent Full Test Suite")
print("=" * 60)

# Sync tests
sync_tests = [
    ("数据模型", test_schema),
    ("ETF分类", test_classifier),
    ("数据预处理", test_transformer),
    ("规则Agent", test_rule_based_agents),
    ("评分系统", test_scoring_system),
    ("前端渲染", test_frontend_rendering),
    ("配置管理", test_config),
    ("异常边界", test_edge_cases),
    ("数据获取", test_data_provider),
]

for name, test_fn in sync_tests:
    print(f">>> {name}")
    try:
        test_fn()
    except Exception as e:
        runner.record(TestResult(f"{name}整体", name, False, "OK", str(e)[:80], ""))

# Async tests
async def run_async_tests():
    async_tests = [
        ("混合Agent", test_hybrid_agents),
        ("LLM客户端", test_llm_client),
        ("LLM Agent", test_llm_agents),
        ("组合经理", test_portfolio_manager),
    ]
    for name, test_fn in async_tests:
        print(f">>> {name} (async)")
        try:
            await test_fn()
        except Exception as e:
            runner.record(TestResult(f"{name}整体", name, False, "OK", str(e)[:80], ""))

asyncio.run(run_async_tests())

# Generate report
total, passed, failed, dur = runner.summary()
print(f"\n{'='*60}")
print(f"TOTAL: {passed}/{total} PASS, {failed} FAIL, {dur:.1f}s")
print(f"{'='*60}")

report = runner.generate_report()
with open("tests/test_report.md", "w", encoding="utf-8") as f:
    f.write(report)
print(f"Final report: tests/test_report.md")
