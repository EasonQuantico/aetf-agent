"""工具函数"""

import re
from typing import Optional
from datetime import datetime, timedelta


def safe_float(val, default: float = 0.0) -> float:
    """安全转换为 float"""
    if val is None:
        return default
    try:
        import numpy as np
        if isinstance(val, float) and np.isnan(val):
            return default
        return float(val)
    except (ValueError, TypeError):
        return default


def safe_int(val, default: int = 0) -> int:
    """安全转换为 int"""
    if val is None:
        return default
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


def format_market_cap(value: Optional[float]) -> str:
    """格式化市值显示"""
    if value is None:
        return "N/A"
    if value >= 10000:
        return f"{value/10000:.1f}万亿"
    elif value >= 100:
        return f"{value:.0f}亿"
    else:
        return f"{value:.1f}亿"


def format_percent(value: Optional[float], decimals: int = 2) -> str:
    """格式化百分比"""
    if value is None:
        return "N/A"
    return f"{value:.{decimals}f}%"


def format_amount(value: Optional[float]) -> str:
    """格式化金额"""
    if value is None:
        return "N/A"
    if abs(value) >= 1e8:
        return f"{value/1e8:.1f}亿"
    elif abs(value) >= 1e4:
        return f"{value/1e4:.0f}万"
    else:
        return f"{value:.0f}"


def get_trading_dates(start_date: str, end_date: str) -> list[str]:
    """获取交易日列表（简化版，排除周末）"""
    start = datetime.strptime(start_date, "%Y%m%d")
    end = datetime.strptime(end_date, "%Y%m%d")
    dates = []
    current = start
    while current <= end:
        if current.weekday() < 5:  # 排除周末
            dates.append(current.strftime("%Y%m%d"))
        current += timedelta(days=1)
    return dates


def color_for_score(score: float) -> str:
    """根据评分返回颜色"""
    if score >= 4.0:
        return "#00C853"  # 绿色
    elif score >= 3.0:
        return "#FFD600"  # 黄色
    elif score >= 2.0:
        return "#FF9100"  # 橙色
    else:
        return "#FF1744"  # 红色


def truncate_text(text: str, max_length: int = 100) -> str:
    """截断文本"""
    if len(text) <= max_length:
        return text
    return text[:max_length-3] + "..."
