"""预加载模块测试

覆盖 PrefetchStore、PrefetchValidator、PrefetchFetcher 的核心逻辑。
"""

import sys
import io
import tempfile
import shutil
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, MagicMock

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import pandas as pd


# ═══════════════════════════════════════════════════════════
# PrefetchStore 测试
# ═══════════════════════════════════════════════════════════

def test_store_put_get():
    """put + get 内存读写"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    df = pd.DataFrame({"code": ["510300", "512480"], "price": [4.5, 1.2]})
    store.put("test_key", df, source="test")

    result = store.get("test_key")
    assert result is not None, "get 返回 None"
    assert len(result) == 2, f"期望 2 行，实际 {len(result)}"
    assert list(result.columns) == ["code", "price"], "列名不匹配"
    print("[PASS] test_store_put_get")


def test_store_freshness():
    """is_fresh 时间判断"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    df = pd.DataFrame({"a": [1]})
    store.put("fresh_key", df)

    assert store.is_fresh("fresh_key", max_age_seconds=60), "刚写入应为 fresh"
    assert not store.is_fresh("nonexistent_key"), "不存在的 key 不应为 fresh"
    print("[PASS] test_store_freshness")


def test_store_empty_data():
    """空 DataFrame 处理"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    store.put("empty_key", pd.DataFrame())
    assert store.get("empty_key") is None, "空数据不应被存储"

    store.put("none_key", None)
    assert store.get("none_key") is None, "None 不应被存储"
    print("[PASS] test_store_empty_data")


def test_store_metadata():
    """元数据管理"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    df = pd.DataFrame({"x": [1, 2, 3]})
    store.put("meta_test", df, source="unittest")

    meta = store.get_metadata("meta_test")
    assert meta is not None, "元数据不应为 None"
    assert meta["record_count"] == 3, f"记录数应为 3，实际 {meta['record_count']}"
    assert meta["source"] == "unittest", "来源不匹配"
    print("[PASS] test_store_metadata")


def test_store_persistence():
    """save_to_disk + load_from_disk 持久化"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    df = pd.DataFrame({"code": ["000001"], "name": ["平安银行"]})
    store.put("persist_test", df, source="test")

    # 创建新实例，从磁盘加载
    store2 = PrefetchStore()
    store2.load_from_disk()

    loaded = store2.get("persist_test")
    assert loaded is not None, "从磁盘加载失败"
    assert len(loaded) == 1, "加载的数据行数不匹配"
    print("[PASS] test_store_persistence")


def test_store_get_all_keys():
    """get_all_keys 返回所有 key"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    store.put("key_a", pd.DataFrame({"a": [1]}))
    store.put("key_b", pd.DataFrame({"b": [2]}))

    keys = store.get_all_keys()
    assert "key_a" in keys, "key_a 不在列表中"
    assert "key_b" in keys, "key_b 不在列表中"
    print("[PASS] test_store_get_all_keys")


def test_store_today_check():
    """is_already_fetched_today 检查"""
    from core.data.prefetch.store import PrefetchStore

    store = PrefetchStore()
    assert not store.is_already_fetched_today(), "初始状态不应已预加载"

    today = datetime.now().strftime("%Y-%m-%d")
    store.set_fetch_meta(today, "success")
    assert store.is_already_fetched_today(), "设置 success 后应为已预加载"

    store.set_fetch_meta(today, "partial_failure")
    assert not store.is_already_fetched_today(), "partial_failure 不应为已预加载"
    print("[PASS] test_store_today_check")


# ═══════════════════════════════════════════════════════════
# PrefetchValidator 测试
# ═══════════════════════════════════════════════════════════

def test_validator_all_pass():
    """全部数据完整的验证通过"""
    from core.data.prefetch.store import PrefetchStore
    from core.data.prefetch.validator import PrefetchValidator

    store = PrefetchStore()

    # 构造完整的测试数据
    store.put("etf_spot", pd.DataFrame({
        "code": [f"{i:06d}" for i in range(200)],
        "name": [f"ETF{i}" for i in range(200)],
        "current_price": [1.0 + i * 0.01 for i in range(200)],
    }), source="test")

    store.put("stock_quotes", pd.DataFrame({
        "代码": [f"{i:06d}" for i in range(5000)],
        "最新价": [10.0 + i * 0.01 for i in range(5000)],
    }), source="test")

    store.put("stock_fund_flow", pd.DataFrame({
        "股票代码": [f"{i:06d}" for i in range(2000)],
        "净额": [1000000] * 2000,
    }), source="test")

    store.put("northbound_flow", pd.DataFrame({
        "date": ["2026-05-28"], "net_flow": [1e9],
    }), source="test")

    store.put("sector_fund_flow", pd.DataFrame({
        "行业": [f"行业{i}" for i in range(30)],
    }), source="test")

    store.put("industry_sectors", pd.DataFrame({
        "板块名称": [f"行业{i}" for i in range(30)],
    }), source="test")

    store.put("concept_sectors", pd.DataFrame({
        "板块名称": [f"概念{i}" for i in range(100)],
    }), source="test")

    store.put("cailian_news", pd.DataFrame({
        "标题": ["新闻标题1", "新闻标题2"],
    }), source="test")

    # ETF 历史 K 线（模拟 60 只内置 ETF）
    from core.data.astock.provider import _BUILTIN_ETF_POOL
    codes = list({etf["code"] for etf in _BUILTIN_ETF_POOL})
    for code in codes:
        store.put(f"etf_hist_{code}", pd.DataFrame({
            "date": pd.date_range("2025-01-01", periods=200),
            "close": [100.0] * 200,
        }), source="test")

    # 指数历史
    for sym in ["000300", "000905", "399006"]:
        store.put(f"index_hist_{sym}", pd.DataFrame({
            "date": pd.date_range("2025-01-01", periods=300),
            "close": [4000.0] * 300,
        }), source="test")

    validator = PrefetchValidator(store)
    report = validator.validate_all()

    assert report.overall_passed, f"验证应全部通过，失败项: {report.failed_checks}"
    assert report.passed_checks == report.total_checks, "通过数应等于总数"
    print(f"[PASS] test_validator_all_pass ({report.passed_checks}/{report.total_checks})")


