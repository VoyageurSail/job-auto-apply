import random
import time
from datetime import datetime

from loguru import logger


class Throttle:
    """Rate limiter for daily and hourly greeting operations."""

    def __init__(
        self,
        daily_max: int = 150,
        hourly_max: int = 40,
        min_delay: int = 45,
        max_delay: int = 120,
    ):
        self.daily_max = daily_max
        self.hourly_max = hourly_max
        self.min_delay = min_delay
        self.max_delay = max_delay

        # In-session hourly counter (resets every hour)
        self._session_hourly_count = 0
        self._hour_start = datetime.now().replace(minute=0, second=0, microsecond=0)

    def random_sleep(self):
        """Sleep for a random interval between min_delay and max_delay seconds."""
        delay = random.uniform(self.min_delay, self.max_delay)
        logger.debug(f"⏳ 随机等待 {delay:.0f}s")
        time.sleep(delay)

    def short_sleep(self):
        """Short pause between page operations (2-5 seconds)."""
        time.sleep(random.uniform(2, 5))

    def check_daily(self, db) -> bool:
        """Check if daily limit has been reached (queries DB). Returns True if OK."""
        try:
            count = db.get_today_count()
            if count >= self.daily_max:
                logger.warning(f"⚠️ 已达每日上限 ({count}/{self.daily_max})")
                return False
            logger.info(f"📊 今日已投递 {count}/{self.daily_max}")
            return True
        except Exception as e:
            logger.error(f"检查每日限额失败: {e}")
            return False

    def check_hourly(self) -> bool:
        """Check and increment hourly counter. Sleeps if limit exceeded. Returns True if OK."""
        now = datetime.now()
        hour_start = now.replace(minute=0, second=0, microsecond=0)

        # Reset counter if we're in a new hour
        if hour_start != self._hour_start:
            logger.info(f"🕐 进入新小时窗口，重置计数器")
            self._session_hourly_count = 0
            self._hour_start = hour_start

        if self._session_hourly_count >= self.hourly_max:
            wait_seconds = 3600 - (now - hour_start).total_seconds()
            if wait_seconds > 0:
                logger.warning(
                    f"⚠️ 已达小时上限 ({self._session_hourly_count}/{self.hourly_max})，"
                    f"等待 {wait_seconds:.0f}s"
                )
                time.sleep(wait_seconds + random.uniform(5, 15))
            self._session_hourly_count = 0
            self._hour_start = datetime.now().replace(minute=0, second=0, microsecond=0)

        self._session_hourly_count += 1
        return True

    def reset_hourly(self):
        """Force reset the hourly counter."""
        self._session_hourly_count = 0
        self._hour_start = datetime.now().replace(minute=0, second=0, microsecond=0)
        logger.info("小时计数器已重置")

    @property
    def hourly_count(self):
        return self._session_hourly_count
