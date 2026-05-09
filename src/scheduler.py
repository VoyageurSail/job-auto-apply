"""Multi-platform job application scheduler with parallel execution."""
import os
import time
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from loguru import logger

from src.models.db import Database, ApplicationStatus
from src.platforms import get_platform
from src.platforms.base import ApplyResult
from src.infra.throttle import Throttle
from src.infra.browser import BrowserFactory
from src.utils.notifier import Notifier
from src.core.filter import FilterEngine
from src.core.exporter import ReportExporter


class JobScheduler:
    """Orchestrates parallel platform job search and application."""

    def __init__(self, config: dict):
        self.config = config
        self.scheduler = BackgroundScheduler(daemon=True)

        self.db = Database()
        self.notifier = Notifier(config)
        self.filter_engine = FilterEngine()
        # Merge blocked_companies from settings.yaml
        extra_companies = config.get("blocked_companies", [])
        if extra_companies:
            existing = self.filter_engine.rules.get("blacklist_companies", [])
            self.filter_engine.rules["blacklist_companies"] = list(set(existing + extra_companies))
            logger.info(f"公司黑名单已加载: {len(self.filter_engine.rules['blacklist_companies'])} 条")
        self._lock = threading.Lock()

    @staticmethod
    def _parse_limits(cfg: dict) -> tuple:
        """Extract per-platform limits: (daily, hourly, min_delay, max_delay)"""
        if isinstance(cfg, dict):
            return (
                cfg.get("daily", 50),
                cfg.get("hourly", 15),
                cfg.get("delay", [30, 60])[0],
                cfg.get("delay", [30, 60])[1],
            )
        return 50, 15, 30, 60

    def start(self):
        self.scheduler.add_job(
            self.run_all,
            CronTrigger.from_crontab("0 9 * * 1-5"),
            id="daily_apply", max_instances=1, coalesce=True, misfire_grace_time=3600,
        )
        self.scheduler.add_job(
            self.export_report,
            CronTrigger.from_crontab("0 20 * * 1-5"),
            id="daily_report", max_instances=1, coalesce=True, misfire_grace_time=3600,
        )
        self.scheduler.start()
        logger.info("=" * 50)
        logger.info("多平台自动投递系统已启动")
        logger.info("  工作日 09:00 自动搜索投递")
        logger.info("  工作日 20:00 导出报告")
        logger.info("=" * 50)

    def stop(self):
        self.scheduler.shutdown(wait=True)

    def run_once(self, platform_names=None):
        """Run all (or specified) platforms serially and export report."""
        self.run_all(platform_names)
        self.export_report()

    def run_all(self, platform_names=None):
        """Run platforms serially: search → filter → apply. One browser at a time."""
        raw = self.config.get("platforms", {})
        # Normalize: support both list (legacy) and dict formats
        if isinstance(raw, list):
            raw = {p: {"daily": 50, "hourly": 15, "delay": [30, 60]} for p in raw}
        all_platforms = raw
        keywords = self.config.get("search", {}).get("keywords", [])
        cities = self.config.get("search", {}).get("cities", [])

        if platform_names:
            # Filter to specified platforms, add defaults for any missing
            platforms = {}
            for name in platform_names:
                if name in all_platforms:
                    platforms[name] = all_platforms[name]
                else:
                    platforms[name] = {"daily": 50, "hourly": 15, "delay": [30, 60]}
        else:
            platforms = all_platforms

        if not platforms:
            logger.warning("没有指定任何平台")
            return

        logger.info(f"串行执行 {len(platforms)} 个平台: {list(platforms.keys())}")
        results = {}

        for pname, cfg in platforms.items():
            try:
                platform = get_platform(pname)
            except ValueError as e:
                logger.warning(str(e))
                continue

            limits = self._parse_limits(cfg)
            r = self._run_platform(platform, keywords, cities, 9222, limits)
            results[platform.name] = r
            logger.info(f"[{platform.display_name}] ✅ {r[0]} | ⏭ {r[1]} | ❌ {r[2]}")

        total = [sum(x[i] for x in results.values()) for i in range(3)]
        summary = f"全平台投递完成: ✅ {total[0]} | ⏭ {total[1]} | ❌ {total[2]}"
        logger.info(summary)
        self.notifier.notify("多平台投递报告", summary)

    @staticmethod
    def _copy_real_cookies():
        """Copy cookies from real Edge profile to project profile for login persistence."""
        import shutil
        real = os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\User Data\Default")
        project = os.path.abspath("data/edge_profile/Default")
        os.makedirs(project, exist_ok=True)

        for name in ["Cookies", "Login Data", "Network/Cookies"]:
            src = os.path.join(real, name)
            dst = os.path.join(project, name)
            if os.path.exists(src):
                try:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.copy2(src, dst)
                except Exception:
                    pass

    def _run_platform(self, platform, keywords, cities, port, limits) -> tuple:
        """Run a single platform: search → filter → apply."""
        applied = skipped = failed = 0
        daily, hourly, min_d, max_d = limits
        throttle = Throttle(daily_max=daily, hourly_max=hourly,
                            min_delay=min_d, max_delay=max_d)

        # Copy real profile cookies before starting browser (for login-required platforms)
        if platform.name in ("zhaopin", "liepin"):
            self._copy_real_cookies()

        with BrowserFactory(port=port) as factory:
            page = factory.get_page()

            # For login-required platforms, wait for user to log in
            if platform.name in ("zhaopin", "liepin"):
                logger.info(f"[{platform.display_name}] 请在浏览器窗口中登录，等待最长 120 秒...")
                for _ in range(120):
                    try:
                        url = page.url.lower()
                        body = page.evaluate("document.body.innerText")
                        has_login_btn = "登录" in body and ("注册" in body or "密码" in body)
                        if not has_login_btn and "login" not in url:
                            logger.info(f"[{platform.display_name}] 检测到已登录")
                            break
                    except Exception:
                        pass
                    time.sleep(1)
                else:
                    logger.warning(f"[{platform.display_name}] 登录等待超时，继续执行...")

            for keyword in keywords:
                if not throttle.check_daily(self.db):
                    break
                for city_name in cities:
                    if not throttle.check_daily(self.db):
                        break

                    city_code = platform.city_code(city_name)
                    url = platform.search_url(keyword, city_code)
                    logger.info(f"[{platform.display_name}] {keyword} / {city_name}")

                    try:
                        page.goto(url, timeout=30000)
                        time.sleep(3)
                    except Exception as e:
                        logger.error(f"[{platform.display_name}] 加载失败: {e}")
                        continue

                    try:
                        jobs = platform.parse_jobs(page)
                    except Exception as e:
                        logger.error(f"[{platform.display_name}] 解析失败: {e}")
                        continue

                    logger.info(f"[{platform.display_name}] 找到 {len(jobs)} 个职位")

                    for job in jobs:
                        if not throttle.check_daily(self.db):
                            break

                        pname = platform.name
                        job_key = f"{pname}_{job.job_id}"

                        with self._lock:
                            if self.db.get_by_job_id(job_key):
                                continue
                            if not self.filter_engine.is_match(job.__dict__):
                                self.db.add_application(
                                    job_key, job.title, job.company,
                                    job.salary, job.city, job.url,
                                    status=ApplicationStatus.SKIPPED,
                                )
                                skipped += 1
                                continue
                            throttle.check_hourly()

                        # For login-required platforms, check URL for login redirect
                        is_login_page = any(kw in page.url.lower() for kw in ["login", "passport", "oauth"])
                        if is_login_page:
                            logger.warning(f"[{platform.display_name}] 未登录，跳过: {job.title[:30]}")
                            with self._lock:
                                self.db.add_application(
                                    job_key, job.title, job.company,
                                    job.salary, job.city, job.url,
                                    status=ApplicationStatus.FAILED,
                                )
                                failed += 1
                            continue

                        try:
                            result = platform.apply(page, job)
                        except Exception as e:
                            logger.error(f"[{platform.display_name}] 投递异常: {e}")
                            result = ApplyResult(success=False, message=str(e))

                        with self._lock:
                            if result.success:
                                self.db.add_application(
                                    job_key, job.title, job.company,
                                    job.salary, job.city, job.url,
                                    status=ApplicationStatus.GREETED,
                                )
                                applied += 1
                                logger.info(f"[{platform.display_name}] ✅ {applied}: {job.title[:30]}")
                            elif result.already_applied:
                                self.db.add_application(
                                    job_key, job.title, job.company,
                                    job.salary, job.city, job.url,
                                    status=ApplicationStatus.SKIPPED,
                                )
                            else:
                                self.db.add_application(
                                    job_key, job.title, job.company,
                                    job.salary, job.city, job.url,
                                    status=ApplicationStatus.FAILED,
                                )
                                failed += 1

                        time.sleep(2)

        return applied, skipped, failed

    def export_report(self):
        """Generate daily Excel report."""
        logger.info("导出每日报告...")
        try:
            from src.core.exporter import ReportExporter
            exporter = ReportExporter(self.db)
            path = exporter.export_today()
            if path:
                logger.info(f"报告已生成: {path}")
        except Exception as e:
            logger.error(f"报告导出失败: {e}")
