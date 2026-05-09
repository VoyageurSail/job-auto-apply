"""PyQt5 desktop GUI for job-auto-apply."""
import sys
import threading
import yaml
from pathlib import Path
from datetime import datetime

from PyQt5.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout,
    QLabel, QLineEdit, QPushButton, QRadioButton, QTextEdit,
    QGroupBox, QFormLayout, QTimeEdit, QMessageBox, QListWidget,
    QListWidgetItem, QFrame, QSizePolicy, QAbstractItemView,
    QHeaderView,
)
from PyQt5.QtCore import Qt, QTimer, QTime, QThread, pyqtSignal
from PyQt5.QtGui import QFont, QColor, QPalette, QTextCursor

CONFIG_PATH = Path("config/settings.yaml")
FILTER_PATH = Path("config/filter_rules.yaml")


class RunThread(QThread):
    """Run platforms in background thread."""
    log_signal = pyqtSignal(str)
    finished_signal = pyqtSignal()

    def __init__(self, platform_names, keywords, cities, salary_min):
        super().__init__()
        self.platform_names = platform_names
        self.keywords = keywords
        self.cities = cities
        self.salary_min = salary_min

    def run(self):
        try:
            from src.scheduler import JobScheduler
            import yaml
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f)

            if self.keywords:
                cfg["search"]["keywords"] = self.keywords
            if self.cities:
                cfg["search"]["cities"] = self.cities
            if self.salary_min is not None:
                cfg["search"]["salary_min"] = self.salary_min

            s = JobScheduler(cfg)
            s.run_once(platform_names=self.platform_names)
        finally:
            self.finished_signal.emit()


