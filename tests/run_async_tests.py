"""运行异步测试"""
import sys, os, asyncio, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_comprehensive import runner, TestResult

from tests.test_comprehensive import (
    test_hybrid_agents, test_llm_client, test_llm_agents, test_portfolio_manager,
)

async def run_async():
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
            print(f"    ERROR: {e}")
            runner.record(TestResult(f"{name}整体", name, False, "OK", str(e)[:80], traceback.format_exc()))

    total, passed, failed, dur = runner.summary()
    print(f"\nAll tests: {passed}/{total} PASS, {failed} FAIL, {dur:.1f}s")

    # Generate final report
    report = runner.generate_report()
    with open("tests/test_report.md", "w", encoding="utf-8") as f:
        f.write(report)
    print("Final report saved to tests/test_report.md")

asyncio.run(run_async())
