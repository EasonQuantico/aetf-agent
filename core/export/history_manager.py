"""历史数据持久化管理器

将各模块的运行结果保存到本地 JSON 文件，支持按模块/时间戳索引，
可重新加载展示历史分析结果。
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from loguru import logger

# 历史数据根目录
_HISTORY_ROOT = Path(__file__).resolve().parent.parent.parent / "exports" / "history"

# 支持的模块
MODULES = {
    "hot_stocks": {"name": "热门选股", "description": "热门选股分析"},
    "score_table": {"name": "评分汇总", "description": "评分汇总结果"},
    "backtest": {"name": "回测报告", "description": "策略回测报告"},
    "stock_analysis": {"name": "个股分析", "description": "个股深度分析报告"},
    "etf_pool": {"name": "ETF数据池", "description": "每日ETF数据池"},
    "stock_pool": {"name": "个股数据池", "description": "每日个股数据池"},
}


class HistoryManager:
    """历史数据持久化管理器"""

    def __init__(self, module: str):
        if module not in MODULES:
            raise ValueError(f"不支持的模块: {module}，可选: {list(MODULES.keys())}")
        self.module = module
        self.module_dir = _HISTORY_ROOT / module
        self.module_dir.mkdir(parents=True, exist_ok=True)

    def save(self, data: dict, label: str = "") -> str:
        """保存数据到历史记录

        Args:
            data: 要保存的数据字典
            label: 可选标签（如 ETF 代码、策略名称等）

        Returns:
            保存的文件名
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        suffix = f"_{label}" if label else ""
        filename = f"{timestamp}{suffix}.json"
        filepath = self.module_dir / filename

        # 包装元数据
        record = {
            "module": self.module,
            "module_name": MODULES[self.module]["name"],
            "saved_at": datetime.now().isoformat(),
            "label": label,
            "data": _serialize_data(data),
        }

        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(record, f, ensure_ascii=False, indent=2, default=str)
            logger.info(f"历史记录已保存: {filepath.name}")
            return filename
        except Exception as e:
            logger.error(f"保存历史记录失败: {e}")
            raise

    def load(self, filename: str) -> Optional[dict]:
        """加载指定的历史记录

        Args:
            filename: 文件名

        Returns:
            记录数据字典，失败返回 None
        """
        filepath = self.module_dir / filename
        if not filepath.exists():
            logger.warning(f"历史记录不存在: {filepath}")
            return None

        try:
            with open(filepath, "r", encoding="utf-8") as f:
                record = json.load(f)
            return record
        except Exception as e:
            logger.error(f"加载历史记录失败: {e}")
            return None

    def list_records(self, limit: int = 50) -> list[dict]:
        """列出历史记录（按时间倒序）

        Args:
            limit: 最大返回数量

        Returns:
            记录摘要列表 [{"filename", "saved_at", "label", "module_name"}]
        """
        records = []
        for filepath in sorted(self.module_dir.glob("*.json"), reverse=True):
            if len(records) >= limit:
                break
            try:
                # 只读取元数据，不加载完整数据
                with open(filepath, "r", encoding="utf-8") as f:
                    record = json.load(f)
                records.append({
                    "filename": filepath.name,
                    "saved_at": record.get("saved_at", ""),
                    "label": record.get("label", ""),
                    "module_name": record.get("module_name", MODULES[self.module]["name"]),
                    "filepath": str(filepath),
                })
            except Exception:
                # 跳过损坏的文件
                continue
        return records

    def delete(self, filename: str) -> bool:
        """删除指定的历史记录

        Args:
            filename: 文件名

        Returns:
            是否删除成功
        """
        filepath = self.module_dir / filename
        if not filepath.exists():
            return False
        try:
            filepath.unlink()
            logger.info(f"已删除历史记录: {filename}")
            return True
        except Exception as e:
            logger.error(f"删除历史记录失败: {e}")
            return False

    def get_latest(self) -> Optional[dict]:
        """获取最新的历史记录

        Returns:
            最新记录数据，无记录返回 None
        """
        records = self.list_records(limit=1)
        if records:
            return self.load(records[0]["filename"])
        return None


def _serialize_data(data: dict) -> dict:
    """将数据序列化为 JSON 兼容格式

    处理 pandas DataFrame、numpy 类型等特殊对象。
    """
    serialized = {}
    for key, value in data.items():
        if isinstance(value, pd.DataFrame):
            # DataFrame 转为 records 格式
            serialized[key] = {
                "__type__": "DataFrame",
                "records": value.to_dict(orient="records"),
                "columns": list(value.columns),
            }
        elif isinstance(value, pd.Series):
            serialized[key] = {
                "__type__": "Series",
                "values": value.tolist(),
                "name": value.name,
            }
        elif isinstance(value, dict):
            serialized[key] = _serialize_data(value)
        elif isinstance(value, (list, tuple)):
            serialized[key] = [_serialize_item(v) for v in value]
        else:
            serialized[key] = _serialize_item(value)
    return serialized


def _serialize_item(item):
    """序列化单个数据项"""
    import numpy as np
    if isinstance(item, pd.DataFrame):
        return {
            "__type__": "DataFrame",
            "records": item.to_dict(orient="records"),
            "columns": list(item.columns),
        }
    elif isinstance(item, pd.Series):
        return {
            "__type__": "Series",
            "values": item.tolist(),
            "name": item.name,
        }
    elif isinstance(item, np.ndarray):
        return item.tolist()
    elif isinstance(item, (np.integer,)):
        return int(item)
    elif isinstance(item, (np.floating,)):
        return float(item)
    elif isinstance(item, (np.bool_,)):
        return bool(item)
    elif hasattr(item, "item") and hasattr(item, "ndim") and getattr(item, "ndim", 1) == 0:
        return item.item()
    elif isinstance(item, dict):
        return {k: _serialize_item(v) for k, v in item.items()}
    return item


def list_all_records(limit_per_module: int = 20) -> dict[str, list[dict]]:
    """列出所有模块的历史记录

    Args:
        limit_per_module: 每个模块最大返回数量

    Returns:
        {module_name: [records]}
    """
    all_records = {}
    for module, info in MODULES.items():
        mgr = HistoryManager(module)
        records = mgr.list_records(limit=limit_per_module)
        if records:
            all_records[info["name"]] = records
    return all_records
