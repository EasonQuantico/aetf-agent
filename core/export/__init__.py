"""数据导出模块

将平台各模块运行结果导出为自包含的学术风格 HTML 报告，
支持历史数据持久化和内联导出。
"""

from core.export.report_generator import HTMLReportGenerator
from core.export.history_manager import HistoryManager, list_all_records

__all__ = ["HTMLReportGenerator", "HistoryManager", "list_all_records"]
