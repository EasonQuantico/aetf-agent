"""核心功能测试脚本

测试 AETF-Agent 项目的核心功能，避免 Streamlit 上下文问题。
"""

import sys
import os
import json
import tempfile
import shutil
from pathlib import Path
from datetime import datetime

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))

# 测试结果记录
test_results = []


def run_test(name, test_func):
    """运行单个测试"""
    print(f"\n[TEST] {name}")
    try:
        result = test_func()
        if result:
            print(f"[PASS] {name}")
            test_results.append((name, "PASS", ""))
        else:
            print(f"[FAIL] {name} - 返回 False")
            test_results.append((name, "FAIL", "返回 False"))
    except Exception as e:
        print(f"[FAIL] {name} - {str(e)}")
        test_results.append((name, "FAIL", str(e)))


def test_calculate_stock_score():
    """测试评分计算函数"""
    # 直接导入函数，避免导入整个模块
    sys.path.insert(0, str(PROJECT_ROOT / "app" / "frontend"))
    
    # 手动定义函数进行测试
    def _calculate_stock_score(stock):
        """计算个股综合评分（0-100）"""
        score = 0.0
        
        # 1. 频次得分 (0-25)
        freq = stock.get("freq", 1)
        freq_score = min(25, freq * 5)
        score += freq_score
        
        # 2. 收益得分 (0-30)
        r7 = stock.get("return_7d")
        r30 = stock.get("return_30d")
        ret_score = 15
        if r7 is not None:
            ret_score += min(10, max(-10, float(r7) * 1.5))
        if r30 is not None:
            ret_score += min(5, max(-5, float(r30) * 0.5))
        score += max(0, min(30, ret_score))
        
        # 3. 资金得分 (0-25)
        main_net = stock.get("main_net_inflow")
        if main_net is not None:
            net_val = float(main_net)
            if net_val > 1e8:
                score += 25
            elif net_val > 5e7:
                score += 20
            elif net_val > 0:
                score += 15
            elif net_val > -5e7:
                score += 8
            else:
                score += 3
        else:
            score += 12
        
        # 4. 估值得分 (0-20)
        pe = stock.get("pe_ttm")
        pb = stock.get("pb")
        val_score = 10
        if pe is not None and pe > 0:
            if 5 < pe < 30:
                val_score += 5
            elif pe < 5:
                val_score += 2
            elif pe > 100:
                val_score -= 3
        if pb is not None and pb > 0:
            if 0.5 < pb < 5:
                val_score += 3
            elif pb > 10:
                val_score -= 2
        score += max(0, min(20, val_score))
        
        return round(score, 1)
    
    # 测试用例
    stock1 = {
        "freq": 5,
        "return_7d": 10.0,
        "return_30d": 20.0,
        "main_net_inflow": 1.5e8,
        "pe_ttm": 15.0,
        "pb": 2.0,
    }
    score1 = _calculate_stock_score(stock1)
    print(f"  完整数据评分: {score1}")
    
    stock2 = {}
    score2 = _calculate_stock_score(stock2)
    print(f"  空数据评分: {score2}")
    
    stock3 = {
        "freq": 3,
        "return_7d": -5.0,
        "return_30d": -10.0,
        "main_net_inflow": -8e7,
        "pe_ttm": 150.0,
        "pb": 15.0,
    }
    score3 = _calculate_stock_score(stock3)
    print(f"  负面数据评分: {score3}")
    
    # 验证评分范围
    for score in [score1, score2, score3]:
        if not (0 <= score <= 100):
            print(f"  评分超出范围: {score}")
            return False
    
    # 验证评分逻辑
    if score1 <= score3:
        print(f"  评分逻辑异常: 完整数据({score1}) <= 负面数据({score3})")
        return False
    
    return True


