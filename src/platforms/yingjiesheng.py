"""应届生求职 (yingjiesheng.com) platform adapter."""
import re
import time

from loguru import logger
from .base import Platform, Job, ApplyResult


class YingJieShengPlatform(Platform):
    name = "yingjiesheng"
    display_name = "应届生求职"

    def search_url(self, keyword: str, city_code: str = "010000") -> str:
        return (
            f"https://q.yingjiesheng.com/jobs/search/"
            f"?jobarea={city_code}&keyword={keyword}"
        )

    def parse_jobs(self, page) -> list[Job]:
        time.sleep(3)
        jobs = page.evaluate("""
            Array.from(document.querySelectorAll('.searchResultItem, .job-item, [class*=item], .company-item, li[class*=job]')).slice(0, 50).map(el => {
                const titleEl = el.querySelector('a[href*="job"], a[href*="position"], .job-title a, .title a');
                const companyEl = el.querySelector('.company-name a, [class*=company] a, .company');
                const salaryEl = el.querySelector('.salary, [class*=salary], .price');
                const cityEl = el.querySelector('.city, [class*=city], .area');
                const link = titleEl?.getAttribute('href') || '';
                const jobId = link.match(/job\\/(\\d+)/)?.[1] || link.match(/position\\/(\\d+)/)?.[1] || '';
                return {
                    title: (titleEl?.textContent || '').trim(),
                    company: (companyEl?.textContent || '').trim(),
                    salary: (salaryEl?.textContent || '').trim(),
                    city: (cityEl?.textContent || '').trim(),
                    url: link.startsWith('http') ? link : 'https://www.yingjiesheng.com' + link,
                    jobId: jobId,
                };
            })
        """)
        return [
            Job(j.get("jobId",""), j.get("title",""), j.get("company",""),
                j.get("salary",""), j.get("city",""), j.get("url",""), self.name)
            for j in jobs if j.get("title")
        ]

    def apply(self, page, job: Job) -> ApplyResult:
        try:
            page.goto(job.url, timeout=30000)
            time.sleep(3)
            if self.check_applied(page):
                return ApplyResult(already_applied=True)

            result = page.evaluate("""
                () => {
                    const btns = document.querySelectorAll('a, button, span, input[type=submit]');
                    for (const btn of btns) {
                        const t = (btn.textContent || '').trim();
                        if (t === '投递' || t === '投递简历' || t === '立即投递'
                            || t === '申请' || t === '申请职位' || t === '立即申请') {
                            btn.click(); return 'clicked';
                        }
                    }
                    return 'not_found';
                }
            """)
            if result == "clicked":
                time.sleep(2)
                logger.info(f"投递成功: {job.title} @ {job.company}")
                return ApplyResult(success=True)
        except Exception as e:
            logger.error(f"投递异常: {job.title}: {e}")
            return ApplyResult(message=str(e))
        return ApplyResult()

    def check_applied(self, page) -> bool:
        try:
            return page.evaluate("() => (document.body.innerText || '').includes('已投递')")
        except Exception:
            return False

    def parse_salary(self, text: str) -> int:
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*万", text or "")
        if m:
            return int(float(m.group(1)) * 10000)
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*[kK]", text or "")
        if m:
            return int(float(m.group(1)) * 1000)
        nums = re.findall(r"\d+", text or "")
        return int(nums[0]) if nums else 0
