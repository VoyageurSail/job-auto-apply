"""Boss直聘 (zhipin.com) platform adapter - experimental."""
import hashlib
import re
import time

from loguru import logger
from .base import Platform, Job, ApplyResult


class BossPlatform(Platform):
    name = "boss"
    display_name = "Boss直聘"

    def search_url(self, keyword: str, city_code: str = "100010000") -> str:
        return (
            f"https://www.zhipin.com/web/geek/job?"
            f"query={keyword}&city={city_code}"
        )

    def parse_jobs(self, page) -> list[Job]:
        try:
            page.wait_for_selector("[data-jobid]", timeout=10000)
        except Exception:
            pass
        time.sleep(2)

        jobs = page.evaluate("""
            Array.from(document.querySelectorAll('[data-jobid]')).map(el => {
                const jobId = el.getAttribute('data-jobid') || '';
                const titleEl = el.querySelector('.job-name a, [class*=job-name] a, a[class*=job]');
                const companyEl = el.querySelector('.company-name, [class*=company-name], .company-info');
                const salaryEl = el.querySelector('.salary, [class*=salary]');
                const cityEl = el.querySelector('.city, [class*=city]');
                const link = titleEl?.getAttribute('href') || '';
                return {
                    title: (titleEl?.textContent || '').trim(),
                    company: (companyEl?.textContent || '').trim(),
                    salary: (salaryEl?.textContent || '').trim(),
                    city: (cityEl?.textContent || '').trim(),
                    url: link.startsWith('http') ? link : 'https://www.zhipin.com' + link,
                    jobId: jobId,
                };
            })
        """)
        result = []
        for j in jobs:
            if not j.get("title"):
                continue
            key = f"{j['title']}|{j.get('company','')}|{self.name}"
            jid = hashlib.md5(key.encode()).hexdigest()[:12]
            result.append(Job(
                job_id=j.get("jobId") or jid,
                title=j["title"],
                company=j.get("company", ""),
                salary=j.get("salary", ""),
                city=j.get("city", ""),
                url=j.get("url", ""),
                platform=self.name,
            ))
        return result

    def apply(self, page, job: Job) -> ApplyResult:
        """Try to click 立即沟通 button on job detail page."""
        try:
            page.goto(job.url, timeout=30000)
            time.sleep(3)

            if self.check_applied(page):
                return ApplyResult(already_applied=True)

            result = page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('a, button, span');
                    for (const btn of btns) {
                        const t = (btn.textContent || '').trim();
                        if (t === '立即沟通' || t === '立即开聊' || t === '沟通'
                            || t === '打招呼' || t.includes('立即沟通')) {
                            btn.click(); return 'clicked';
                        }
                    }
                    return 'not_found';
                }
            """)
            if result == "clicked":
                time.sleep(2)
                logger.info(f"已点击沟通: {job.title}")
                return ApplyResult(success=True)
        except Exception as e:
            logger.error(f"投递异常: {e}")
            return ApplyResult(message=str(e))
        return ApplyResult()

    def check_applied(self, page) -> bool:
        try:
            return page.evaluate("() => (document.body.innerText || '').includes('已沟通')")
        except Exception:
            return False

    def parse_salary(self, text: str) -> int:
        m = re.search(r"(\d+)\s*[-~到]\s*(\d+)\s*[kKk]", text or "")
        if m:
            return int(m.group(1)) * 1000
        nums = re.findall(r"\d+", text or "")
        return int(nums[0]) if nums else 0

    def city_code(self, city: str) -> str:
        codes = {
            "北京": "100010000", "上海": "100020000", "广州": "100030000",
            "深圳": "100040000", "杭州": "100210000", "成都": "100280000",
            "南京": "100190000", "武汉": "100270000", "西安": "100250000",
            "长沙": "100310000", "重庆": "100220000", "苏州": "100200000",
        }
        return codes.get(city, "100010000")