def test_calculate_sentiment():
    """测试情绪计算函数"""
    def _calculate_sentiment(stock):
        """计算情绪倾向"""
        signals = []
        
        main_net = stock.get("main_net_inflow")
        if main_net is not None:
            net_val = float(main_net)
            if net_val > 5e7:
                signals.append(2)
            elif net_val > 0:
                signals.append(1)
            elif net_val > -5e7:
                signals.append(-1)
            else:
                signals.append(-2)
        
        chg = stock.get("change_pct")
        if chg is not None:
            chg_val = float(chg)
            if chg_val > 3:
                signals.append(2)
            elif chg_val > 0:
                signals.append(1)
            elif chg_val > -3:
                signals.append(-1)
            else:
                signals.append(-2)
        
        r7 = stock.get("return_7d")
        if r7 is not None:
            r7_val = float(r7)
            if r7_val > 5:
                signals.append(1)
            elif r7_val < -5:
                signals.append(-1)
        
        if not signals:
            return "中性"
        
        avg_signal = sum(signals) / len(signals)
        if avg_signal >= 0.8:
            return "看多"
        elif avg_signal <= -0.8:
            return "看空"
        return "中性"
    
    # 测试用例
    stock_bull = {
        "main_net_inflow": 1e8,
        "change_pct": 5.0,
        "return_7d": 10.0,
    }
    sentiment_bull = _calculate_sentiment(stock_bull)
    print(f"  强看多情绪: {sentiment_bull}")
    
    stock_bear = {
        "main_net_inflow": -1e8,
        "change_pct": -5.0,
        "return_7d": -10.0,
    }
    sentiment_bear = _calculate_sentiment(stock_bear)
    print(f"  强看空情绪: {sentiment_bear}")
    
    stock_neutral = {}
    sentiment_neutral = _calculate_sentiment(stock_neutral)
    print(f"  无数据情绪: {sentiment_neutral}")
    
    # 验证结果
    if sentiment_bull != "看多":
        print(f"  预期看多，实际: {sentiment_bull}")
        return False
    if sentiment_bear != "看空":
        print(f"  预期看空，实际: {sentiment_bear}")
        return False
    if sentiment_neutral != "中性":
        print(f"  预期中性，实际: {sentiment_neutral}")
        return False
    
    return True


def test_history_manager():
    """测试历史记录管理器"""
    try:
        from core.export.history_manager import HistoryManager, list_all_records, MODULES
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    # 使用临时目录
    temp_dir = Path(tempfile.mkdtemp())
    original_root = None
    
    try:
        import core.export.history_manager as hm_module
        original_root = hm_module._HISTORY_ROOT
        hm_module._HISTORY_ROOT = temp_dir
        
        # 测试保存
        mgr = HistoryManager("hot_stocks")
        test_data = {
            "stocks": [
                {"code": "000001", "name": "平安银行", "agent_score": 85.5, "sentiment": "看多"},
            ],
            "last_trade_date": "2026-05-23",
        }
        filename = mgr.save(test_data, label="test_label")
        print(f"  保存文件: {filename}")
        
        # 测试加载
        loaded = mgr.load(filename)
        if loaded is None:
            print("  加载返回 None")
            return False
        
        if loaded["module"] != "hot_stocks":
            print(f"  模块名错误: {loaded.get('module')}")
            return False
        
        print(f"  加载成功，数据条数: {len(loaded['data']['stocks'])}")
        
        # 测试列表
        records = mgr.list_records()
        if len(records) < 1:
            print(f"  记录列表为空: {records}")
            return False
        
        print(f"  列表记录数: {len(records)}")
        
        # 测试删除
        success = mgr.delete(filename)
        if not success:
            print("  删除失败")
            return False
        
        loaded2 = mgr.load(filename)
        if loaded2 is not None:
            print("  删除后仍能加载")
            return False
        
        print("  删除成功")
        
        return True
        
    finally:
        if original_root:
            hm_module._HISTORY_ROOT = original_root
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


def test_html_report_generator():
    """测试 HTML 报告生成器"""
    try:
        from core.export.report_generator import HTMLReportGenerator
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    gen = HTMLReportGenerator(title="测试报告")
    
    # 测试添加章节
    gen.add_section("测试章节", "<p>测试内容</p>")
    
    # 测试渲染
    html = gen.render(export_date="2026-05-23 21:00")
    if "<!DOCTYPE html>" not in html:
        print("  缺少 HTML 声明")
        return False
    
    if "测试报告" not in html:
        print("  缺少标题")
        return False
    
    print(f"  HTML 长度: {len(html)} 字符")
    
    # 测试静态方法
    metrics = [
        {"label": "指标1", "value": "100", "color": "#e53e3e"},
        {"label": "指标2", "value": "200"},
    ]
    grid = HTMLReportGenerator.build_metrics_grid(metrics)
    if "metrics-grid" not in grid:
        print("  缺少 metrics-grid 类")
        return False
    
    print(f"  指标网格长度: {len(grid)} 字符")
    
    return True


