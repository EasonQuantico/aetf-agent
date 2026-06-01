"""改进的美股数据获取模块

使用多个数据源获取美股数据，确保数据准确性和完整性。
"""

import requests
import re
from typing import Optional
from loguru import logger


class USStockDataProvider:
    """美股数据提供者

    数据源优先级：
    1. 腾讯API（主要）
    2. 新浪API（备用）
    """

    def __init__(self):
        self.timeout = 15

    def get_quote(self, code: str) -> dict:
        """获取美股实时报价

        Args:
            code: 美股代码（如 AAPL, NVDA, TSLA）

        Returns:
            报价字典，包含 current_price, change_pct 等字段
        """
        # 尝试腾讯API
        result = self._fetch_tencent(code)
        if result:
            return result

        # 尝试新浪API
        result = self._fetch_sina(code)
        if result:
            return result

        logger.warning(f"所有数据源均未找到美股: {code}")
        return {}

    def _fetch_tencent(self, code: str) -> dict:
        """通过腾讯API获取美股数据"""
        try:
            url = f"https://qt.gtimg.cn/q=us{code}"
            r = requests.get(url, timeout=self.timeout)
            text = r.text.strip()

            if not text or '=""' in text:
                return {}

            # 解析腾讯API返回的数据
            match = re.search(r'v_us\w+="([^"]+)"', text)
            if not match:
                return {}

            parts = match.group(1).split("~")
            if len(parts) < 50:
                return {}

            # 腾讯美股字段索引（经过验证）
            # 0: 市场代码 (200=NYSE, 100=NASDAQ)
            # 1: 英文名称
            # 2: 代码 (如 AAPL.OQ)
            # 3: 当前价格
            # 4: 昨收价格
            # 5: 今开价格
            # 6: 成交量（股）
            # 7: 买盘量
            # 8: 卖盘量
            # 9-14: 买卖盘价格
            # 15: 最新成交量
            # 16: 最新成交额
            # 17: 最高价
            # 18: 最低价
            # 19-24: 其他数据
            # 25: 时间戳
            # 26: 涨跌额
            # 27: 涨跌幅 (%)
            # 28: 最高价（重复）
            # 29: 最低价（重复）
            # 30: 币种
            # 31: 成交量（重复）
            # 32: 成交额
            # 33: 换手率
            # 34: 市盈率
            # 35-44: 其他数据
            # 45: 总市值（亿美元）
            # 46: 流通市值（亿美元）
            # 47: 市净率

            name = parts[1] if len(parts) > 1 else code
            current_price = self._safe_float(parts[3])
            prev_close = self._safe_float(parts[4])
            open_price = self._safe_float(parts[5])
            volume = self._safe_float(parts[6])
            high = self._safe_float(parts[17]) if len(parts) > 17 else self._safe_float(parts[28])
            low = self._safe_float(parts[18]) if len(parts) > 18 else self._safe_float(parts[29])
            change_amt = self._safe_float(parts[26])
            change_pct = self._safe_float(parts[27])
            amount = self._safe_float(parts[32])
            pe = self._safe_float(parts[34])
            market_cap = self._safe_float(parts[45])  # 总市值(亿美元)
            pb = self._safe_float(parts[47]) if len(parts) > 47 else None

            if current_price <= 0:
                return {}

            # 计算涨跌幅（如果API返回的为0但有昨收价）
            if change_pct == 0 and prev_close > 0 and current_price > 0:
                change_pct = round((current_price - prev_close) / prev_close * 100, 2)
                change_amt = round(current_price - prev_close, 2)

            logger.info(f"腾讯API美股行情 {code}: price={current_price}, change={change_pct}%")
            return {
                "code": code,
                "name": name,
                "current_price": current_price,
                "change_pct": change_pct,
                "change_amt": change_amt,
                "volume": volume,
                "amount": amount,
                "high": high,
                "low": low,
                "open": open_price,
                "close": prev_close,
                "turn_over_rate": None,
                "pe_ttm": pe,
                "pb": pb,
                "total_mv": market_cap,
                "circ_mv": None,
                "market": "美股",
                "currency": "USD",
            }
        except Exception as e:
            logger.debug(f"腾讯API获取美股失败 {code}: {e}")
            return {}

    def _fetch_sina(self, code: str) -> dict:
        """通过新浪API获取美股数据（备用）"""
        try:
            # 新浪美股API格式
            url = f"https://hq.sinajs.cn/list=gb_{code.lower()}"
            headers = {"Referer": "https://finance.sina.com.cn"}
            r = requests.get(url, headers=headers, timeout=self.timeout)
            text = r.text.strip()

            if not text or '=""' in text:
                return {}

            # 解析新浪API返回的数据
            match = re.search(r'gb_\w+="([^"]+)"', text)
            if not match:
                return {}

            parts = match.group(1).split(",")
            if len(parts) < 30:
                return {}

            # 新浪美股字段索引
            # 0: 英文名称
            # 1: 中文名称
            # 2: 当前价格
            # 3: 涨跌额
            # 4: 涨跌幅 (%)
            # 5: 最高价
            # 6: 最低价
            # 7: 今开
            # 8: 昨收
            # 9: 成交量
            # 10: 成交额
            # 11-29: 其他数据

            name = parts[0] if parts[0] else code
            current_price = self._safe_float(parts[2])
            change_amt = self._safe_float(parts[3])
            change_pct = self._safe_float(parts[4])
            high = self._safe_float(parts[5])
            low = self._safe_float(parts[6])
            open_price = self._safe_float(parts[7])
            prev_close = self._safe_float(parts[8])
            volume = self._safe_float(parts[9])
            amount = self._safe_float(parts[10])

            if current_price <= 0:
                return {}

            logger.info(f"新浪API美股行情 {code}: price={current_price}, change={change_pct}%")
            return {
                "code": code,
                "name": name,
                "current_price": current_price,
                "change_pct": change_pct,
                "change_amt": change_amt,
                "volume": volume,
                "amount": amount,
                "high": high,
                "low": low,
                "open": open_price,
                "close": prev_close,
                "turn_over_rate": None,
                "pe_ttm": None,
                "pb": None,
                "total_mv": None,
                "circ_mv": None,
                "market": "美股",
                "currency": "USD",
            }
        except Exception as e:
            logger.debug(f"新浪API获取美股失败 {code}: {e}")
            return {}

    @staticmethod
    def _safe_float(val) -> Optional[float]:
        """安全转换为浮点数"""
        if val is None or val == "" or val == "-":
            return None
        try:
            v = float(val)
            return v if v == v else None  # NaN check
        except (ValueError, TypeError):
            return None


# 全局实例
_us_stock_provider = None


def get_us_stock_provider() -> USStockDataProvider:
    """获取全局美股数据提供者实例"""
    global _us_stock_provider
    if _us_stock_provider is None:
        _us_stock_provider = USStockDataProvider()
    return _us_stock_provider
