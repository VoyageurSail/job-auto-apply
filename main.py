#!/usr/bin/env python3
"""
多平台自动投递系统

Usage:
    python main.py                   # 命令行模式（跑全部平台）
    python main.py --51job           # 前程无忧
    python main.py --zhaopin         # 智联招聘
    python main.py --liepin          # 猎聘
    python main.py --gui             # 启动桌面界面
    python main.py --report          # 导出今日报告
"""

import argparse
import sys
import time
from pathlib import Path

import yaml

PLATFORM_MAP = {
    "51job": "前程无忧",
    "zhaopin": "智联招聘",
    "liepin": "猎聘",
    "boss": "Boss直聘",
}


def load_config(path: str = "config/settings.yaml") -> dict:
    config_file = Path(path)
    if not config_file.exists():
        print(f"配置文件不存在: {path}")
        sys.exit(1)
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def setup():
    from src.utils.logger import setup_logger
    setup_logger()
    return load_config()


def run(platforms, config):
    from src.scheduler import JobScheduler
    s = JobScheduler(config)
    s.run_once(platform_names=platforms)


def main():
    parser = argparse.ArgumentParser(description="多平台自动投递系统")
    parser.add_argument("--report", action="store_true", help="导出今日报告")
    parser.add_argument("--gui", action="store_true", help="启动桌面界面")

    for pname in PLATFORM_MAP:
        parser.add_argument(f"--{pname}", action="store_true",
                            help=PLATFORM_MAP[pname])
    parser.add_argument("--all", action="store_true", help="全部配置的平台")

    args = parser.parse_args()

    if args.gui:
        from src.gui import start
        start()
        return 0

    config = setup()

    if args.report:
        from src.core.exporter import ReportExporter
        from src.models.db import Database
        db = Database()
        exporter = ReportExporter(db)
        path = exporter.export_today()
        print(f"报告: {path}" if path else "今日无记录")
        return 0

    selected = [k for k in PLATFORM_MAP if getattr(args, k, False)]
    if args.all:
        run(None, config)
    elif selected:
        run(selected, config)
    else:
        run(None, config)

    return 0


if __name__ == "__main__":
    sys.exit(main())
