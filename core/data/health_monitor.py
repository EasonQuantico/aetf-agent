"""数据获取健康监控模块

跟踪各数据源的成功/失败率，提供实时数据源状态报告。
"""

import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from loguru import logger
import threading


@dataclass
class DataSourceStats:
    """单个数据源统计"""
    name: str
    success_count: int = 0
    failure_count: int = 0
    total_time: float = 0.0
    last_success: Optional[datetime] = None
    last_failure: Optional[datetime] = None
    last_error: Optional[str] = None
    
    @property
    def total_requests(self) -> int:
        return self.success_count + self.failure_count
    
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 0.0
        return self.success_count / self.total_requests
    
    @property
    def avg_response_time(self) -> float:
        if self.success_count == 0:
            return 0.0
        return self.total_time / self.success_count
    
    @property
    def status(self) -> str:
        """返回数据源状态：healthy/degraded/down/unknown"""
        if self.total_requests == 0:
            return "unknown"
        if self.success_rate >= 0.9:
            return "healthy"
        elif self.success_rate >= 0.5:
            return "degraded"
        else:
            return "down"
    
    def record_success(self, response_time: float):
        """记录成功请求"""
        self.success_count += 1
        self.total_time += response_time
        self.last_success = datetime.now()
        self.last_error = None
    
    def record_failure(self, error: str):
        """记录失败请求"""
        self.failure_count += 1
        self.last_failure = datetime.now()
        self.last_error = error
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "name": self.name,
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "total_requests": self.total_requests,
            "success_rate": round(self.success_rate * 100, 2),
            "avg_response_time": round(self.avg_response_time, 3),
            "status": self.status,
            "last_success": self.last_success.isoformat() if self.last_success else None,
            "last_failure": self.last_failure.isoformat() if self.last_failure else None,
            "last_error": self.last_error,
        }


