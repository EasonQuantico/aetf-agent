"""模拟券商（滑点 + 手续费）

模拟 ETF / 股票 真实交易环境
费率标准（2025年）：
  - 佣金：万2.5 双向（最低5元）
  - 印花税：ETF免征（股票卖出0.05%，本系统暂不涉及）
  - 过户费：沪市ETF/股票买卖双向万0.1；深市免征
  - 滑点：万1（非实际费用，模拟成交偏差）
"""

from dataclasses import dataclass, field
from typing import Optional
from loguru import logger

from app.config.settings import backtest_config


def is_shanghai_market(code: str) -> bool:
    """根据证券代码判断是否为沪市标的

    沪市代码规则：
      - 股票：6 开头（600xxx/601xxx/603xxx/605xxx）
      - ETF：51/56/58 开头（510xxx/511xxx/512xxx/513xxx/515xxx/516xxx/518xxx/560xxx/580xxx）
    深市代码规则：
      - 股票：0/3 开头（000xxx/001xxx/002xxx/003xxx/300xxx/301xxx）
      - ETF：15/16 开头（159xxx/160xxx）
    """
    code = code.strip()
    if not code:
        return False
    first = code[0]
    if first == "6":
        return True
    if len(code) >= 2 and code[:2] in ("51", "56", "58"):
        return True
    return False


@dataclass
class Trade:
    """交易记录"""
    code: str
    direction: str          # "buy" / "sell"
    price: float            # 成交价格（含滑点）
    quantity: int           # 成交数量
    commission: float       # 佣金
    transfer_fee: float     # 过户费（沪市收取，深市为0）
    slippage: float         # 滑点金额
    timestamp: str = ""
    market: str = ""        # "SH" 沪市 / "SZ" 深市

    @property
    def total_fee(self) -> float:
        """总手续费 = 佣金 + 过户费"""
        return self.commission + self.transfer_fee


@dataclass
class Position:
    """持仓"""
    code: str
    quantity: int = 0
    avg_cost: float = 0.0  # 平均成本
    market_value: float = 0.0


