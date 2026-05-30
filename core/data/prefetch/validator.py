"""预加载数据完整性验证程序

检查每次盘前预加载的数据是否完整、字段是否缺失。
可独立运行: python -m core.data.prefetch.validator
"""

import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd
from loguru import logger
from pydantic import BaseModel, Field

from core.data.prefetch.store import PrefetchStore, get_prefetch_store


# ── 验证结果模型 ───────────────────────────────────────────

class CheckResult(BaseModel):
    """单个检查项的结果"""
    name: str = Field(description="检查项名称")
    passed: bool = Field(description="是否通过")
    record_count: int = Field(default=0, description="实际记录数")
    min_required: int = Field(default=0, description="最小要求记录数")
    null_rate: float = Field(default=0.0, description="关键字段空值率")
    details: str = Field(default="", description="说明")


class ValidationReport(BaseModel):
    """完整验证报告"""
    fetch_date: str = Field(description="预加载日期")
    validate_time: str = Field(description="验证执行时间")
    overall_passed: bool = Field(description="是否全部通过")
    total_checks: int = Field(description="检查总项数")
    passed_checks: int = Field(description="通过项数")
    failed_checks: list[str] = Field(default_factory=list, description="失败项名称列表")
    checks: list[CheckResult] = Field(default_factory=list, description="各检查项详情")
    summary: str = Field(default="", description="人类可读摘要")


# ── 验证器 ─────────────────────────────────────────────────