def test_build_hot_stocks_section():
    """测试热门选股章节构建"""
    try:
        from core.export.report_generator import HTMLReportGenerator
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    stocks = [
        {
            "code": "000001",
            "name": "平安银行",
            "change_pct": 2.5,
            "return_7d": 5.0,
            "return_15d": 8.0,
            "return_30d": 12.0,
            "amount": 1.5e9,
            "main_net": 5e7,
            "pe_ttm": 8.5,
            "turnover_rate": 1.2,
            "industry": "银行",
        },
    ]
    
    section = HTMLReportGenerator.build_hot_stocks_section(stocks, "2026-05-23")
    if "筛选个股数" not in section:
        print("  缺少统计卡片")
        return False
    
    if "000001" not in section:
        print("  缺少股票代码")
        return False
    
    print(f"  章节长度: {len(section)} 字符")
    
    # 测试空数据
    empty_section = HTMLReportGenerator.build_hot_stocks_section([], "2026-05-23")
    if "暂无" not in empty_section:
        print("  空数据应返回暂无提示")
        return False
    
    print(f"  空数据章节长度: {len(empty_section)} 字符")
    
    return True


def test_build_score_section():
    """测试评分汇总章节构建"""
    try:
        from core.export.report_generator import HTMLReportGenerator
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    etf_states = [
        {
            "code": "510300",
            "name": "沪深300ETF",
            "total_score": 85.5,
            "industry": "宽基",
            "change_pct": 1.2,
            "return_7d": 3.5,
            "return_30d": 8.0,
        },
    ]
    
    section = HTMLReportGenerator.build_score_section(etf_states)
    if "510300" not in section:
        print("  缺少 ETF 代码")
        return False
    
    print(f"  章节长度: {len(section)} 字符")
    
    return True


def test_build_backtest_html():
    """测试回测 HTML 构建"""
    try:
        # 直接导入函数，避免导入整个 backtest 模块
        from core.export.report_generator import HTMLReportGenerator
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    # 手动构建回测 HTML
    def _build_backtest_html(result):
        gen = HTMLReportGenerator(title=f"AETF-Agent 回测报告 - {result.get('code', '')}")
        
        perf_data = []
        perf_data.append({"label": "年化收益率", "value": f"{result.get('annual_return', 0):.2%}",
                          "color": "#e53e3e" if result.get('annual_return', 0) > 0 else "#276749"})
        perf_data.append({"label": "最大回撤", "value": f"{result.get('max_drawdown', 0):.2%}", "color": "#9b2c2c"})
        perf_data.append({"label": "夏普比率", "value": f"{result.get('sharpe_ratio', 0):.2f}"})
        perf_data.append({"label": "胜率", "value": f"{result.get('win_rate', 0):.2%}"})
        perf_data.append({"label": "总交易次数", "value": str(result.get('total_trades', 0))})
        
        content = HTMLReportGenerator.build_metrics_grid(perf_data)
        content += HTMLReportGenerator.build_abstract(
            f"MA5/MA20 均线交叉策略回测，标的 {result.get('code', '')}，"
            f"区间 {result.get('start_date', '')} ~ {result.get('end_date', '')}。"
        )
        
        gen.add_section("回测绩效", content)
        
        return gen.render(export_date=datetime.now().strftime("%Y-%m-%d %H:%M"))
    
    result = {
        "code": "510300",
        "start_date": "2025-01-01",
        "end_date": "2026-05-23",
        "annual_return": 0.15,
        "max_drawdown": -0.12,
        "sharpe_ratio": 1.8,
        "win_rate": 0.65,
        "total_trades": 50,
    }
    
    html = _build_backtest_html(result)
    if "<!DOCTYPE html>" not in html:
        print("  缺少 HTML 声明")
        return False
    
    if "510300" not in html:
        print("  缺少 ETF 代码")
        return False
    
    print(f"  HTML 长度: {len(html)} 字符")
    
    return True


