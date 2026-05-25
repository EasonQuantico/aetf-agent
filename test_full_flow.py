"""全面的功能测试脚本

测试 AETF-Agent 项目的核心功能，无需启动 Streamlit 应用。
覆盖模块导入、评分计算、情绪计算、历史记录保存/加载、HTML 报告生成等。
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
errors = []


def test_case(name):
    """测试用例装饰器"""
    def decorator(func):
        def wrapper():
            print(f"\n[TEST] {name}")
            try:
                result = func()
                if result:
                    print(f"[PASS] {name}")
                    test_results.append((name, "PASS", ""))
                else:
                    print(f"[FAIL] {name} - 返回 False")
                    test_results.append((name, "FAIL", "返回 False"))
            except Exception as e:
                print(f"[FAIL] {name} - {str(e)}")
                test_results.append((name, "FAIL", str(e)))
                errors.append((name, e))
        return wrapper
    return decorator


@test_case("模块导入测试")
def test_imports():
    """测试所有核心模块是否能正常导入"""
    modules = [
        ('app.frontend.dashboard', 'Dashboard'),
        ('app.frontend.inline_export', 'Inline Export'),
        ('app.frontend.hot_stocks', 'Hot Stocks'),
        ('app.frontend.score_table', 'Score Table'),
        ('app.frontend.backtest', 'Backtest'),
        ('core.export.history_manager', 'History Manager'),
        ('core.export.report_generator', 'Report Generator'),
        ('core.data.astock.provider', 'AStock Provider'),
    ]
    
    all_ok = True
    for module_path, name in modules:
        try:
            __import__(module_path)
            print(f"  [OK] {name}")
        except Exception as e:
            print(f"  [FAIL] {name}: {e}")
            all_ok = False
    
    return all_ok


@test_case("评分计算函数测试")
def test_calculate_stock_score():
    """测试 _calculate_stock_score 函数"""
    from app.frontend.hot_stocks import _calculate_stock_score
    
    # 测试用例 1: 完整数据
    stock1 = {
        "freq": 5,
        "return_7d": 10.0,
        "return_30d": 20.0,
        "main_net_inflow": 1.5e8,  # 1.5亿
        "pe_ttm": 15.0,
        "pb": 2.0,
    }
    score1 = _calculate_stock_score(stock1)
    print(f"  完整数据评分: {score1}")
    assert 0 <= score1 <= 100, f"评分超出范围: {score1}"
    
    # 测试用例 2: 最小数据
    stock2 = {"freq": 1}
    score2 = _calculate_stock_score(stock2)
    print(f"  最小数据评分: {score2}")
    assert 0 <= score2 <= 100, f"评分超出范围: {score2}"
    
    # 测试用例 3: 空数据
    stock3 = {}
    score3 = _calculate_stock_score(stock3)
    print(f"  空数据评分: {score3}")
    assert 0 <= score3 <= 100, f"评分超出范围: {score3}"
    
    # 测试用例 4: 负收益
    stock4 = {
        "freq": 3,
        "return_7d": -5.0,
        "return_30d": -10.0,
        "main_net_inflow": -8e7,  # 流出8000万
        "pe_ttm": 150.0,
        "pb": 15.0,
    }
    score4 = _calculate_stock_score(stock4)
    print(f"  负面数据评分: {score4}")
    assert 0 <= score4 <= 100, f"评分超出范围: {score4}"
    
    # 验证评分逻辑: 高频+高收益+高流入+合理估值 > 低频+负收益+流出+高估值
    assert score1 > score4, f"评分逻辑异常: 完整数据({score1}) <= 负面数据({score4})"
    
    return True


@test_case("情绪计算函数测试")
def test_calculate_sentiment():
    """测试 _calculate_sentiment 函数"""
    from app.frontend.hot_stocks import _calculate_sentiment
    
    # 测试用例 1: 强看多
    stock_bull = {
        "main_net_inflow": 1e8,  # 1亿流入
        "change_pct": 5.0,       # 涨5%
        "return_7d": 10.0,       # 7日涨10%
    }
    sentiment_bull = _calculate_sentiment(stock_bull)
    print(f"  强看多情绪: {sentiment_bull}")
    assert sentiment_bull == "看多", f"预期看多，实际: {sentiment_bull}"
    
    # 测试用例 2: 强看空
    stock_bear = {
        "main_net_inflow": -1e8,  # 1亿流出
        "change_pct": -5.0,       # 跌5%
        "return_7d": -10.0,       # 7日跌10%
    }
    sentiment_bear = _calculate_sentiment(stock_bear)
    print(f"  强看空情绪: {sentiment_bear}")
    assert sentiment_bear == "看空", f"预期看空，实际: {sentiment_bear}"
    
    # 测试用例 3: 中性
    stock_neutral = {
        "main_net_inflow": 1e6,  # 小幅流入
        "change_pct": 0.5,       # 小幅上涨
        "return_7d": 1.0,        # 小幅收益
    }
    sentiment_neutral = _calculate_sentiment(stock_neutral)
    print(f"  中性情绪: {sentiment_neutral}")
    assert sentiment_neutral == "中性", f"预期中性，实际: {sentiment_neutral}"
    
    # 测试用例 4: 无数据
    stock_empty = {}
    sentiment_empty = _calculate_sentiment(stock_empty)
    print(f"  无数据情绪: {sentiment_empty}")
    assert sentiment_empty == "中性", f"预期中性，实际: {sentiment_empty}"
    
    return True


@test_case("历史记录管理器测试")
def test_history_manager():
    """测试 HistoryManager 的保存、加载、列表、删除功能"""
    from core.export.history_manager import HistoryManager, list_all_records, MODULES
    
    # 使用临时目录进行测试
    temp_dir = Path(tempfile.mkdtemp())
    original_root = None
    
    try:
        # 临时替换历史记录根目录
        import core.export.history_manager as hm_module
        original_root = hm_module._HISTORY_ROOT
        hm_module._HISTORY_ROOT = temp_dir
        
        # 测试保存
        mgr = HistoryManager("hot_stocks")
        test_data = {
            "stocks": [
                {"code": "000001", "name": "平安银行", "agent_score": 85.5, "sentiment": "看多"},
                {"code": "600036", "name": "招商银行", "agent_score": 78.2, "sentiment": "中性"},
            ],
            "last_trade_date": "2026-05-23",
        }
        filename = mgr.save(test_data, label="test_label")
        print(f"  保存文件: {filename}")
        assert filename.endswith(".json"), f"文件名格式错误: {filename}"
        
        # 测试加载
        loaded = mgr.load(filename)
        assert loaded is not None, "加载返回 None"
        assert loaded["module"] == "hot_stocks", f"模块名错误: {loaded.get('module')}"
        assert loaded["label"] == "test_label", f"标签错误: {loaded.get('label')}"
        assert len(loaded["data"]["stocks"]) == 2, f"数据条数错误: {len(loaded['data']['stocks'])}"
        print(f"  加载成功，数据条数: {len(loaded['data']['stocks'])}")
        
        # 测试列表
        records = mgr.list_records()
        assert len(records) >= 1, f"记录列表为空: {records}"
        assert records[0]["filename"] == filename, f"文件名不匹配: {records[0]['filename']}"
        print(f"  列表记录数: {len(records)}")
        
        # 测试 list_all_records
        all_records = list_all_records()
        assert "热门选股" in all_records, f"缺少热门选股模块: {list(all_records.keys())}"
        print(f"  全部模块: {list(all_records.keys())}")
        
        # 测试删除
        success = mgr.delete(filename)
        assert success, "删除失败"
        loaded2 = mgr.load(filename)
        assert loaded2 is None, "删除后仍能加载"
        print(f"  删除成功")
        
        # 测试不存在的模块
        try:
            HistoryManager("invalid_module")
            print("  [FAIL] 应该抛出 ValueError")
            return False
        except ValueError:
            print("  无效模块正确抛出 ValueError")
        
        return True
        
    finally:
        # 恢复原始目录
        if original_root:
            hm_module._HISTORY_ROOT = original_root
        # 清理临时目录
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


@test_case("HTML 报告生成器测试")
def test_html_report_generator():
    """测试 HTMLReportGenerator 的基本功能"""
    from core.export.report_generator import HTMLReportGenerator
    
    gen = HTMLReportGenerator(title="测试报告")
    
    # 测试添加章节
    gen.add_section("测试章节", "<p>测试内容</p>")
    
    # 测试渲染
    html = gen.render(export_date="2026-05-23 21:00")
    assert "<!DOCTYPE html>" in html, "缺少 HTML 声明"
    assert "测试报告" in html, "缺少标题"
    assert "测试章节" in html, "缺少章节标题"
    assert "测试内容" in html, "缺少内容"
    print(f"  HTML 长度: {len(html)} 字符")
    
    # 测试静态方法
    metrics = [
        {"label": "指标1", "value": "100", "color": "#e53e3e"},
        {"label": "指标2", "value": "200"},
    ]
    grid = HTMLReportGenerator.build_metrics_grid(metrics)
    assert "metrics-grid" in grid, "缺少 metrics-grid 类"
    assert "指标1" in grid, "缺少指标1"
    print(f"  指标网格长度: {len(grid)} 字符")
    
    # 测试表格
    headers = ["列1", "列2", "列3"]
    rows = [["a", "b", "c"], ["d", "e", "f"]]
    table = HTMLReportGenerator.build_table(headers, rows, highlight_cols={0: "up"})
    assert "<table>" in table, "缺少 table 标签"
    assert "列1" in table, "缺少表头"
    print(f"  表格长度: {len(table)} 字符")
    
    # 测试摘要
    abstract = HTMLReportGenerator.build_abstract("这是一个摘要")
    assert "abstract-box" in abstract, "缺少 abstract-box 类"
    print(f"  摘要长度: {len(abstract)} 字符")
    
    # 测试图表
    chart_option = {
        "title": {"text": "测试图表"},
        "series": [{"type": "pie", "data": []}],
    }
    chart = HTMLReportGenerator.build_chart("test-chart", chart_option)
    assert "test-chart" in chart, "缺少容器 ID"
    assert "echarts" in chart.lower() or "data-chart" in chart, "缺少 ECharts 相关代码"
    print(f"  图表长度: {len(chart)} 字符")
    
    return True


@test_case("热门选股章节构建测试")
def test_build_hot_stocks_section():
    """测试 build_hot_stocks_section 静态方法"""
    from core.export.report_generator import HTMLReportGenerator
    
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
        {
            "code": "600036",
            "name": "招商银行",
            "change_pct": -1.0,
            "return_7d": 3.0,
            "return_15d": 6.0,
            "return_30d": 10.0,
            "amount": 2e9,
            "main_net": -3e7,
            "pe_ttm": 10.0,
            "turnover_rate": 0.8,
            "industry": "银行",
        },
    ]
    
    section = HTMLReportGenerator.build_hot_stocks_section(stocks, "2026-05-23")
    assert "筛选个股数" in section, "缺少统计卡片"
    assert "000001" in section, "缺少股票代码"
    assert "平安银行" in section, "缺少股票名称"
    assert "银行" in section, "缺少行业信息"
    print(f"  章节长度: {len(section)} 字符")
    
    # 测试空数据
    empty_section = HTMLReportGenerator.build_hot_stocks_section([], "2026-05-23")
    assert "暂无" in empty_section, "空数据应返回暂无提示"
    print(f"  空数据章节长度: {len(empty_section)} 字符")
    
    return True


@test_case("评分汇总章节构建测试")
def test_build_score_section():
    """测试 build_score_section 静态方法"""
    from core.export.report_generator import HTMLReportGenerator
    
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
        {
            "code": "510500",
            "name": "中证500ETF",
            "total_score": 72.3,
            "industry": "宽基",
            "change_pct": -0.5,
            "return_7d": 2.0,
            "return_30d": 6.0,
        },
    ]
    
    section = HTMLReportGenerator.build_score_section(etf_states)
    assert "510300" in section, "缺少 ETF 代码"
    assert "沪深300ETF" in section, "缺少 ETF 名称"
    assert "85.5" in section, "缺少评分"
    print(f"  章节长度: {len(section)} 字符")
    
    # 测试空数据
    empty_section = HTMLReportGenerator.build_score_section([])
    assert "暂无" in empty_section, "空数据应返回暂无提示"
    print(f"  空数据章节长度: {len(empty_section)} 字符")
    
    return True


@test_case("回测 HTML 构建测试")
def test_build_backtest_html():
    """测试 _build_backtest_html 函数"""
    from app.frontend.backtest import _build_backtest_html
    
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
    assert "<!DOCTYPE html>" in html, "缺少 HTML 声明"
    assert "510300" in html, "缺少 ETF 代码"
    assert "15.00%" in html or "15%" in html, "缺少年化收益率"
    assert "1.80" in html, "缺少夏普比率"
    print(f"  HTML 长度: {len(html)} 字符")
    
    return True


@test_case("情绪颜色函数测试")
def test_sentiment_color():
    """测试 _sentiment_color 函数"""
    from app.frontend.hot_stocks import _sentiment_color
    
    assert _sentiment_color("看多") == "#38a169", f"看多颜色错误: {_sentiment_color('看多')}"
    assert _sentiment_color("看空") == "#e53e3e", f"看空颜色错误: {_sentiment_color('看空')}"
    assert _sentiment_color("中性") == "#d69e2e", f"中性颜色错误: {_sentiment_color('中性')}"
    assert _sentiment_color("未知") == "#718096", f"未知颜色错误: {_sentiment_color('未知')}"
    print("  所有颜色映射正确")
    
    return True


@test_case("内联导出函数签名测试")
def test_inline_export_signature():
    """测试 render_inline_export_buttons 函数签名是否正确"""
    from app.frontend.inline_export import render_inline_export_buttons
    import inspect
    
    sig = inspect.signature(render_inline_export_buttons)
    params = list(sig.parameters.keys())
    
    required_params = ["module", "data"]
    for param in required_params:
        assert param in params, f"缺少必需参数: {param}"
    
    optional_params = ["html_generator", "html_content", "label", "key_prefix"]
    for param in optional_params:
        assert param in params, f"缺少可选参数: {param}"
    
    print(f"  函数参数: {params}")
    
    return True


@test_case("历史面板函数签名测试")
def test_history_panel_signature():
    """测试 render_history_panel 函数签名是否正确"""
    from app.frontend.inline_export import render_history_panel
    import inspect
    
    sig = inspect.signature(render_history_panel)
    params = list(sig.parameters.keys())
    
    assert "module" in params, f"缺少参数: module"
    print(f"  函数参数: {params}")
    
    return True


@test_case("数据序列化测试")
def test_data_serialization():
    """测试 HistoryManager 的数据序列化功能"""
    import pandas as pd
    import numpy as np
    from core.export.history_manager import HistoryManager
    
    # 创建包含特殊类型的数据
    test_data = {
        "dataframe": pd.DataFrame({"a": [1, 2, 3], "b": [4, 5, 6]}),
        "series": pd.Series([10, 20, 30]),
        "numpy_int": np.int64(42),
        "numpy_float": np.float64(3.14),
        "numpy_array": np.array([1, 2, 3]),
        "normal_dict": {"key": "value"},
        "normal_list": [1, 2, 3],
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
        assert loaded is not None, "加载失败"
        
        data = loaded["data"]
        # DataFrame 应该被序列化为带 __type__ 标记的格式
        assert isinstance(data["dataframe"], dict), f"DataFrame 未正确序列化: {type(data['dataframe'])}"
        assert data["dataframe"].get("__type__") == "DataFrame", f"DataFrame 缺少类型标记"
        print("  DataFrame 序列化正确")
        
        # Series 应该被序列化为带 __type__ 标记的格式
        assert isinstance(data["series"], dict), f"Series 未正确序列化: {type(data['series'])}"
        assert data["series"].get("__type__") == "Series", f"Series 缺少类型标记"
        print("  Series 序列化正确")
        
        # numpy 类型应该被转换为 Python 原生类型
        assert isinstance(data["numpy_int"], (int, float)), f"numpy_int 未正确转换: {type(data['numpy_int'])}"
        assert isinstance(data["numpy_float"], (int, float)), f"numpy_float 未正确转换: {type(data['numpy_float'])}"
        print("  numpy 标量序列化正确")
        
        # 普通类型应该保持不变
        assert data["normal_dict"] == {"key": "value"}, "普通字典被意外修改"
        assert data["normal_list"] == [1, 2, 3], "普通列表被意外修改"
        print("  普通类型保持不变")
        
        # 清理
        mgr.delete(filename)
        
        return True
        
    finally:
        if original_root:
            hm_module._HISTORY_ROOT = original_root
        if temp_dir.exists():
            shutil.rmtree(temp_dir)


@test_case("评分计算边界条件测试")
def test_score_edge_cases():
    """测试评分计算的边界条件"""
    from app.frontend.hot_stocks import _calculate_stock_score
    
    # 测试极端高频
    stock_high_freq = {"freq": 100}
    score = _calculate_stock_score(stock_high_freq)
    assert score <= 100, f"极端高频评分超出100: {score}"
    print(f"  极端高频评分: {score}")
    
    # 测试极端收益
    stock_high_return = {"return_7d": 100.0, "return_30d": 200.0}
    score = _calculate_stock_score(stock_high_return)
    assert score <= 100, f"极端收益评分超出100: {score}"
    print(f"  极端收益评分: {score}")
    
    # 测试极端资金流入
    stock_high_inflow = {"main_net_inflow": 1e10}  # 100亿
    score = _calculate_stock_score(stock_high_inflow)
    assert score <= 100, f"极端流入评分超出100: {score}"
    print(f"  极端流入评分: {score}")
    
    # 测试极端估值
    stock_extreme_val = {"pe_ttm": 1000.0, "pb": 100.0}
    score = _calculate_stock_score(stock_extreme_val)
    assert score >= 0, f"极端估值评分低于0: {score}"
    print(f"  极端估值评分: {score}")
    
    # 测试负估值
    stock_negative = {"pe_ttm": -10.0, "pb": -5.0}
    score = _calculate_stock_score(stock_negative)
    assert score >= 0, f"负估值评分低于0: {score}"
    print(f"  负估值评分: {score}")
    
    return True


@test_case("情绪计算边界条件测试")
def test_sentiment_edge_cases():
    """测试情绪计算的边界条件"""
    from app.frontend.hot_stocks import _calculate_sentiment
    
    # 测试边界值: 刚好超过阈值
    stock_threshold_high = {
        "main_net_inflow": 5e7 + 1,  # 刚超过5000万
        "change_pct": 3.0 + 0.1,     # 刚超过3%
        "return_7d": 5.0 + 0.1,      # 刚超过5%
    }
    sentiment = _calculate_sentiment(stock_threshold_high)
    print(f"  边界高值情绪: {sentiment}")
    
    # 测试边界值: 刚好低于阈值
    stock_threshold_low = {
        "main_net_inflow": -5e7 - 1,  # 刚低于-5000万
        "change_pct": -3.0 - 0.1,     # 刚低于-3%
        "return_7d": -5.0 - 0.1,      # 刚低于-5%
    }
    sentiment = _calculate_sentiment(stock_threshold_low)
    print(f"  边界低值情绪: {sentiment}")
    
    # 测试混合信号
    stock_mixed = {
        "main_net_inflow": 1e8,   # 强看多
        "change_pct": -5.0,       # 强看空
        "return_7d": 10.0,        # 看多
    }
    sentiment = _calculate_sentiment(stock_mixed)
    print(f"  混合信号情绪: {sentiment}")
    
    return True


@test_case("HTML 报告完整渲染测试")
def test_full_html_render():
    """测试完整的 HTML 报告渲染流程"""
    from core.export.report_generator import HTMLReportGenerator
    
    gen = HTMLReportGenerator(title="完整测试报告")
    
    # 添加多个章节
    gen.add_section(
        "热门选股",
        HTMLReportGenerator.build_hot_stocks_section([
            {"code": "000001", "name": "平安银行", "change_pct": 2.5, "industry": "银行"},
        ], "2026-05-23")
    )
    
    gen.add_section(
        "评分汇总",
        HTMLReportGenerator.build_score_section([
            {"code": "510300", "name": "沪深300ETF", "total_score": 85.5},
        ])
    )
    
    gen.add_section(
        "回测绩效",
        HTMLReportGenerator.build_metrics_grid([
            {"label": "年化收益", "value": "15%"},
            {"label": "最大回撤", "value": "-12%"},
        ])
    )
    
    # 渲染完整报告
    html = gen.render(export_date="2026-05-23 21:30")
    
    # 验证报告结构
    assert "<!DOCTYPE html>" in html, "缺少 HTML 声明"
    assert "<head>" in html, "缺少 head 标签"
    assert "<body>" in html, "缺少 body 标签"
    assert "完整测试报告" in html, "缺少标题"
    assert "热门选股" in html, "缺少热门选股章节"
    assert "评分汇总" in html, "缺少评分汇总章节"
    assert "回测绩效" in html, "缺少回测绩效章节"
    assert "2026-05-23" in html, "缺少日期"
    
    # 验证 CSS 和 JS
    assert "<style>" in html, "缺少样式"
    assert "echarts" in html.lower() or "cdn" in html.lower(), "缺少 ECharts 引用"
    
    print(f"  完整报告长度: {len(html)} 字符")
    print(f"  包含章节数: {html.count('section-title')}")
    
    # 保存到临时文件验证可写性
    temp_file = Path(tempfile.mktemp(suffix=".html"))
    try:
        temp_file.write_text(html, encoding="utf-8")
        assert temp_file.exists(), "文件写入失败"
        print(f"  临时文件大小: {temp_file.stat().st_size} 字节")
    finally:
        if temp_file.exists():
            temp_file.unlink()
    
    return True


@test_case("Dashboard 导航配置测试")
def test_dashboard_navigation():
    """测试 Dashboard 的导航配置是否正确"""
    # 读取 dashboard.py 文件内容
    dashboard_path = PROJECT_ROOT / "app" / "frontend" / "dashboard.py"
    if not dashboard_path.exists():
        print("  [WARN] dashboard.py 不存在")
        return True
    
    content = dashboard_path.read_text(encoding="utf-8")
    
    # 验证导航项
    expected_pages = ["热门选股", "评分汇总", "图表可视化", "分析详情", "回测报告", "历史记录"]
    for page in expected_pages:
        assert page in content, f"缺少导航项: {page}"
    print(f"  导航项完整: {expected_pages}")
    
    # 验证已删除的模块
    removed_pages = ["ETF筛选", "数据导出"]
    for page in removed_pages:
        # 确保不在导航列表中出现
        if f'"{page}"' in content or f"'{page}'" in content:
            print(f"  [WARN] 发现已删除的导航项: {page}")
    
    # 验证 key="nav_radio"
    assert 'key="nav_radio"' in content, "缺少 nav_radio key"
    print("  nav_radio key 配置正确")
    
    return True


@test_case("内联导出配置测试")
def test_inline_export_config():
    """测试内联导出功能的配置"""
    # 检查 hot_stocks.py 是否调用了 render_inline_export_buttons
    hot_stocks_path = PROJECT_ROOT / "app" / "frontend" / "hot_stocks.py"
    if hot_stocks_path.exists():
        content = hot_stocks_path.read_text(encoding="utf-8")
        assert "render_inline_export_buttons" in content, "hot_stocks.py 缺少内联导出调用"
        print("  hot_stocks.py 内联导出配置正确")
    
    # 检查 score_table.py
    score_path = PROJECT_ROOT / "app" / "frontend" / "score_table.py"
    if score_path.exists():
        content = score_path.read_text(encoding="utf-8")
        assert "render_inline_export_buttons" in content, "score_table.py 缺少内联导出调用"
        print("  score_table.py 内联导出配置正确")
    
    # 检查 backtest.py
    backtest_path = PROJECT_ROOT / "app" / "frontend" / "backtest.py"
    if backtest_path.exists():
        content = backtest_path.read_text(encoding="utf-8")
        assert "render_inline_export_buttons" in content, "backtest.py 缺少内联导出调用"
        print("  backtest.py 内联导出配置正确")
    
    return True


@test_case("run.py 配置测试")
def test_run_config():
    """测试 run.py 的配置是否正确"""
    run_path = PROJECT_ROOT / "run.py"
    if not run_path.exists():
        print("  [WARN] run.py 不存在")
        return True
    
    content = run_path.read_text(encoding="utf-8")
    
    # 验证引用了正确的 dashboard 文件
    assert "dashboard.py" in content, "run.py 未引用 dashboard.py"
    print("  run.py 引用 dashboard.py 正确")
    
    # 验证没有引用旧的 app.py
    if "app.py" in content and "dashboard.py" not in content:
        print("  [WARN] run.py 可能仍引用旧的 app.py")
    
    return True


def run_all_tests():
    """运行所有测试"""
    print("=" * 60)
    print("AETF-Agent 全面功能测试")
    print(f"测试时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行所有测试
    test_functions = [
        test_imports,
        test_calculate_stock_score,
        test_calculate_sentiment,
        test_history_manager,
        test_html_report_generator,
        test_build_hot_stocks_section,
        test_build_score_section,
        test_build_backtest_html,
        test_sentiment_color,
        test_inline_export_signature,
        test_history_panel_signature,
        test_data_serialization,
        test_score_edge_cases,
        test_sentiment_edge_cases,
        test_full_html_render,
        test_dashboard_navigation,
        test_inline_export_config,
        test_run_config,
    ]
    
    for test_func in test_functions:
        try:
            test_func()
        except Exception as e:
            print(f"[ERROR] 测试执行异常: {e}")
            errors.append(("Test Runner", e))
    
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
    
    if errors:
        print(f"\n异常总数: {len(errors)}")
        for name, error in errors:
            print(f"  - {name}: {type(error).__name__}: {error}")
    
    print("\n" + "=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