class PrefetchValidator:
    """预加载数据完整性验证"""

    def __init__(self, store: Optional[PrefetchStore] = None):
        self.store = store or get_prefetch_store()

    def validate_all(self) -> ValidationReport:
        """运行全部验证检查，返回报告"""
        checks = [
            self.check_etf_spot(),
            self.check_stock_quotes(),
            self.check_stock_fund_flow(),
            self.check_northbound_flow(),
            self.check_sector_fund_flow(),
            self.check_industry_sectors(),
            self.check_concept_sectors(),
            self.check_cailian_news(),
            self.check_etf_histories(),
            self.check_index_histories(),
        ]

        passed = [c for c in checks if c.passed]
        failed = [c for c in checks if not c.passed]
        failed_names = [c.name for c in failed]

        report = ValidationReport(
            fetch_date=datetime.now().strftime("%Y-%m-%d"),
            validate_time=datetime.now().isoformat(),
            overall_passed=len(failed) == 0,
            total_checks=len(checks),
            passed_checks=len(passed),
            failed_checks=failed_names,
            checks=checks,
            summary=self._build_summary(checks),
        )

        # 打印报告
        self._print_report(report)
        return report

    # ── 各项检查 ───────────────────────────────────────────

    def check_etf_spot(self) -> CheckResult:
        """ETF 行情快照"""
        return self._check_dataframe(
            key="etf_spot",
            name="ETF行情",
            min_records=100,
            critical_fields=["code"],
            price_field="current_price",
            min_price_ratio=0.80,
        )

    def check_stock_quotes(self) -> CheckResult:
        """个股全量行情"""
        df = self.store.get("stock_quotes")
        if df is None or df.empty:
            return CheckResult(name="个股行情", passed=False, details="数据不存在")

        # 东方财富直连返回的列名可能是中文
        code_col = "代码" if "代码" in df.columns else ("code" if "code" in df.columns else None)
        price_col = None
        for col in ["最新价", "current_price", "最新价"]:
            if col in df.columns:
                price_col = col
                break

        if code_col is None:
            return CheckResult(
                name="个股行情", passed=False,
                record_count=len(df), details="缺少代码列",
            )

        null_rate = 0.0
        if price_col:
            null_rate = float(df[price_col].isna().mean())

        passed = len(df) >= 3000 and null_rate < 0.30
        return CheckResult(
            name="个股行情",
            passed=passed,
            record_count=len(df),
            min_required=3000,
            null_rate=round(null_rate, 4),
            details="" if passed else f"记录不足或空值率过高(null_rate={null_rate:.2%})",
        )

    def check_stock_fund_flow(self) -> CheckResult:
        """个股资金流向"""
        return self._check_dataframe(
            key="stock_fund_flow",
            name="资金流向",
            min_records=1000,
            critical_fields=[],  # 列名不固定，只检查记录数
        )

    def check_northbound_flow(self) -> CheckResult:
        """北向资金"""
        return self._check_dataframe(
            key="northbound_flow",
            name="北向资金",
            min_records=1,
            critical_fields=[],
        )

    def check_sector_fund_flow(self) -> CheckResult:
        """板块资金流向"""
        return self._check_dataframe(
            key="sector_fund_flow",
            name="板块资金",
            min_records=10,
            critical_fields=[],
        )

    def check_industry_sectors(self) -> CheckResult:
        """行业板块"""
        df = self.store.get("industry_sectors")
        if df is None or df.empty:
            return CheckResult(name="行业板块", passed=False, details="数据不存在")

        passed = len(df) >= 8
        return CheckResult(
            name="行业板块",
            passed=passed,
            record_count=len(df),
            min_required=8,
            details="" if passed else "行业板块不足8个",
        )

    def check_concept_sectors(self) -> CheckResult:
        """概念板块"""
        return self._check_dataframe(
            key="concept_sectors",
            name="概念板块",
            min_records=30,
            critical_fields=[],
        )

    def check_cailian_news(self) -> CheckResult:
        """财联社新闻"""
        return self._check_dataframe(
            key="cailian_news",
            name="财联社新闻",
            min_records=1,
            critical_fields=[],
        )

    def check_etf_histories(self) -> CheckResult:
        """内置 ETF 池历史 K 线"""
        from core.data.astock.provider import _BUILTIN_ETF_POOL
        codes = list({etf["code"] for etf in _BUILTIN_ETF_POOL})
        total = len(codes)

        valid = 0
        min_klines = 20
        too_short = 0

        for code in codes:
            df = self.store.get(f"etf_hist_{code}")
            if df is not None and not df.empty:
                if len(df) >= min_klines:
                    valid += 1
                else:
                    too_short += 1

        ratio = valid / total if total > 0 else 0
        passed = ratio >= 0.60
        details_parts = []
        if not passed:
            details_parts.append(f"有效率 {ratio:.1%} < 60%")
        if too_short > 0:
            details_parts.append(f"{too_short} 只 K 线不足 {min_klines} 条")

        return CheckResult(
            name="ETF历史K线",
            passed=passed,
            record_count=valid,
            min_required=int(total * 0.6),
            details=", ".join(details_parts) if details_parts else f"{valid}/{total} 只有效",
        )

    def check_index_histories(self) -> CheckResult:
        """指数历史 K 线"""
        from core.data.prefetch.fetcher import _INDEX_SYMBOLS
        total = len(_INDEX_SYMBOLS)
        valid = 0
        min_klines = 250

        for symbol in _INDEX_SYMBOLS:
            df = self.store.get(f"index_hist_{symbol}")
            if df is not None and not df.empty and len(df) >= min_klines:
                valid += 1

        passed = valid >= 2
        return CheckResult(
            name="指数历史",
            passed=passed,
            record_count=valid,
            min_required=2,
            details="" if passed else f"仅 {valid}/{total} 个指数有效",
        )

    # ── 内部方法 ───────────────────────────────────────────

    def _check_dataframe(
        self,
        key: str,
        name: str,
        min_records: int,
        critical_fields: list[str],
        price_field: Optional[str] = None,
        min_price_ratio: float = 0.0,
    ) -> CheckResult:
        """通用 DataFrame 检查"""
        df = self.store.get(key)
        if df is None or df.empty:
            return CheckResult(name=name, passed=False, details="数据不存在")

        # 记录数检查
        count_ok = len(df) >= min_records

        # 关键字段空值率
        null_rate = 0.0
        fields_to_check = critical_fields.copy()
        if price_field and price_field in df.columns:
            fields_to_check.append(price_field)

        if fields_to_check:
            existing = [f for f in fields_to_check if f in df.columns]
            if existing:
                null_rate = float(df[existing].isna().any(axis=1).mean())

        # 价格字段正数比例
        price_ok = True
        if price_field and price_field in df.columns:
            non_null = df[price_field].dropna()
            if len(non_null) > 0:
                positive_ratio = (non_null > 0).mean()
                price_ok = positive_ratio >= min_price_ratio

        passed = count_ok and price_ok and null_rate < 0.50
        details_parts = []
        if not count_ok:
            details_parts.append(f"记录 {len(df)} < {min_records}")
        if not price_ok:
            details_parts.append("价格正数比例不足")
        if null_rate >= 0.50:
            details_parts.append(f"空值率 {null_rate:.1%}")

        return CheckResult(
            name=name,
            passed=passed,
            record_count=len(df),
            min_required=min_records,
            null_rate=round(null_rate, 4),
            details=", ".join(details_parts) if details_parts else "",
        )

    @staticmethod
    def _build_summary(checks: list[CheckResult]) -> str:
        """构建人类可读摘要"""
        lines = []
        for c in checks:
            tag = "[PASS]" if c.passed else "[FAIL]"
            info = f"{c.record_count}条"
            if c.null_rate > 0:
                info += f", 空值率{c.null_rate:.1%}"
            if c.details:
                info += f" ({c.details})"
            lines.append(f"  {tag} {c.name}: {info}")
        return "\n".join(lines)

    @staticmethod
    def _print_report(report: ValidationReport) -> None:
        """打印验证报告到控制台"""
        print("\n" + "=" * 50)
        print(f"  盘前预加载数据验证报告")
        print(f"  日期: {report.fetch_date}")
        print(f"  时间: {report.validate_time}")
        print("=" * 50)
        for c in report.checks:
            tag = "\u2705" if c.passed else "\u274c"
            info = f"{c.record_count}条"
            if c.null_rate > 0:
                info += f", 空值率{c.null_rate:.1%}"
            if c.details:
                info += f" ({c.details})"
            print(f"  {tag} {c.name}: {info}")
        print("-" * 50)
        status = "\u2705 全部通过" if report.overall_passed else "\u26a0\ufe0f 存在失败项"
        print(f"  总计: {report.passed_checks}/{report.total_checks} 通过 | {status}")
        if report.failed_checks:
            print(f"  失败项: {', '.join(report.failed_checks)}")
        print("=" * 50 + "\n")


# ── 独立运行入口 ───────────────────────────────────────────

def main():
    """独立运行验证"""
    store = get_prefetch_store()
    store.load_from_disk()
    validator = PrefetchValidator(store)
    report = validator.validate_all()
    sys.exit(0 if report.overall_passed else 1)


if __name__ == "__main__":
    main()