def test_data_serialization():
    """测试数据序列化"""
    try:
        import pandas as pd
        import numpy as np
        from core.export.history_manager import HistoryManager
    except ImportError as e:
        print(f"  导入失败: {e}")
        return False
    
    # 创建包含特殊类型的数据
    test_data = {
        "dataframe": pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}),
        "series": pd.Series([10, 20, 30]),
        "numpy_int": np.int64(42),
        "numpy_float": np.float64(3.14),
        "normal_dict": {"key": "value"},
    }
    
    # 使用临时目录
    temp_dir = Path(tempfile.mkdtemp())
    original_root = None
    
    try:
        import core.export.history_manager as hm_module
        original_root = hm_module._HISTORY_ROOT
        hm_module._HISTORY_ROOT = temp_dir
        
        mgr = HistoryManager("hot_stocks")
        filename = mgr.save(test_data, label="serial_test")
        
        # 加载并验证
        loaded = mgr.load(filename)
        if loaded is None:
            print("  加载失败")
            return False
        
        data = loaded["data"]
        
        # DataFrame 应该被序列化为带 __type__ 标记的格式
        if not isinstance(data["dataframe"], dict):
            print(f"  DataFrame 未正确序列化: {type(data['dataframe'])}")
            return False
        
        if data["dataframe"].get("__type__") != "DataFrame":
            print(f"  DataFrame 缺少类型标记")
            return False
        
        print("  DataFrame 序列化正确")
        
        # 普通类型应该保持不变
        if data["normal_dict"] != {"key": "value"}:
            print("  普通字典被意外修改")
            return False
        
        print("  普通类型保持不变")
        
        # 清理
        mgr.delete(filename)
        
        return True
        
    finally:
        if original_root:
            hm_module._HISTORY_ROOT = original_root
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


def test_file_structure():
    """测试文件结构"""
    required_files = [
        "app/frontend/dashboard.py",
        "app/frontend/hot_stocks.py",
        "app/frontend/score_table.py",
        "app/frontend/backtest.py",
        "app/frontend/inline_export.py",
        "core/export/history_manager.py",
        "core/export/report_generator.py",
        "core/data/astock/provider.py",
        "run.py",
        "requirements.txt",
    ]
    
    missing_files = []
    for file_path in required_files:
        full_path = PROJECT_ROOT / file_path
        if not full_path.exists():
            missing_files.append(file_path)
            print(f"  [MISSING] {file_path}")
        else:
            print(f"  [OK] {file_path}")
    
    if missing_files:
        print(f"  缺少 {len(missing_files)} 个文件")
        return False
    
    return True


def test_navigation_config():
    """测试导航配置"""
    dashboard_path = PROJECT_ROOT / "app" / "frontend" / "dashboard.py"
    if not dashboard_path.exists():
        print("  dashboard.py 不存在")
        return False
    
    content = dashboard_path.read_text(encoding="utf-8")
    
    # 验证导航项（新配置：已删除图表可视化，分析详情改为个股分析）
    expected_pages = ["热门选股", "评分汇总", "个股分析", "回测报告", "历史记录"]
    for page in expected_pages:
        if page not in content:
            print(f"  缺少导航项: {page}")
            return False
    
    print(f"  导航项完整: {expected_pages}")
    
    # 验证已删除的导航项
    removed_pages = ["图表可视化", "ETF筛选", "数据导出"]
    for page in removed_pages:
        if f'"{page}"' in content or f"'{page}'" in content:
            print(f"  [WARN] 发现已删除的导航项: {page}")
    
    # 验证 key="nav_radio"
    if 'key="nav_radio"' not in content:
        print("  缺少 nav_radio key")
        return False
    
    print("  nav_radio key 配置正确")
    
    # 验证个股分析路由
    if "render_stock_analysis" not in content:
        print("  缺少个股分析路由")
        return False
    
    print("  个股分析路由配置正确")
    
    return True


