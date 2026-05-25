"""Redis 多级缓存管理

L1: Redis 内存缓存（TTL 5-30min）
L2: Parquet 本地列式存储
L3: DuckDB OLAP 查询
"""

import json
import hashlib
from typing import Optional, Any
from datetime import datetime
from pathlib import Path

import pandas as pd
from loguru import logger

from app.config.settings import redis_config, db_config

try:
    import redis
except ImportError:
    redis = None
    logger.warning("redis 未安装，L1 缓存不可用")


class RedisCache:
    """L1 Redis 内存缓存"""

    def __init__(self, url: Optional[str] = None):
        self._client = None
        self._url = url or redis_config.url
        self._enabled = False
        self._connect()

    def _connect(self):
        """连接 Redis"""
        if redis is None:
            return
        try:
            self._client = redis.from_url(self._url, decode_responses=True)
            self._client.ping()
            self._enabled = True
            logger.info(f"Redis 缓存已连接: {self._url}")
        except Exception as e:
            logger.warning(f"Redis 连接失败，L1 缓存不可用: {e}")
            self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled and self._client is not None

    @staticmethod
    def make_key(data_type: str, code: str, field: str = "", date: str = "") -> str:
        """生成缓存 Key: {type}:{code}:{field}:{date}"""
        parts = [data_type, code]
        if field:
            parts.append(field)
        if date:
            parts.append(date)
        return ":".join(parts)

    def get(self, key: str) -> Optional[str]:
        """获取缓存"""
        if not self.enabled:
            return None
        try:
            return self._client.get(key)
        except Exception as e:
            logger.error(f"Redis GET 失败 {key}: {e}")
            return None

    def set(self, key: str, value: str, ttl: Optional[int] = None) -> bool:
        """设置缓存"""
        if not self.enabled:
            return False
        try:
            if ttl:
                self._client.setex(key, ttl, value)
            else:
                self._client.set(key, value)
            return True
        except Exception as e:
            logger.error(f"Redis SET 失败 {key}: {e}")
            return False

    def get_json(self, key: str) -> Optional[dict]:
        """获取 JSON 缓存"""
        val = self.get(key)
        if val:
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return None
        return None

    def set_json(self, key: str, data: dict, ttl: Optional[int] = None) -> bool:
        """设置 JSON 缓存"""
        return self.set(key, json.dumps(data, ensure_ascii=False, default=str), ttl)

    def get_dataframe(self, key: str) -> Optional[pd.DataFrame]:
        """获取 DataFrame 缓存"""
        val = self.get(key)
        if val:
            try:
                return pd.read_json(val, orient="records")
            except Exception:
                return None
        return None

    def set_dataframe(self, key: str, df: pd.DataFrame, ttl: Optional[int] = None) -> bool:
        """设置 DataFrame 缓存"""
        return self.set(key, df.to_json(orient="records", force_ascii=False), ttl)

    def delete(self, key: str) -> bool:
        """删除缓存"""
        if not self.enabled:
            return False
        try:
            self._client.delete(key)
            return True
        except Exception as e:
            logger.error(f"Redis DELETE 失败 {key}: {e}")
            return False

    def exists(self, key: str) -> bool:
        """检查缓存是否存在"""
        if not self.enabled:
            return False
        try:
            return self._client.exists(key) > 0
        except Exception:
            return False




class MemoryCache:
    "内存缓存 (Redis不可用时的降级方案)"

    def __init__(self):
        self._store = {}
        self._ttl = {}
        self._enabled = True

    @property
    def enabled(self) -> bool:
        return self._enabled

    def get(self, key: str):
        self._expire(key)
        return self._store.get(key)

    def set(self, key: str, value, ttl=None) -> bool:
        self._store[key] = value
        if ttl:
            import time
            self._ttl[key] = time.time() + ttl
        return True

    def get_json(self, key: str):
        import json
        val = self.get(key)
        if val:
            try: return json.loads(val)
            except: return None
        return None

    def set_json(self, key: str, data: dict, ttl=None) -> bool:
        import json
        return self.set(key, json.dumps(data, ensure_ascii=False, default=str), ttl)

    def get_dataframe(self, key: str):
        val = self.get(key)
        if val:
            try: return pd.read_json(val, orient="records")
            except: return None
        return None

    def set_dataframe(self, key: str, df: pd.DataFrame, ttl=None) -> bool:
        return self.set(key, df.to_json(orient="records", force_ascii=False), ttl)

    def delete(self, key: str) -> bool:
        self._store.pop(key, None)
        self._ttl.pop(key, None)
        return True

    def exists(self, key: str) -> bool:
        self._expire(key)
        return key in self._store

    def _expire(self, key: str):
        if key in self._ttl:
            import time
            if time.time() > self._ttl[key]:
                self._store.pop(key, None)
                self._ttl.pop(key, None)

