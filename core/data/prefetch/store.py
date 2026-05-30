"""预加载数据存储层

内存 + Parquet 双层存储，为盘前预加载提供持久化和快速读取。
"""

import json
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from loguru import logger

# 预加载数据持久化根目录
_PREFETCH_DIR = Path(__file__).resolve().parent.parent.parent.parent / "database" / "prefetch"
_ETF_HIST_DIR = _PREFETCH_DIR / "etf_hist"
_INDEX_HIST_DIR = _PREFETCH_DIR / "index_hist"
_METADATA_FILE = _PREFETCH_DIR / "metadata.json"


class PrefetchStore:
    """预加载数据存储，内存 + Parquet 双层

    内存字典用于进程内快速读取（<1ms），
    Parquet 文件用于跨重启持久化。
    """

    def __init__(self):
        self._memory: dict[str, pd.DataFrame] = {}
        self._fetch_times: dict[str, float] = {}  # key -> time.time()
        self._metadata: dict = {"fetch_date": "", "status": "idle", "data": {}}
        # 确保目录存在
        _PREFETCH_DIR.mkdir(parents=True, exist_ok=True)
        _ETF_HIST_DIR.mkdir(parents=True, exist_ok=True)
        _INDEX_HIST_DIR.mkdir(parents=True, exist_ok=True)

    # ── 写入 ──────────────────────────────────────────────

    def put(self, key: str, df: pd.DataFrame, source: str = "") -> None:
        """写入一条预加载数据（同时写内存和磁盘）"""
        if df is None or df.empty:
            logger.debug(f"PrefetchStore.put: 跳过空数据 {key}")
            return
        self._memory[key] = df
        self._fetch_times[key] = time.time()
        self._update_metadata_entry(key, df, source)
        self.save_to_disk(key)
        logger.debug(f"PrefetchStore.put: {key} -> {len(df)} 条, 来源={source}")

    # ── 读取 ──────────────────────────────────────────────

    def get(self, key: str) -> Optional[pd.DataFrame]:
        """读取预加载数据（优先内存，其次磁盘）"""
        if key in self._memory:
            return self._memory[key]
        # 尝试从磁盘加载
        path = self._resolve_path(key)
        if path and path.exists():
            try:
                df = pd.read_parquet(path, engine="pyarrow")
                self._memory[key] = df
                self._fetch_times[key] = path.stat().st_mtime
                return df
            except Exception as e:
                logger.warning(f"PrefetchStore: 从磁盘加载 {key} 失败: {e}")
        return None

    def get_metadata(self, key: str) -> Optional[dict]:
        """获取某条数据的元信息"""
        return self._metadata.get("data", {}).get(key)

    def is_fresh(self, key: str, max_age_seconds: int = 86400) -> bool:
        """检查数据是否在有效期内（默认24小时）"""
        ts = self._fetch_times.get(key)
        if ts is None:
            return False
        return (time.time() - ts) < max_age_seconds

    def get_all_keys(self) -> list[str]:
        """返回所有已存储的数据 key"""
        disk_keys = self._scan_disk_keys()
        all_keys = set(self._memory.keys()) | set(disk_keys)
        return sorted(all_keys)

    # ── 磁盘持久化 ─────────────────────────────────────────

    def save_to_disk(self, key: str) -> None:
        """将内存中的数据写入 Parquet 文件"""
        df = self._memory.get(key)
        if df is None or df.empty:
            return
        path = self._resolve_path(key)
        if path is None:
            logger.warning(f"PrefetchStore: 未知 key {key}，无法保存")
            return
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            df.to_parquet(path, index=False, engine="pyarrow")
        except Exception as e:
            logger.error(f"PrefetchStore: 保存 {key} 到磁盘失败: {e}")

    def load_from_disk(self) -> None:
        """启动时从 Parquet 恢复所有数据到内存"""
        # 读取元数据
        self._load_metadata_file()
        # 扫描并加载所有 parquet 文件
        loaded = 0
        for path in _PREFETCH_DIR.rglob("*.parquet"):
            if path.name == ".gitkeep":
                continue
            key = self._path_to_key(path)
            if key is None:
                continue
            try:
                df = pd.read_parquet(path, engine="pyarrow")
                if not df.empty:
                    self._memory[key] = df
                    self._fetch_times[key] = path.stat().st_mtime
                    loaded += 1
            except Exception as e:
                logger.warning(f"PrefetchStore: 加载 {path} 失败: {e}")
        logger.info(f"PrefetchStore: 从磁盘恢复了 {loaded} 个预加载数据集")

    def save_metadata(self) -> None:
        """将元数据写入 metadata.json"""
        try:
            _METADATA_FILE.write_text(
                json.dumps(self._metadata, ensure_ascii=False, indent=2, default=str),
                encoding="utf-8",
            )
        except Exception as e:
            logger.error(f"PrefetchStore: 保存 metadata.json 失败: {e}")

    def clear(self) -> None:
        """清空所有预加载数据（内存 + 磁盘）"""
        self._memory.clear()
        self._fetch_times.clear()
        self._metadata = {"fetch_date": "", "status": "idle", "data": {}}
        for path in _PREFETCH_DIR.rglob("*.parquet"):
            try:
                path.unlink()
            except Exception:
                pass
        self.save_metadata()
        logger.info("PrefetchStore: 已清空所有预加载数据")

    # ── 元数据管理 ─────────────────────────────────────────

    def set_fetch_meta(self, fetch_date: str, status: str) -> None:
        """设置全局预加载元数据"""
        self._metadata["fetch_date"] = fetch_date
        self._metadata["fetch_time"] = datetime.now().isoformat()
        self._metadata["status"] = status
        self.save_metadata()

    def get_fetch_date(self) -> str:
        """获取上次预加载的日期"""
        return self._metadata.get("fetch_date", "")

    def get_status(self) -> str:
        """获取预加载状态"""
        return self._metadata.get("status", "idle")

    def is_already_fetched_today(self) -> bool:
        """检查今天是否已经成功预加载"""
        today = datetime.now().strftime("%Y-%m-%d")
        return (
            self._metadata.get("fetch_date") == today
            and self._metadata.get("status") == "success"
        )

    # ── 内部方法 ───────────────────────────────────────────

    def _update_metadata_entry(self, key: str, df: pd.DataFrame, source: str) -> None:
        """更新某条数据的元信息"""
        if "data" not in self._metadata:
            self._metadata["data"] = {}
        self._metadata["data"][key] = {
            "record_count": len(df),
            "fetch_time": datetime.now().strftime("%H:%M:%S"),
            "source": source,
            "columns": list(df.columns),
        }

    def _load_metadata_file(self) -> None:
        """从 metadata.json 加载元数据"""
        if _METADATA_FILE.exists():
            try:
                self._metadata = json.loads(_METADATA_FILE.read_text(encoding="utf-8"))
            except Exception as e:
                logger.warning(f"PrefetchStore: 加载 metadata.json 失败: {e}")

    def _resolve_path(self, key: str) -> Optional[Path]:
        """根据 key 解析 Parquet 文件路径"""
        # ETF 历史: etf_hist_510300 -> etf_hist/510300.parquet
        if key.startswith("etf_hist_"):
            code = key[len("etf_hist_"):]
            return _ETF_HIST_DIR / f"{code}.parquet"
        # 指数历史: index_hist_000300 -> index_hist/000300.parquet
        if key.startswith("index_hist_"):
            symbol = key[len("index_hist_"):]
            return _INDEX_HIST_DIR / f"{symbol}.parquet"
        # 其他: 直接映射到根目录
        known = {
            "etf_spot", "stock_quotes", "stock_fund_flow",
            "northbound_flow", "sector_fund_flow",
            "industry_sectors", "concept_sectors", "cailian_news",
        }
        if key in known:
            return _PREFETCH_DIR / f"{key}.parquet"
        # 通用 fallback: 任意 key 都可持久化到根目录
        return _PREFETCH_DIR / f"{key}.parquet"

    def _path_to_key(self, path: Path) -> Optional[Path]:
        """从文件路径反推 key"""
        rel = path.relative_to(_PREFETCH_DIR)
        parts = list(rel.parts)
        if len(parts) == 1:
            # 根目录下的 parquet: etf_spot.parquet -> etf_spot
            return parts[0].replace(".parquet", "")
        if len(parts) == 2:
            # 子目录: etf_hist/510300.parquet -> etf_hist_510300
            return f"{parts[0]}_{parts[1].replace('.parquet', '')}"
        return None

    def _scan_disk_keys(self) -> list[str]:
        """扫描磁盘上所有 parquet 文件对应的 key"""
        keys = []
        for path in _PREFETCH_DIR.rglob("*.parquet"):
            if path.name == ".gitkeep":
                continue
            key = self._path_to_key(path)
            if key:
                keys.append(key)
        return keys


# ── 全局单例 ───────────────────────────────────────────────

_store: Optional[PrefetchStore] = None


def get_prefetch_store() -> PrefetchStore:
    """获取全局预加载存储实例（单例）"""
    global _store
    if _store is None:
        _store = PrefetchStore()
    return _store