class DataHealthMonitor:
    """数据获取健康监控器（单例）"""
    
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialized = False
            return cls._instance
    
    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._stats: Dict[str, DataSourceStats] = {}
        self._request_history: List[dict] = []
        self._max_history = 1000  # 最多保留1000条历史记录
        self._monitor_lock = threading.Lock()
        
        # 缓存机制
        self._overall_stats_cache: Optional[dict] = None
        self._overall_stats_cache_time: float = 0
        self._cache_ttl = 5.0  # 缓存5秒
        
        # 初始化常见数据源
        self._init_data_sources()
        
        logger.info("数据健康监控器已初始化")
    
    def _init_data_sources(self):
        """初始化常见数据源"""
        data_sources = [
            "sina_etf_spot",      # 新浪ETF行情
            "eastmoney_etf_spot", # 东财ETF行情
            "sina_etf_hist",      # 新浪ETF历史
            "eastmoney_etf_hist", # 东财ETF历史
            "tencent_stock_quote", # 腾讯个股行情
            "sina_stock_quote",   # 新浪个股行情
            "eastmoney_stock_quote", # 东财个股行情
            "xueqiu_stock_quote", # 雪球个股行情
            "akshare_stock_quote", # akshare个股行情
            "eastmoney_stock_hist", # 东财个股历史
            "akshare_stock_hist",  # akshare个股历史
            "tencent_batch_quote", # 腾讯批量行情
            "prefetch_cache",     # 预加载缓存
        ]
        
        for source in data_sources:
            self._stats[source] = DataSourceStats(name=source)
    
    def record_request(self, source: str, success: bool, response_time: float = 0.0, error: str = None):
        """记录数据请求
        
        Args:
            source: 数据源名称
            success: 是否成功
            response_time: 响应时间（秒）
            error: 错误信息（失败时）
        """
        with self._monitor_lock:
            # 如果数据源不存在，自动创建
            if source not in self._stats:
                self._stats[source] = DataSourceStats(name=source)
            
            stats = self._stats[source]
            
            if success:
                stats.record_success(response_time)
            else:
                stats.record_failure(error or "Unknown error")
            
            # 添加到历史记录
            history_entry = {
                "source": source,
                "success": success,
                "response_time": response_time,
                "error": error,
                "timestamp": datetime.now().isoformat(),
            }
            self._request_history.append(history_entry)
            
            # 限制历史记录大小
            if len(self._request_history) > self._max_history:
                self._request_history = self._request_history[-self._max_history:]
            
            # 清除缓存
            self._overall_stats_cache = None
    
    def get_source_stats(self, source: str) -> Optional[DataSourceStats]:
        """获取单个数据源统计"""
        return self._stats.get(source)
    
    def get_all_stats(self) -> Dict[str, DataSourceStats]:
        """获取所有数据源统计"""
        return self._stats.copy()
    
    def get_overall_stats(self) -> dict:
        """获取整体统计（带缓存）"""
        current_time = time.time()
        
        # 检查缓存是否有效
        if (self._overall_stats_cache is not None and 
            current_time - self._overall_stats_cache_time < self._cache_ttl):
            return self._overall_stats_cache
        
        with self._monitor_lock:
            total_success = sum(s.success_count for s in self._stats.values())
            total_failure = sum(s.failure_count for s in self._stats.values())
            total_requests = total_success + total_failure
            
            # 计算各状态的数据源数量
            healthy_count = sum(1 for s in self._stats.values() if s.status == "healthy")
            degraded_count = sum(1 for s in self._stats.values() if s.status == "degraded")
            down_count = sum(1 for s in self._stats.values() if s.status == "down")
            unknown_count = sum(1 for s in self._stats.values() if s.status == "unknown")
            
            # 计算整体成功率
            overall_success_rate = (total_success / total_requests * 100) if total_requests > 0 else 0.0
            
            # 计算平均响应时间（仅成功请求）
            total_time = sum(s.total_time for s in self._stats.values())
            avg_response_time = (total_time / total_success) if total_success > 0 else 0.0
            
            result = {
                "total_requests": total_requests,
                "total_success": total_success,
                "total_failure": total_failure,
                "overall_success_rate": round(overall_success_rate, 2),
                "avg_response_time": round(avg_response_time, 3),
                "healthy_sources": healthy_count,
                "degraded_sources": degraded_count,
                "down_sources": down_count,
                "unknown_sources": unknown_count,
                "total_sources": len(self._stats),
                "last_update": datetime.now().isoformat(),
            }
            
            # 更新缓存
            self._overall_stats_cache = result
            self._overall_stats_cache_time = current_time
            
            return result
    
    def get_recent_history(self, limit: int = 50) -> List[dict]:
        """获取最近的历史记录"""
        with self._monitor_lock:
            return self._request_history[-limit:]
    
    def get_data_source_report(self) -> dict:
        """获取数据源报告"""
        with self._monitor_lock:
            report = {
                "overall": self.get_overall_stats(),
                "sources": {},
                "recent_failures": [],
            }
            
            # 数据源详情
            for source, stats in self._stats.items():
                report["sources"][source] = stats.to_dict()
            
            # 最近失败记录
            recent_failures = [
                h for h in self._request_history[-100:]
                if not h["success"]
            ]
            report["recent_failures"] = recent_failures[-10:]  # 最近10条失败记录
            
            return report
    
    def reset_stats(self):
        """重置所有统计"""
        with self._monitor_lock:
            for stats in self._stats.values():
                stats.success_count = 0
                stats.failure_count = 0
                stats.total_time = 0.0
                stats.last_success = None
                stats.last_failure = None
                stats.last_error = None
            self._request_history.clear()
            
            # 清除缓存
            self._overall_stats_cache = None
            
            logger.info("数据健康监控统计已重置")


# 全局实例
def get_health_monitor() -> DataHealthMonitor:
    """获取数据健康监控器实例"""
    return DataHealthMonitor()