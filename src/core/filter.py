import re
from pathlib import Path

import yaml
from loguru import logger


class FilterEngine:
    """Rule-based job filtering engine."""

    def __init__(self, rules_path: str = "config/filter_rules.yaml",
                 settings_path: str = "config/settings.yaml"):
        # Load base rules from filter_rules.yaml
        path = Path(rules_path)
        if not path.exists():
            logger.warning(f"过滤规则文件不存在: {rules_path}，使用默认规则")
            self.rules = self._default_rules()
        else:
            with open(path, "r", encoding="utf-8") as f:
                self.rules = yaml.safe_load(f) or self._default_rules()

        # Override salary_min from settings.yaml (takes priority)
        try:
            with open(settings_path, "r", encoding="utf-8") as f:
                settings = yaml.safe_load(f) or {}
            settings_salary = settings.get("search", {}).get("salary_min")
            if settings_salary is not None:
                self.rules["salary_min"] = settings_salary
        except Exception:
            pass

        logger.info(f"过滤引擎已初始化: {len(self.rules.get('blacklist_companies', []))}个公司黑词, "
                    f"{len(self.rules.get('blacklist_titles', []))}个职位黑词, "
                    f"薪资下限={self.rules.get('salary_min', '未设置')}")

    @staticmethod
    def _default_rules() -> dict:
        return {
            "blacklist_companies": ["外包", "科技中介"],
            "blacklist_titles": ["实习生", "实习", "初级", "助理"],
            "salary_min": 0,
            "exclude_cities": [],
            "require_keywords": [],
        }

    def is_match(self, job: dict) -> bool:
        """Check if a job passes all filter rules. Returns True if it should be applied for."""
        # 1. Blacklist company keywords
        for kw in self.rules.get("blacklist_companies", []):
            if kw and kw.lower() in job.get("company", "").lower():
                logger.info(f"[过滤] 公司黑名单 '{kw}' 命中: {job['company']}")
                return False

        # 2. Blacklist title keywords
        for kw in self.rules.get("blacklist_titles", []):
            if kw and kw.lower() in job.get("title", "").lower():
                logger.info(f"[过滤] 职位黑名单 '{kw}' 命中: {job['title']}")
                return False

        # 3. Salary minimum threshold
        salary_min = self.rules.get("salary_min", 0)
        if salary_min > 0:
            parsed = self._parse_salary(job.get("salary", ""))
            if parsed and parsed < salary_min:
                logger.info(f"[过滤] 薪资低于门槛: {job['salary']} < {salary_min}")
                return False

        # 4. Excluded cities
        exclude_cities = self.rules.get("exclude_cities", [])
        if exclude_cities:
            job_city = job.get("city", "").strip()
            if job_city and job_city in exclude_cities:
                logger.info(f"[过滤] 排除城市: {job_city}")
                return False

        return True

    @staticmethod
    def _parse_salary(salary_text: str) -> int:
        """
        Parse salary text to find the minimum monthly salary in RMB.
        Handles: "15K-30K", "2.5-3.5万", "15000-30000", "面议"
        """
        if not salary_text or "面议" in salary_text:
            return 0

        text = salary_text.replace("¥", "").replace(",", "").strip()

        # 万/月 format: "2.5-3.5万" → 25000
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*万", text)
        if m:
            v = float(m.group(1)) * 10000
            if "/年" in text:
                v /= 12
            return int(v)

        # Standalone 万: "2万" → 20000
        m = re.search(r"^([\d.]+)\s*万", text)
        if m:
            return int(float(m.group(1)) * 10000)

        # K/k format: "15K-30K"
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*[kKk]", text)
        if m:
            return int(float(m.group(1)) * 1000)

        # Single K value: "15K"
        m = re.search(r"([\d.]+)\s*[kKk]", text)
        if m:
            return int(float(m.group(1)) * 1000)

        # Pure numeric (at least 4 digits): "15000"
        numbers = re.findall(r"\d{4,}", text)
        if numbers:
            return min(int(n) for n in numbers)

        # Short numbers: "15-30" might mean 15K-30K
        numbers = re.findall(r"\d+", text)
        if len(numbers) >= 2:
            return int(numbers[0]) * 1000

        return 0
