"""回测报告生成器"""

from typing import Optional
from datetime import datetime
from loguru import logger


class BacktestReportGenerator:
    """回测报告生成器"""

    @staticmethod
    def generate_markdown_report(result: dict, title: str = "回测报告") -> str:
        """生成 Markdown 格式回测报告

        Args:
            result: 回测结果 dict
            title: 报告标题
        """
        lines = [
            f"# {title}",
            f"",
            f"**生成时间**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"",
            "## 核心绩效指标",
            "",
            "| 指标 | 值 |",
            "|------|------|",
            f"| 年化收益率 | {result.get('annual_return', 'N/A'):.2%} |" if isinstance(result.get('annual_return'), (int, float)) else "| 年化收益率 | N/A |",
            f"| 最大回撤 | {result.get('max_drawdown', 'N/A'):.2%} |" if isinstance(result.get('max_drawdown'), (int, float)) else "| 最大回撤 | N/A |",
            f"| 夏普比率 | {result.get('sharpe_ratio', 'N/A')} |",
            f"| Sortino 比率 | {result.get('sortino_ratio', 'N/A')} |",
            f"| Calmar 比率 | {result.get('calmar_ratio', 'N/A')} |",
            f"| 胜率 | {result.get('win_rate', 'N/A'):.2%} |" if isinstance(result.get('win_rate'), (int, float)) else "| 胜率 | N/A |",
        ]

        if "alpha" in result:
            lines.extend([
                f"| Alpha | {result['alpha']} |",
                f"| Beta | {result['beta']} |",
            ])

        if "information_ratio" in result:
            lines.append(f"| 信息比率 | {result['information_ratio']} |")

        # 交易统计
        lines.extend([
            "",
            "## 交易统计",
            "",
            "| 项目 | 值 |",
            "|------|------|",
            f"| 初始资金 | ¥{result.get('initial_capital', 'N/A'):,.0f} |" if isinstance(result.get('initial_capital'), (int, float)) else "| 初始资金 | N/A |",
            f"| 最终资金 | ¥{result.get('final_capital', 'N/A'):,.0f} |" if isinstance(result.get('final_capital'), (int, float)) else "| 最终资金 | N/A |",
            f"| 总交易次数 | {result.get('total_trades', 'N/A')} |",
            f"| 总手续费 | ¥{result.get('total_commission', 'N/A'):,.2f} |" if isinstance(result.get('total_commission'), (int, float)) else "| 总手续费 | N/A |",
            f"| 总滑点 | ¥{result.get('total_slippage', 'N/A'):,.2f} |" if isinstance(result.get('total_slippage'), (int, float)) else "| 总滑点 | N/A |",
        ])

        # 风险提示
        lines.extend([
            "",
            "## 风险提示",
            "",
            "> 过往回测表现不代表未来收益。股市有风险，投资需谨慎。",
            "",
            "---",
            "*本报告由 AETF-Agent 自动生成，不构成任何投资建议。*",
        ])

        return "\n".join(lines)

    @staticmethod
    def generate_summary(result: dict) -> dict:
        """生成回测摘要（用于 API 返回）"""
        return {
            "annual_return": result.get("annual_return"),
            "max_drawdown": result.get("max_drawdown"),
            "sharpe_ratio": result.get("sharpe_ratio"),
            "sortino_ratio": result.get("sortino_ratio"),
            "calmar_ratio": result.get("calmar_ratio"),
            "win_rate": result.get("win_rate"),
            "alpha": result.get("alpha"),
            "beta": result.get("beta"),
            "information_ratio": result.get("information_ratio"),
            "total_trades": result.get("total_trades", 0),
            "initial_capital": result.get("initial_capital"),
            "final_capital": result.get("final_capital"),
        }