def test_validator_missing_data():
    """某项数据为空的验证失败"""
    from core.data.prefetch.store import PrefetchStore
    from core.data.prefetch.validator import PrefetchValidator

    store = PrefetchStore()
    store.clear()  # 清空磁盘残留数据
    # 不放入任何数据

    validator = PrefetchValidator(store)
    report = validator.validate_all()

    assert not report.overall_passed, "空数据应验证失败"
    assert report.passed_checks < report.total_checks, "应有失败项"
    print(f"[PASS] test_validator_missing_data ({report.passed_checks}/{report.total_checks} passed)")


def test_validator_insufficient_records():
    """记录数不足的验证失败"""
    from core.data.prefetch.store import PrefetchStore
    from core.data.prefetch.validator import PrefetchValidator

    store = PrefetchStore()
    # ETF 行情只有 10 条（要求 100+）
    store.put("etf_spot", pd.DataFrame({
        "code": ["000001"] * 10,
        "name": ["test"] * 10,
    }), source="test")

    validator = PrefetchValidator(store)
    result = validator.check_etf_spot()
    assert not result.passed, "10 条记录应不足"
    assert result.record_count == 10
    print("[PASS] test_validator_insufficient_records")


# ═══════════════════════════════════════════════════════════
# PrefetchFetcher 测试
# ═══════════════════════════════════════════════════════════

def test_fetcher_skip_today():
    """重复执行保护"""
    from core.data.prefetch.store import PrefetchStore
    from core.data.prefetch.fetcher import PrefetchFetcher

    store = PrefetchStore()
    today = datetime.now().strftime("%Y-%m-%d")
    store.set_fetch_meta(today, "success")

    fetcher = PrefetchFetcher(store)
    result = fetcher.fetch_all()

    assert result["status"] == "skipped", f"应跳过，实际: {result['status']}"
    print("[PASS] test_fetcher_skip_today")


def test_fetcher_skip_non_trading_day():
    """非交易日跳过"""
    from core.data.prefetch.store import PrefetchStore
    from core.data.prefetch.fetcher import PrefetchFetcher

    store = PrefetchStore()
    fetcher = PrefetchFetcher(store)

    # Mock _is_trading_day 返回 False
    with patch.object(fetcher, "_is_trading_day", return_value=False):
        result = fetcher.fetch_all()

    assert result["status"] == "skipped", f"应跳过，实际: {result['status']}"
    assert result["reason"] == "non_trading_day"
    print("[PASS] test_fetcher_skip_non_trading_day")


# ═══════════════════════════════════════════════════════════
# Provider 集成测试
# ═══════════════════════════════════════════════════════════

def test_provider_prefetch_integration():
    """Provider 优先读预加载缓存"""
    from core.data.prefetch.store import PrefetchStore, get_prefetch_store
    from core.data.astock.provider import get_data_provider

    # 准备预加载数据
    store = get_prefetch_store()
    store.put("etf_spot", pd.DataFrame({
        "代码": ["510300"],
        "名称": ["沪深300ETF"],
        "最新价": [4.5],
        "涨跌幅": [0.5],
    }), source="test")

    provider = get_data_provider()
    result = provider.get_etf_spot()

    assert result is not None, "get_etf_spot 不应返回 None"
    assert not result.empty, "get_etf_spot 不应返回空 DataFrame"

    # 清理
    store.clear()
    print("[PASS] test_provider_prefetch_integration")


# ═══════════════════════════════════════════════════════════
# 运行所有测试
# ═══════════════════════════════════════════════════════════

def main():
    tests = [
        # Store 测试
        test_store_put_get,
        test_store_freshness,
        test_store_empty_data,
        test_store_metadata,
        test_store_persistence,
        test_store_get_all_keys,
        test_store_today_check,
        # Validator 测试
        test_validator_all_pass,
        test_validator_missing_data,
        test_validator_insufficient_records,
        # Fetcher 测试
        test_fetcher_skip_today,
        test_fetcher_skip_non_trading_day,
        # 集成测试
        test_provider_prefetch_integration,
    ]

    passed = 0
    failed = 0
    errors = []

    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            failed += 1
            errors.append((test_fn.__name__, str(e)))
            print(f"[FAIL] {test_fn.__name__}: {e}")

    print(f"\n{'=' * 50}")
    print(f"预加载模块测试结果: {passed}/{passed + failed} 通过")
    if errors:
        print(f"失败项:")
        for name, err in errors:
            print(f"  - {name}: {err}")
    print(f"{'=' * 50}")

    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)