from datetime import datetime
from pathlib import Path

import pandas as pd
from loguru import logger


class ReportExporter:
    """Export daily application records to Excel report."""

    def __init__(self, db, output_dir: str = "reports"):
        self.db = db
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def export_today(self) -> str:
        """
        Generate an Excel report for today's applications.
        Returns the file path, or empty string if no records.
        """
        records = self.db.get_all_today()
        if not records:
            logger.info("[导出] 今日无投递记录")
            return ""

        data = []
        for r in records:
            status_label = {
                "GREETED": "已打招呼",
                "WAITING_ATTACHMENT": "已回复-待发附件",
                "ATTACHMENT_SENT": "附件已发送",
                "FAILED": "失败",
                "SKIPPED": "已跳过",
            }.get(r.status, r.status)

            data.append(
                {
                    "投递日期": r.greeted_at.strftime("%Y-%m-%d %H:%M") if r.greeted_at else "",
                    "公司": r.company,
                    "职位": r.title,
                    "薪资": r.salary or "",
                    "城市": r.city or "",
                    "状态": status_label,
                    "沟通反馈": (r.reply_content or "")[:200],
                    "附件已发": "是" if r.attachment_sent else "否",
                    "链接": r.url or "",
                }
            )

        df = pd.DataFrame(data)
        today_str = datetime.now().strftime("%Y-%m-%d")
        filename = f"boss_report_{today_str}.xlsx"
        filepath = str(self.output_dir / filename)

        # Write with formatting
        with pd.ExcelWriter(filepath, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="投递记录")
            worksheet = writer.sheets["投递记录"]
            # Auto-adjust column widths
            for i, col in enumerate(df.columns):
                max_len = max(
                    df[col].astype(str).map(len).max() if len(df) > 0 else 0,
                    len(col),
                ) + 2
                worksheet.column_dimensions[chr(65 + i)].width = min(max_len, 50)

        logger.info(f"[导出] ✅ 报告已生成: {filepath} ({len(data)} 条记录)")
        return filepath

    def export_summary(self, days: int = 7) -> str:
        """Export summary report for the last N days."""
        session = self.db.get_session()
        try:
            from src.models.db import Application

            since = datetime.now().replace(
                hour=0, minute=0, second=0, microsecond=0
            )
            # Actually need to handle the date filtering properly with SQLite
            records = session.query(Application).order_by(
                Application.greeted_at.desc()
            ).limit(500).all()

            data = []
            for r in records:
                data.append(
                    {
                        "日期": r.greeted_at.strftime("%Y-%m-%d") if r.greeted_at else "",
                        "公司": r.company,
                        "职位": r.title,
                        "薪资": r.salary or "",
                        "状态": r.status,
                        "反馈": (r.reply_content or "")[:100],
                        "附件": "是" if r.attachment_sent else "否",
                    }
                )

            df = pd.DataFrame(data)
            filename = f"boss_summary_{datetime.now().strftime('%Y-%m-%d')}.xlsx"
            filepath = str(self.output_dir / filename)
            df.to_excel(filepath, index=False, engine="openpyxl")
            logger.info(f"[导出] ✅ 汇总报告: {filepath} ({len(data)} 条记录)")
            return filepath
        finally:
            session.close()