class SimulatedBroker:
    """模拟券商

    ETF / 股票 交易费率标准（2025年）：
    - 佣金：买卖双向，万1~万3（默认万2.5 = 0.025%），最低5元/笔
    - 印花税：ETF免征（仅股票卖出收取0.05%）
    - 过户费：沪市ETF/股票买卖双向万0.1（0.001%）；深市免征
             根据证券代码自动判断市场，沪市收取、深市跳过
    - 滑点：买入价上浮、卖出价下浮（默认万1）

    买卖双边费率统一：
    - 买入总费 = 佣金 + 过户费（沪市）/ 佣金（深市）
    - 卖出总费 = 佣金 + 过户费（沪市）/ 佣金（深市）
    - 佣金 = max(成交金额 × 佣金率, 最低佣金)
    - 过户费 = 成交金额 × 过户费率（仅沪市）；深市为 0
    """

    def __init__(
        self,
        commission_rate: Optional[float] = None,
        transfer_fee_rate: Optional[float] = None,
        slippage_rate: Optional[float] = None,
        min_commission: float = 5.0,     # 最低佣金 5 元
        lot_size: int = 100,             # 最小交易单位
        initial_capital: Optional[float] = None,
    ):
        self.commission_rate = commission_rate or backtest_config.commission_rate
        self.transfer_fee_rate = transfer_fee_rate or backtest_config.transfer_fee_rate
        self.slippage_rate = slippage_rate or backtest_config.slippage_rate
        self.min_commission = min_commission
        self.lot_size = lot_size
        self.initial_capital = initial_capital or backtest_config.initial_capital

        # 状态
        self.cash = self.initial_capital
        self.positions: dict[str, Position] = {}
        self.trades: list[Trade] = []
        self.total_commission = 0.0
        self.total_transfer_fee = 0.0
        self.total_sh_transfer_fee = 0.0   # 沪市过户费汇总
        self.total_slippage = 0.0

    def reset(self):
        """重置券商状态"""
        self.cash = self.initial_capital
        self.positions = {}
        self.trades = []
        self.total_commission = 0.0
        self.total_transfer_fee = 0.0
        self.total_sh_transfer_fee = 0.0
        self.total_slippage = 0.0

    def _apply_slippage(self, price: float, direction: str) -> float:
        """应用滑点

        买入 → 价格上浮
        卖出 → 价格下浮
        """
        if direction == "buy":
            return round(price * (1 + self.slippage_rate), 4)
        else:
            return round(price * (1 - self.slippage_rate), 4)

    def _calculate_fees(self, amount: float, code: str) -> tuple[float, float, str]:
        """计算买卖双边统一费用

        Args:
            amount: 成交金额
            code: 证券代码，用于判断市场

        Returns:
            (commission, transfer_fee, market) 佣金、过户费、市场标识
        """
        commission = max(amount * self.commission_rate, self.min_commission)
        commission = round(commission, 2)

        sh = is_shanghai_market(code)
        market = "SH" if sh else "SZ"

        # 过户费：仅沪市收取，深市为0
        if sh:
            transfer_fee = round(amount * self.transfer_fee_rate, 2)
        else:
            transfer_fee = 0.0

        return commission, transfer_fee, market

    def buy(self, code: str, price: float, amount: Optional[float] = None,
            quantity: Optional[int] = None, timestamp: str = "") -> Optional[Trade]:
        """买入

        Args:
            code: ETF 代码
            price: 目标价格
            amount: 目标金额（与 quantity 二选一）
            quantity: 目标数量
            timestamp: 时间戳
        """
        # 计算成交价格（含滑点）
        exec_price = self._apply_slippage(price, "buy")

        # 计算数量
        if quantity is None:
            if amount is None:
                amount = self.cash * 0.95  # 默认用 95% 现金
            quantity = int(amount / (exec_price * self.lot_size)) * self.lot_size
            if quantity <= 0:
                return None

        # 计算总金额
        total_amount = exec_price * quantity

        # 计算手续费（佣金 + 过户费[沪市]，买卖双边统一）
        commission, transfer_fee, market = self._calculate_fees(total_amount, code)
        total_fee = commission + transfer_fee

        # 检查资金
        if total_amount + total_fee > self.cash:
            # 调整数量
            quantity = int((self.cash - total_fee) / (exec_price * self.lot_size)) * self.lot_size
            if quantity <= 0:
                return None
            total_amount = exec_price * quantity
            commission, transfer_fee, market = self._calculate_fees(total_amount, code)
            total_fee = commission + transfer_fee

        # 执行
        self.cash -= total_amount + total_fee

        # 更新持仓
        if code in self.positions:
            pos = self.positions[code]
            total_qty = pos.quantity + quantity
            pos.avg_cost = (pos.avg_cost * pos.quantity + exec_price * quantity) / total_qty
            pos.quantity = total_qty
        else:
            self.positions[code] = Position(code=code, quantity=quantity, avg_cost=exec_price)

        self.positions[code].market_value = exec_price * self.positions[code].quantity

        # 记录
        trade = Trade(
            code=code, direction="buy", price=exec_price,
            quantity=quantity, commission=commission,
            transfer_fee=transfer_fee,
            slippage=(exec_price - price) * quantity,
            timestamp=timestamp,
            market=market,
        )
        self.trades.append(trade)
        self.total_commission += commission
        self.total_transfer_fee += transfer_fee
        if market == "SH":
            self.total_sh_transfer_fee += transfer_fee
        self.total_slippage += trade.slippage

        return trade

    def sell(self, code: str, price: float, quantity: Optional[int] = None,
             ratio: Optional[float] = None, timestamp: str = "") -> Optional[Trade]:
        """卖出

        Args:
            code: ETF 代码
            price: 目标价格
            quantity: 卖出数量（与 ratio 二选一）
            ratio: 卖出比例 0-1
            timestamp: 时间戳
        """
        if code not in self.positions:
            return None

        pos = self.positions[code]
        if quantity is None:
            if ratio is not None:
                quantity = int(pos.quantity * ratio / self.lot_size) * self.lot_size
            else:
                quantity = pos.quantity  # 默认全部卖出

        if quantity <= 0 or quantity > pos.quantity:
            return None

        # 成交价格
        exec_price = self._apply_slippage(price, "sell")

        # 总金额
        total_amount = exec_price * quantity

        # 手续费（佣金 + 过户费[沪市]，买卖双边统一）
        commission, transfer_fee, market = self._calculate_fees(total_amount, code)
        total_fee = commission + transfer_fee

        # 执行
        self.cash += total_amount - total_fee

        # 更新持仓
        pos.quantity -= quantity
        pos.market_value = exec_price * pos.quantity
        if pos.quantity <= 0:
            del self.positions[code]

        # 记录
        trade = Trade(
            code=code, direction="sell", price=exec_price,
            quantity=quantity, commission=commission,
            transfer_fee=transfer_fee,
            slippage=(price - exec_price) * quantity,
            timestamp=timestamp,
            market=market,
        )
        self.trades.append(trade)
        self.total_commission += commission
        self.total_transfer_fee += transfer_fee
        if market == "SH":
            self.total_sh_transfer_fee += transfer_fee
        self.total_slippage += trade.slippage

        return trade

    def get_portfolio_value(self, prices: dict[str, float]) -> float:
        """获取组合总市值

        Args:
            prices: {code: current_price}
        """
        total = self.cash
        for code, pos in self.positions.items():
            price = prices.get(code, pos.avg_cost)
            total += price * pos.quantity
        return round(total, 2)

    def get_portfolio_weights(self, prices: dict[str, float]) -> dict[str, float]:
        """获取组合权重"""
        total_value = self.get_portfolio_value(prices)
        if total_value == 0:
            return {}

        weights = {}
        for code, pos in self.positions.items():
            price = prices.get(code, pos.avg_cost)
            weights[code] = round(price * pos.quantity / total_value, 4)

        return weights