class DesktopApp(QWidget):
    def __init__(self):
        super().__init__()
        self._running = False
        self._blacklist = []
        self._load_blacklist()
        self._init_ui()
        self._load_config_to_ui()
        self._start_timers()

    def _init_ui(self):
        self.setWindowTitle("job-auto-apply")
        self.setMinimumSize(720, 600)
        layout = QVBoxLayout()
        layout.setSpacing(8)

        # Stats row
        stats = QHBoxLayout()
        self._stat_total = QLabel("0")
        self._stat_applied = QLabel("0")
        self._stat_skipped = QLabel("0")
        self._stat_failed = QLabel("0")
        for label, obj in [("总计", self._stat_total), ("投递成功", self._stat_applied),
                           ("已过滤", self._stat_skipped), ("失败", self._stat_failed)]:
            box = QFrame()
            box.setFrameShape(QFrame.StyledPanel)
            box_layout = QVBoxLayout(box)
            num = QLabel("0")
            num.setStyleSheet("font-size:24px;font-weight:bold;color:#3b82f6;")
            num.setAlignment(Qt.AlignCenter)
            desc = QLabel(label)
            desc.setAlignment(Qt.AlignCenter)
            desc.setStyleSheet("color:#666;font-size:12px;")
            box_layout.addWidget(num)
            box_layout.addWidget(desc)
            stats.addWidget(box)
            if label == "总计":
                self._stat_total = num
            elif label == "投递成功":
                self._stat_applied = num
                num.setStyleSheet("font-size:24px;font-weight:bold;color:#22c55e;")
            elif label == "已过滤":
                self._stat_skipped = num
                num.setStyleSheet("font-size:24px;font-weight:bold;color:#f59e0b;")
            elif label == "失败":
                self._stat_failed = num
                num.setStyleSheet("font-size:24px;font-weight:bold;color:#ef4444;")

        layout.addLayout(stats)

        # Config form
        form = QGridLayout()
        form.setSpacing(6)

        # Platform selection
        platform_group = QGroupBox("选择平台")
        plat_layout = QHBoxLayout()
        self._plat_btns = {}
        for name, label in [("51job", "前程无忧"), ("zhaopin", "智联招聘"),
                            ("liepin", "猎聘"), ("boss", "Boss直聘")]:
            btn = QRadioButton(label)
            plat_layout.addWidget(btn)
            self._plat_btns[name] = btn
        self._plat_btns["51job"].setChecked(True)
        platform_group.setLayout(plat_layout)
        form.addWidget(platform_group, 0, 0, 1, 2)

        # Keywords
        form.addWidget(QLabel("关键词 (逗号分隔)"), 1, 0)
        self._kw = QLineEdit()
        form.addWidget(self._kw, 1, 1)

        # Cities
        form.addWidget(QLabel("城市 (逗号分隔)"), 2, 0)
        self._ci = QLineEdit()
        form.addWidget(self._ci, 2, 1)

        # Salary min
        form.addWidget(QLabel("薪资下限 (元)"), 3, 0)
        self._sal = QLineEdit()
        form.addWidget(self._sal, 3, 1)

        layout.addLayout(form)

        # Action buttons
        actions = QHBoxLayout()
        self._run_btn = QPushButton("开始投递")
        self._run_btn.setStyleSheet("background:#22c55e;color:#fff;font-weight:bold;padding:8px 24px;")
        self._run_btn.clicked.connect(self._start_run)
        actions.addWidget(self._run_btn)

        self._report_btn = QPushButton("导出报告")
        self._report_btn.clicked.connect(self._export_report)
        actions.addWidget(self._report_btn)

        self._status_label = QLabel("")
        self._status_label.setStyleSheet("color:#22c55e;")
        actions.addWidget(self._status_label)
        actions.addStretch()
        layout.addLayout(actions)

        # Blacklist
        bl_box = QGroupBox("公司黑名单")
        bl_layout = QVBoxLayout()
        bl_input_row = QHBoxLayout()
        self._bl_input = QLineEdit()
        self._bl_input.setPlaceholderText("输入公司关键词，回车添加")
        self._bl_input.returnPressed.connect(self._add_blacklist)
        bl_input_row.addWidget(self._bl_input)
        bl_add_btn = QPushButton("添加")
        bl_add_btn.clicked.connect(self._add_blacklist)
        bl_input_row.addWidget(bl_add_btn)
        bl_layout.addLayout(bl_input_row)

        self._bl_list = QListWidget()
        bl_layout.addWidget(self._bl_list)

        bl_btn_row = QHBoxLayout()
        bl_del_btn = QPushButton("删除选中")
        bl_del_btn.clicked.connect(self._remove_blacklist)
        bl_btn_row.addWidget(bl_del_btn)
        bl_save_btn = QPushButton("保存黑名单")
        bl_save_btn.clicked.connect(self._save_blacklist)
        bl_btn_row.addWidget(bl_save_btn)
        bl_layout.addLayout(bl_btn_row)
        bl_box.setLayout(bl_layout)
        layout.addWidget(bl_box)

        # Schedule
        sched_layout = QHBoxLayout()
        sched_layout.addWidget(QLabel("定时运行时间:"))
        self._sched_time = QTimeEdit()
        self._sched_time.setTime(QTime(9, 0))
        self._sched_time.setDisplayFormat("HH:mm")
        sched_layout.addWidget(self._sched_time)
        sched_set_btn = QPushButton("设定")
        sched_set_btn.clicked.connect(self._set_schedule)
        sched_layout.addWidget(sched_set_btn)
        sched_clr_btn = QPushButton("取消")
        sched_clr_btn.clicked.connect(self._clear_schedule)
        sched_layout.addWidget(sched_clr_btn)
        self._sched_status = QLabel("")
        self._sched_status.setStyleSheet("color:#666;")
        sched_layout.addWidget(self._sched_status)
        sched_layout.addStretch()
        layout.addLayout(sched_layout)

        # Log viewer
        log_label = QLabel("运行日志")
        log_label.setStyleSheet("font-weight:bold;")
        layout.addWidget(log_label)
        self._log = QTextEdit()
        self._log.setReadOnly(True)
        self._log.setFont(QFont("Consolas", 10))
        self._log.setStyleSheet("background:#1a1a2e;color:#a0aec0;")
        self._log.setMinimumHeight(180)
        layout.addWidget(self._log)

        self.setLayout(layout)

    def _load_blacklist(self):
        try:
            with open(FILTER_PATH, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            self._blacklist = data.get("blacklist_companies", [])
        except Exception:
            self._blacklist = []

    def _load_config_to_ui(self):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                cfg = yaml.safe_load(f) or {}
            search = cfg.get("search", {})
            if search.get("keywords"):
                self._kw.setText(", ".join(search["keywords"]))
            if search.get("cities"):
                self._ci.setText(", ".join(search["cities"]))
            if search.get("salary_min"):
                self._sal.setText(str(search["salary_min"]))
        except Exception:
            pass

        for item in self._blacklist:
            self._bl_list.addItem(item)

        # Load schedule
        sched_file = Path("data/schedule.txt")
        if sched_file.exists():
            t = sched_file.read_text("utf-8").strip()
            try:
                self._sched_time.setTime(QTime.fromString(t, "HH:mm"))
                self._sched_status.setText(f"定时已设定: 每个工作日 {t}")
            except Exception:
                pass

    def _start_timers(self):
        self._update_stats()
        self._timer = QTimer()
        self._timer.timeout.connect(self._update_stats)
        self._timer.start(15000)

    def _update_stats(self):
        if self._running:
            return
        try:
            from src.models.db import Database
            db = Database()
            records = db.get_all_today()
            total = len(records)
            applied = sum(1 for r in records if r.status == "GREETED")
            skipped = sum(1 for r in records if r.status == "SKIPPED")
            failed = sum(1 for r in records if r.status == "FAILED")
            self._stat_total.setText(str(total))
            self._stat_applied.setText(str(applied))
            self._stat_skipped.setText(str(skipped))
            self._stat_failed.setText(str(failed))
        except Exception:
            pass

    def _log_line(self, text):
        self._log.append(text)
        cursor = self._log.textCursor()
        cursor.movePosition(QTextCursor.End)
        self._log.setTextCursor(cursor)

    def _get_selected_platform(self):
        for name, btn in self._plat_btns.items():
            if btn.isChecked():
                return name
        return None

    def _start_run(self):
        if self._running:
            return
        platform = self._get_selected_platform()
        if not platform:
            QMessageBox.warning(self, "提示", "请先选择平台")
            return

        kw_text = self._kw.text().strip()
        ci_text = self._ci.text().strip()
        sal_text = self._sal.text().strip()

        keywords = [k.strip() for k in kw_text.split(",") if k.strip()] if kw_text else None
        cities = [c.strip() for c in ci_text.split(",") if c.strip()] if ci_text else None
        salary_min = int(sal_text) if sal_text else None

        self._running = True
        self._run_btn.setEnabled(False)
        self._run_btn.setText("运行中...")
        self._status_label.setText("运行中...")
        self._log.clear()
        self._log_line("正在启动...")

        self._thread = RunThread([platform], keywords, cities, salary_min)
        self._thread.log_signal.connect(self._log_line)
        self._thread.finished_signal.connect(self._on_run_finished)
        self._thread.start()

    def _on_run_finished(self):
        self._running = False
        self._run_btn.setEnabled(True)
        self._run_btn.setText("开始投递")
        self._status_label.setText("")
        self._update_stats()

    def _export_report(self):
        try:
            from src.core.exporter import ReportExporter
            from src.models.db import Database
            db = Database()
            exporter = ReportExporter(db)
            path = exporter.export_today()
            if path:
                QMessageBox.information(self, "导出成功", f"报告已生成: {path}")
            else:
                QMessageBox.information(self, "提示", "今日无记录")
        except Exception as e:
            QMessageBox.warning(self, "导出失败", str(e))

    def _add_blacklist(self):
        text = self._bl_input.text().strip()
        if text:
            items = [self._bl_list.item(i).text() for i in range(self._bl_list.count())]
            if text not in items:
                self._bl_list.addItem(text)
            self._bl_input.clear()

    def _remove_blacklist(self):
        for item in self._bl_list.selectedItems():
            self._bl_list.takeItem(self._bl_list.row(item))

    def _save_blacklist(self):
        items = [self._bl_list.item(i).text() for i in range(self._bl_list.count())]
        try:
            with open(FILTER_PATH, "r", encoding="utf-8") as f:
                rules = yaml.safe_load(f) or {}
            rules["blacklist_companies"] = items
            with open(FILTER_PATH, "w", encoding="utf-8") as f:
                yaml.dump(rules, f, allow_unicode=True, default_flow_style=False)
            QMessageBox.information(self, "成功", "黑名单已保存")
        except Exception as e:
            QMessageBox.warning(self, "错误", f"保存失败: {e}")

    def _set_schedule(self):
        t = self._sched_time.time().toString("HH:mm")
        Path("data/schedule.txt").parent.mkdir(exist_ok=True)
        Path("data/schedule.txt").write_text(t, encoding="utf-8")
        self._sched_status.setText(f"定时已设定: 每个工作日 {t}")
        self._start_scheduler(t)

    def _clear_schedule(self):
        f = Path("data/schedule.txt")
        if f.exists():
            f.unlink()
        self._sched_status.setText("定时已取消")

    def _start_scheduler(self, time_str):
        from apscheduler.schedulers.background import BackgroundScheduler
        from apscheduler.triggers.cron import CronTrigger
        hour, minute = time_str.split(":")
        sched = BackgroundScheduler(daemon=True)
        sched.add_job(
            self._scheduled_run,
            CronTrigger(hour=int(hour), minute=int(minute), day_of_week="mon-fri"),
            max_instances=1, coalesce=True,
        )
        sched.start()

    def _scheduled_run(self):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = yaml.safe_load(f)
        from src.scheduler import JobScheduler
        JobScheduler(cfg).run_once()


def start():
    app = QApplication(sys.argv)
    window = DesktopApp()
    window.show()
    sys.exit(app.exec_())
