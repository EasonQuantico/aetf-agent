"""运行同步测试"""
import sys, os, time, traceback
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tests.test_comprehensive import runner, TestResult

from tests.test_comprehensive import (
    test_schema, test_classifier, test_transformer,
    test_rule_based_agents, test_scoring_system,
    test_frontend_rendering, test_config, test_edge_cases,
    test_data_provider,
)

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
        print(f"    ERROR: {e}")
        runner.record(TestResult(f"{name}整体", name, False, "OK", str(e)[:80], traceback.format_exc()))

total, passed, failed, dur = runner.summary()
print(f"\nSync tests: {passed}/{total} PASS, {failed} FAIL, {dur:.1f}s")

# Save partial results
report = runner.generate_report()
with open("tests/test_report_sync.md", "w", encoding="utf-8") as f:
    f.write(report)
print("Sync report saved to tests/test_report_sync.md")
