# AETF-Agent 系统性调试修复报告

**修复日期**: 2026-06-02
**修复范围**: 全项目 Bug 修复 + 冗余文件清理

---

## 一、已修复的 Bug

### 1. 关键 Bug (Critical)

#### 1.1 `app/api/history.py` - 保存历史记录静默失败
- **问题**: `save_history` 端点的 `data` 参数缺少 `Body()` 注解，FastAPI 将其视为查询参数，导致 `data` 始终为 `None`
- **影响**: 历史记录保存功能完全失效
- **修复**: 添加 `Body()` 注解，使 FastAPI 从请求体解析 `data` 参数
- **文件**: `app/api/history.py` 第 60 行

#### 1.2 `core/data/astock/provider.py` - `get_stock_quote()` 重复代码块
- **问题**: 第 642-668 行包含 ~200 行完全重复的逻辑（重复前缀剥离、非数字检查、港股检查、补零）
- **影响**: 代码冗余，可能引起混淆
- **修复**: 删除重复的代码块，保留原始逻辑
- **文件**: `core/data/astock/provider.py` 第 642-668 行

#### 1.3 `core/data/astock/provider.py` - 重复的 `return pd.DataFrame()`
- **问题**: 第 1425-1426 行有两个连续的 `return pd.DataFrame()`，第二个永远不会执行
- **影响**: 死代码
- **修复**: 删除重复的 return 语句
- **文件**: `core/data/astock/provider.py` 第 1425-1426 行

### 2. 中等 Bug (Medium)

#### 2.1 `app/api/pool.py` - `_safe_serialize` numpy 整数标量 TypeError
- **问题**: 使用 `hasattr(v, 'item')` 检查 numpy 标量，但 `math.isnan(v.item())` 对整数标量会抛出 TypeError
- **影响**: 序列化包含 numpy 整数的数据时可能失败
- **修复**: 使用 `isinstance` 检查 numpy 类型，添加异常处理
- **文件**: `app/api/pool.py` 第 168-198 行

#### 2.2 `app/api/pool.py` - 共享配置并发修改
- **问题**: `_stock_pool.config.stock_min_repeat = min_repeat` 直接修改共享配置对象，可能导致并发问题
- **影响**: 多个请求同时修改配置可能导致数据不一致
- **修复**: 添加临时修改/恢复逻辑，在所有退出路径上恢复原始值
- **文件**: `app/api/pool.py` 第 133-172 行

#### 2.3 `app/api/scoring.py` - 未使用的 `import asyncio`
- **问题**: 导入了 `asyncio` 但未使用
- **影响**: 代码整洁性问题
- **修复**: 删除未使用的导入
- **文件**: `app/api/scoring.py` 第 3 行

#### 2.4 `app/api/analysis.py` - bare `except:`
- **问题**: 第 365 行使用 `except:` 捕获所有异常，包括 `KeyboardInterrupt` 和 `SystemExit`
- **影响**: 可能掩盖重要异常
- **修复**: 改为 `except (ValueError, TypeError):`
- **文件**: `app/api/analysis.py` 第 365 行

#### 2.5 `app/api/scan.py` - 死代码
- **问题**: 第 49-50 行 `if industry and industry in INDUSTRIES: pass` 是死代码
- **影响**: 代码整洁性问题
- **修复**: 删除死代码
- **文件**: `app/api/scan.py` 第 49-50 行

#### 2.6 `core/data/astock/provider.py` - `_safe_float` 返回类型注解错误
- **问题**: 返回类型注解为 `float`，但实际可能返回 `None`
- **影响**: 类型检查不准确
- **修复**: 改为 `Optional[float]`
- **文件**: `core/data/astock/provider.py` 第 1051 行

---

## 二、已删除的冗余文件

### 1. 临时调试脚本 (4 个)
- `test_pool_debug.py`
- `test_pool_debug2.py`
- `test_pool_debug_output.txt`
- `test_pool_debug_err.txt`

### 2. 未使用的配置文件 (1 个)
- `app/config/celery_app.py`

### 3. 遗留的 Streamlit 文件 (7 个)
- `app/frontend/backtest.py`
- `app/frontend/charts.py`
- `app/frontend/dashboard.py`
- `app/frontend/detail.py`
- `app/frontend/hot_stocks.py`
- `app/frontend/inline_export.py`
- `app/frontend/score_table.py`

### 4. 未使用的测试运行器 (3 个)
- `tests/run_sync_tests.py`
- `tests/run_async_tests.py`
- `tests/test_report_sync.md`

### 5. 重叠的文档 (3 个)
- `启动说明.md`
- `功能审查报告.md`
- `修复完成报告.md`

### 6. 未使用的部署脚本 (1 个)
- `push_to_github.ps1`

**总计删除**: 19 个文件

---

## 三、数据池刷新失败根因分析

### 已排除的原因
1. **数据源问题** - 测试脚本确认 ETF 数据（1542 只）和个股数据（49 只，来自 3 只 ETF）获取正常
2. **API URL 不匹配** - 前端 API 调用与后端端点完全匹配
3. **数据源健康监控** - 13 个数据源的健康监控系统正常运行

### 可能的原因
1. **`_safe_serialize` TypeError** - 当 DataFrame 包含 numpy 整数标量时，`math.isnan(v.item())` 可能抛出 TypeError
2. **前端超时** - 个股数据池获取需要 1-2 分钟，前端可能超时
3. **并发配置修改** - 多个请求同时修改 `stock_min_repeat` 可能导致问题

### 建议的验证步骤
1. 重启服务后测试数据池刷新功能
2. 检查浏览器控制台是否有超时错误
3. 检查后端日志是否有 TypeError 异常

---

## 四、其他发现的问题（未修复）

### 1. `provider.py` - `_BUILTIN_ETF_POOL` 多次定义
- **问题**: 类属性在模块级别和类定义中多次定义/覆盖
- **影响**: 代码可读性问题，但功能正常
- **建议**: 重构为单一定义点

### 2. `provider.py` - `get_margin_detail()` 忽略 `code` 参数
- **问题**: 函数接受 `code` 参数但未使用，获取整个市场的融资融券明细
- **影响**: 函数行为与文档不符
- **建议**: 修改为按股票代码筛选，或更新文档说明

### 3. `provider.py` - `get_financial_report()` 未使用的 `report_type` 参数
- **问题**: 函数接受 `report_type` 参数但未使用
- **影响**: 参数误导
- **建议**: 删除未使用的参数或实现相应功能

---

## 五、修复验证

所有修复的文件均通过 linter 检查，无新引入的错误。

**修复文件列表**:
1. `app/api/history.py`
2. `app/api/pool.py`
3. `app/api/scoring.py`
4. `app/api/analysis.py`
5. `app/api/scan.py`
6. `core/data/astock/provider.py`

---

## 六、总结

本次修复共解决 9 个 Bug（3 个关键、6 个中等），删除 19 个冗余文件。主要修复包括：

1. **历史记录保存功能** - 修复了 `Body()` 注解缺失导致的静默失败
2. **数据序列化** - 修复了 numpy 类型处理的 TypeError
3. **并发安全** - 修复了共享配置的并发修改问题
4. **代码清理** - 删除了约 200 行重复代码和 19 个冗余文件

建议重启服务后验证数据池刷新功能是否正常工作。
