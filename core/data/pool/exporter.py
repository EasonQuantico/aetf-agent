"""Excel export with styling for ETF and Stock data."""

import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Optional
from loguru import logger

from core.data.pool.config import PoolConfig


class ExcelExporter:
    """Excel exporter with color styling."""

    def __init__(self, config: PoolConfig):
        """Initialize exporter.

        Args:
            config: Pool configuration
        """
        self.config = config
        self.config.export_dir.mkdir(parents=True, exist_ok=True)

    def export_etf_pool(self, df: pd.DataFrame, filename: Optional[str] = None) -> Optional[Path]:
        """Export ETF pool to Excel with T+0 highlighting and change% gradient.

        Args:
            df: ETF pool DataFrame
            filename: Custom filename (default: YYYY-MM-DDETF.xlsx)

        Returns:
            Path to exported file, or None if failed
        """
        if df.empty:
            logger.warning("ETF pool: empty DataFrame, skipping export")
            return None

        if filename is None:
            filename = f"{datetime.now().strftime('%Y-%m-%d')}ETF.xlsx"

        filepath = self.config.export_dir / filename

        try:
            # Select and order columns for export
            export_cols = ["code", "name", "industry", "sub_industry", "close", "change_pct", "volume_amount", "turnover_rate", "market", "is_t0"]
            available_cols = [col for col in export_cols if col in df.columns]
            export_df = df[available_cols].copy()

            # Rename columns for Chinese display
            col_rename = {
                "code": "代码",
                "name": "名称",
                "industry": "行业",
                "sub_industry": "赛道",
                "close": "收盘价",
                "change_pct": "涨跌幅(%)",
                "volume_amount": "成交额",
                "turnover_rate": "换手率",
                "market": "市场",
                "is_t0": "T+0",
            }
            export_df = export_df.rename(columns=col_rename)

            # Write to Excel with styling
            with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
                export_df.to_excel(writer, index=False, sheet_name="ETF数据池")

                # Apply styling
                workbook = writer.book
                worksheet = writer.sheets["ETF数据池"]

                from openpyxl.styles import PatternFill, Font

                # T+0 ETF blue marking (#D6E4FF)
                t0_fill = PatternFill(start_color="D6E4FF", end_color="D6E4FF", fill_type="solid")

                # Market color coding
                market_fills = {
                    "科创板": PatternFill(start_color="D6E4FF", end_color="D6E4FF", fill_type="solid"),
                    "港股": PatternFill(start_color="FFE0B2", end_color="FFE0B2", fill_type="solid"),
                    "美股": PatternFill(start_color="D7CCC8", end_color="D7CCC8", fill_type="solid"),
                    "其他": PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid"),
                }

                # Change % gradient colors (红涨绿跌)
                change_fills = [
                    (10, PatternFill(start_color="C62828", end_color="C62828", fill_type="solid")),   # 10%+ 深红
                    (5, PatternFill(start_color="E53935", end_color="E53935", fill_type="solid")),    # 5~10%
                    (3, PatternFill(start_color="EF5350", end_color="EF5350", fill_type="solid")),    # 3~5%
                    (0, PatternFill(start_color="EF9A9A", end_color="EF9A9A", fill_type="solid")),    # 0~3% 浅红
                ]
                change_fills_neg = [
                    (-3, PatternFill(start_color="A5D6A7", end_color="A5D6A7", fill_type="solid")),   # 0~-3% 浅绿
                    (-5, PatternFill(start_color="66BB6A", end_color="66BB6A", fill_type="solid")),   # -3~-5%
                    (-10, PatternFill(start_color="43A047", end_color="43A047", fill_type="solid")),  # -5~-10%
                    (float("-inf"), PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")),  # -10%+ 深绿
                ]

                def _get_change_fill(value):
                    """Get fill color for change_pct value."""
                    try:
                        val = float(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return None
                    if val == 0:
                        return None  # White (no fill)
                    if val > 0:
                        for threshold, fill in change_fills:
                            if val >= threshold:
                                return fill
                        return change_fills[-1][1]  # 0~3%
                    else:
                        for threshold, fill in change_fills_neg:
                            if val >= threshold:
                                return fill
                        return change_fills_neg[-1][1]  # -10%+ deep green

                # Find column indices
                t0_col_idx = None
                change_col_idx = None
                for idx, col_name in enumerate(export_df.columns, 1):
                    if col_name == "T+0":
                        t0_col_idx = idx
                    elif col_name == "涨跌幅(%)":
                        change_col_idx = idx

                # Apply T+0 blue marking to entire rows
                if t0_col_idx:
                    for row_idx in range(2, len(export_df) + 2):  # Skip header
                        cell = worksheet.cell(row=row_idx, column=t0_col_idx)
                        if cell.value is True or str(cell.value).upper() == "TRUE":
                            for col in range(1, len(export_df.columns) + 1):
                                worksheet.cell(row=row_idx, column=col).fill = t0_fill

                # Apply change_pct gradient colors
                if change_col_idx:
                    for row_idx in range(2, len(export_df) + 2):
                        cell = worksheet.cell(row=row_idx, column=change_col_idx)
                        fill = _get_change_fill(cell.value)
                        if fill:
                            cell.fill = fill

                # Auto-adjust column widths
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width

            logger.info(f"ETF pool exported to {filepath}")
            return filepath

        except Exception as e:
            logger.error(f"ETF pool export failed: {e}")
            return None

    def export_stock_pool(self, df: pd.DataFrame, filename: Optional[str] = None) -> Optional[Path]:
        """Export stock pool to Excel with market color coding and change% gradient.

        Market colors:
        - 科创板 (688) → blue #D6E4FF
        - 港股 → orange #FFE0B2
        - 美股 → brown #D7CCC8
        - 其他 → grey #E0E0E0

        Args:
            df: Stock pool DataFrame
            filename: Custom filename (default: YYYY-MM-DDStocks.xlsx)

        Returns:
            Path to exported file, or None if failed
        """
        if df.empty:
            logger.warning("Stock pool: empty DataFrame, skipping export")
            return None

        if filename is None:
            filename = f"{datetime.now().strftime('%Y-%m-%d')}Stocks.xlsx"

        filepath = self.config.export_dir / filename

        try:
            # Select and order columns for export
            export_cols = ["stock_code", "stock_name", "market", "industry", "sub_industry", "count", "current_price", "change_pct", "volume", "amount", "etf_list", "is_science_board"]
            available_cols = [col for col in export_cols if col in df.columns]
            export_df = df[available_cols].copy()

            # Rename columns for Chinese display
            col_rename = {
                "stock_code": "股票代码",
                "stock_name": "股票名称",
                "market": "市场",
                "industry": "行业",
                "sub_industry": "赛道",
                "count": "出现次数",
                "current_price": "收盘价",
                "change_pct": "涨跌幅(%)",
                "volume": "成交量",
                "amount": "成交额",
                "etf_list": "所属ETF",
                "is_science_board": "科创板",
            }
            export_df = export_df.rename(columns=col_rename)

            # Write to Excel with styling
            with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
                export_df.to_excel(writer, index=False, sheet_name="股票数据池")

                # Apply styling
                workbook = writer.book
                worksheet = writer.sheets["股票数据池"]

                from openpyxl.styles import PatternFill, Font

                # Market color coding fills
                market_fills = {
                    "科创板": PatternFill(start_color="D6E4FF", end_color="D6E4FF", fill_type="solid"),
                    "港股": PatternFill(start_color="FFE0B2", end_color="FFE0B2", fill_type="solid"),
                    "美股": PatternFill(start_color="D7CCC8", end_color="D7CCC8", fill_type="solid"),
                    "其他": PatternFill(start_color="E0E0E0", end_color="E0E0E0", fill_type="solid"),
                }

                # Change % gradient colors (红涨绿跌)
                change_fills = [
                    (10, PatternFill(start_color="C62828", end_color="C62828", fill_type="solid")),   # 10%+ 深红
                    (5, PatternFill(start_color="E53935", end_color="E53935", fill_type="solid")),    # 5~10%
                    (3, PatternFill(start_color="EF5350", end_color="EF5350", fill_type="solid")),    # 3~5%
                    (0, PatternFill(start_color="EF9A9A", end_color="EF9A9A", fill_type="solid")),    # 0~3% 浅红
                ]
                change_fills_neg = [
                    (-3, PatternFill(start_color="A5D6A7", end_color="A5D6A7", fill_type="solid")),   # 0~-3% 浅绿
                    (-5, PatternFill(start_color="66BB6A", end_color="66BB6A", fill_type="solid")),   # -3~-5%
                    (-10, PatternFill(start_color="43A047", end_color="43A047", fill_type="solid")),  # -5~-10%
                    (float("-inf"), PatternFill(start_color="2E7D32", end_color="2E7D32", fill_type="solid")),  # -10%+ 深绿
                ]

                def _get_change_fill(value):
                    """Get fill color for change_pct value."""
                    try:
                        val = float(value) if value is not None else 0
                    except (ValueError, TypeError):
                        return None
                    if val == 0:
                        return None  # White (no fill)
                    if val > 0:
                        for threshold, fill in change_fills:
                            if val >= threshold:
                                return fill
                        return change_fills[-1][1]  # 0~3%
                    else:
                        for threshold, fill in change_fills_neg:
                            if val >= threshold:
                                return fill
                        return change_fills_neg[-1][1]  # -10%+ deep green

                def _get_market_fill(market_value, science_value=None):
                    """Get fill color based on market type."""
                    mv = str(market_value).upper() if market_value else ""
                    if mv == "HK" or str(market_value) == "港股":
                        return market_fills["港股"]
                    elif mv == "US" or str(market_value) == "美股":
                        return market_fills["美股"]
                    elif mv == "A" or str(market_value) == "A股":
                        # Check science board
                        if science_value is True or str(science_value).upper() == "TRUE":
                            return market_fills["科创板"]
                        else:
                            return market_fills["其他"]
                    elif str(market_value) == "科创板":
                        return market_fills["科创板"]
                    else:
                        return market_fills.get(str(market_value), market_fills["其他"])

                # Find column indices
                market_col_idx = None
                science_col_idx = None
                change_col_idx = None
                for idx, col_name in enumerate(export_df.columns, 1):
                    if col_name == "市场":
                        market_col_idx = idx
                    elif col_name == "科创板":
                        science_col_idx = idx
                    elif col_name == "涨跌幅(%)":
                        change_col_idx = idx

                # Apply market color coding to entire rows
                if market_col_idx:
                    for row_idx in range(2, len(export_df) + 2):  # Skip header
                        market_cell = worksheet.cell(row=row_idx, column=market_col_idx)
                        science_cell = worksheet.cell(row=row_idx, column=science_col_idx) if science_col_idx else None
                        fill = _get_market_fill(market_cell.value, science_cell.value if science_cell else None)
                        if fill:
                            for col in range(1, len(export_df.columns) + 1):
                                worksheet.cell(row=row_idx, column=col).fill = fill

                # Apply change_pct gradient colors
                if change_col_idx:
                    for row_idx in range(2, len(export_df) + 2):
                        cell = worksheet.cell(row=row_idx, column=change_col_idx)
                        fill = _get_change_fill(cell.value)
                        if fill:
                            cell.fill = fill

                # Auto-adjust column widths
                for column in worksheet.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width

            logger.info(f"Stock pool exported to {filepath}")
            return filepath

        except Exception as e:
            logger.error(f"Stock pool export failed: {e}")
            return None