class ParquetCache:
    """L2 Parquet 本地列式存储"""

    def __init__(self, base_path: Optional[str] = None):
        self._base_path = Path(base_path or str(Path(__file__).resolve().parent.parent.parent.parent / "database" / "parquet"))
        self._base_path.mkdir(parents=True, exist_ok=True)

    def _get_path(self, data_type: str, code: str = "", date: str = "") -> Path:
        """获取存储路径"""
        parts = [str(self._base_path), data_type]
        if code:
            parts.append(code)
        dir_path = Path("/".join(parts))
        dir_path.mkdir(parents=True, exist_ok=True)
        filename = f"{date or datetime.now().strftime('%Y%m%d')}.parquet"
        return dir_path / filename

    def save(self, df: pd.DataFrame, data_type: str, code: str = "", date: str = "") -> bool:
        """保存 DataFrame 到 Parquet"""
        try:
            path = self._get_path(data_type, code, date)
            df.to_parquet(path, index=False, engine="pyarrow")
            logger.debug(f"Parquet 缓存已保存: {path}")
            return True
        except Exception as e:
            logger.error(f"Parquet 保存失败: {e}")
            return False

    def load(self, data_type: str, code: str = "", date: str = "") -> Optional[pd.DataFrame]:
        """从 Parquet 加载 DataFrame"""
        try:
            path = self._get_path(data_type, code, date)
            if path.exists():
                return pd.read_parquet(path, engine="pyarrow")
            return None
        except Exception as e:
            logger.error(f"Parquet 加载失败: {e}")
            return None

    def exists(self, data_type: str, code: str = "", date: str = "") -> bool:
        """检查 Parquet 文件是否存在"""
        path = self._get_path(data_type, code, date)
        return path.exists()


class DuckDBCache:
    """L3 DuckDB OLAP 查询层"""

    def __init__(self, db_path: Optional[str] = None):
        self._db_path = db_path or db_config.duckdb_path
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = None

    @property
    def conn(self):
        """延迟连接 DuckDB"""
        if self._conn is None:
            try:
                import duckdb
                self._conn = duckdb.connect(self._db_path)
                logger.info(f"DuckDB 已连接: {self._db_path}")
            except Exception as e:
                logger.error(f"DuckDB 连接失败: {e}")
                raise
        return self._conn

    def query_parquet(self, parquet_path: str, sql: Optional[str] = None) -> pd.DataFrame:
        """直接查询 Parquet 文件"""
        try:
            if sql:
                return self.conn.execute(sql).fetchdf()
            else:
                return self.conn.execute(
                    f"SELECT * FROM read_parquet('{parquet_path}')"
                ).fetchdf()
        except Exception as e:
            logger.error(f"DuckDB 查询失败: {e}")
            return pd.DataFrame()

    def execute(self, sql: str) -> pd.DataFrame:
        """执行 SQL 查询"""
        try:
            return self.conn.execute(sql).fetchdf()
        except Exception as e:
            logger.error(f"DuckDB 执行失败: {e}")
            return pd.DataFrame()

    def register_dataframe(self, name: str, df: pd.DataFrame):
        """注册 DataFrame 为虚拟表"""
        try:
            self.conn.register(name, df)
        except Exception as e:
            logger.error(f"DuckDB 注册表失败: {e}")

    def close(self):
        """关闭连接"""
        if self._conn:
            self._conn.close()
            self._conn = None


class MultiLevelCache:
    """多级缓存协调器

    L1(Redis) → L2(Parquet) → L3(DuckDB)
    """

    def __init__(self):
        try:
            self.l1 = RedisCache()
            if not self.l1.enabled:
                logger.info("Redis不可用, 使用内存缓存作为L1")
                self.l1 = MemoryCache()
        except Exception:
            logger.info("Redis初始化失败, 使用内存缓存作为L1")
            self.l1 = MemoryCache()
        self.l2 = ParquetCache()
        self.l3 = DuckDBCache()

    def get_dataframe(
        self, key: str, data_type: str, code: str = "", date: str = "", ttl: Optional[int] = None
    ) -> Optional[pd.DataFrame]:
        """多级获取 DataFrame"""
        # L1: Redis
        df = self.l1.get_dataframe(key)
        if df is not None:
            logger.debug(f"缓存命中 L1(Redis): {key}")
            return df

        # L2: Parquet
        df = self.l2.load(data_type, code, date)
        if df is not None:
            logger.debug(f"缓存命中 L2(Parquet): {key}")
            # 回填 L1
            if ttl:
                self.l1.set_dataframe(key, df, ttl)
            return df

        return None

    def set_dataframe(
        self, key: str, df: pd.DataFrame, data_type: str, code: str = "",
        date: str = "", ttl: Optional[int] = None,
    ):
        """多级设置 DataFrame"""
        # L1: Redis
        if ttl:
            self.l1.set_dataframe(key, df, ttl)
        # L2: Parquet
        self.l2.save(df, data_type, code, date)


# 全局缓存实例
_cache: Optional[MultiLevelCache] = None


def get_cache() -> MultiLevelCache:
    """获取全局缓存实例"""
    global _cache
    if _cache is None:
        _cache = MultiLevelCache()
    return _cache