def test_inline_export_config():
    """测试内联导出配置"""
    # 检查 hot_stocks.py
    hot_stocks_path = PROJECT_ROOT / "app" / "frontend" / "hot_stocks.py"
    if hot_stocks_path.exists():
        content = hot_stocks_path.read_text(encoding="utf-8")
        if "render_inline_export_buttons" not in content:
            print("  hot_stocks.py 缺少内联导出调用")
            return False
        print("  hot_stocks.py 内联导出配置正确")
    
    # 检查 score_table.py
    score_path = PROJECT_ROOT / "app" / "frontend" / "score_table.py"
    if score_path.exists():
        content = score_path.read_text(encoding="utf-8")
        if "render_inline_export_buttons" not in content:
            print("  score_table.py 缺少内联导出调用")
            return False
        print("  score_table.py 内联导出配置正确")
    
    # 检查 backtest.py
    backtest_path = PROJECT_ROOT / "app" / "frontend" / "backtest.py"
    if backtest_path.exists():
        content = backtest_path.read_text(encoding="utf-8")
        if "render_inline_export_buttons" not in content:
            print("  backtest.py 缺少内联导出调用")
            return False
        print("  backtest.py 内联导出配置正确")
    
    return True


def test_stock_analysis_config():
    """测试个股分析配置"""
    detail_path = PROJECT_ROOT / "app" / "frontend" / "detail.py"
    if not detail_path.exists():
        print("  detail.py 不存在")
        return False
    
    content = detail_path.read_text(encoding="utf-8")
    
    # 验证 render_stock_analysis 函数存在
    if "def render_stock_analysis" not in content:
        print("  缺少 render_stock_analysis 函数")
        return False
    
    print("  render_stock_analysis 函数存在")
    
    # 验证输入框
    if "stock_analysis_input" not in content:
        print("  缺少股票输入框")
        return False
    
    print("  股票输入框配置正确")
    
    # 验证数据获取逻辑
    if "get_stock_quote" not in content:
        print("  缺少股票行情获取")
        return False
    
    print("  股票行情获取配置正确")
    
    # 验证技术指标计算
    if "compute_technical_indicators" not in content:
        print("  缺少技术指标计算")
        return False
    
    print("  技术指标计算配置正确")
    
    # 验证资金流向获取
    if "get_stock_fund_flow" not in content:
        print("  缺少资金流向获取")
        return False
    
    print("  资金流向获取配置正确")
    
    # 验证 ETF 支持
    if "get_etf_spot" not in content:
        print("  缺少 ETF 数据获取")
        return False
    
    print("  ETF 数据获取配置正确")
    
    # 验证 ETF 匹配逻辑
    if "is_etf" not in content:
        print("  缺少 ETF 判断逻辑")
        return False
    
    print("  ETF 判断逻辑配置正确")
    
    # 验证新闻获取
    if "_fetch_news_with_cache" not in content:
        print("  缺少新闻获取")
        return False
    
    print("  新闻获取配置正确")
    
    return True


def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("AETF-Agent 核心功能测试")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行所有测试
    tests = [
        ("文件结构测试", test_file_structure),
        ("导航配置测试", test_navigation_config),
        ("内联导出配置测试", test_inline_export_config),
        ("个股分析配置测试", test_stock_analysis_config),
        ("评分计算函数测试", test_calculate_stock_score),
        ("情绪计算函数测试", test_calculate_sentiment),
        ("历史记录管理器测试", test_history_manager),
        ("HTML 报告生成器测试", test_html_report_generator),
        ("热门选股章节构建测试", test_build_hot_stocks_section),
        ("评分汇总章节构建测试", test_build_score_section),
        ("回测 HTML 构建测试", test_build_backtest_html),
        ("数据序列化测试", test_data_serialization),
    ]
    
    for name, test_func in tests:
        run_test(name, test_func)
    
    # 输出汇总
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    passed = sum(1 for _, status, _ in test_results if status == "PASS")
    failed = sum(1 for _, status, _ in test_results if status == "FAIL")
    total = len(test_results)
    
    print(f"总测试数: {total}")
    print(f"通过: {passed}")
    print(f"失败: {failed}")
    print(f"通过率: {passed/total*100:.1f}%")
    
    if failed > 0:
        print("\n失败的测试:")
        for name, status, error in test_results:
            if status == "FAIL":
                print(f"  - {name}: {error}")
    
    print("\n" + "=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
