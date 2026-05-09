"""智联招聘 (zhaopin.com) platform adapter."""
import hashlib
import re
import time

from loguru import logger
from .base import Platform, Job, ApplyResult


class ZhaoPinPlatform(Platform):
    name = "zhaopin"
    display_name = "智联招聘"

    def search_url(self, keyword: str, city_code: str = "530") -> str:
        return f"https://www.zhaopin.com/sou/?kw={keyword}&city={city_code}"

    def parse_jobs(self, page) -> list[Job]:
        try:
            page.wait_for_selector(".joblist-box__item", timeout=10000)
        except Exception:
            pass
        time.sleep(2)

        jobs = page.evaluate("""
            Array.from(document.querySelectorAll('.joblist-box__item')).map(el => {
                const titleEl = el.querySelector('.jobinfo__name');
                const companyEl = el.querySelector('.companyinfo__name');
                const infoText = el.querySelector('.joblist-box__iteminfo')?.textContent?.trim() || '';
                const cityEl = el.querySelector('.jobinfo__other-info-item');
                const link = titleEl?.getAttribute('href') || '';
                const jobId = link.match(/jobdetail\\/(\\w+)/)?.[1] || '';

                // Extract salary: it appears after the title in infoText
                const lines = infoText.split(/\\s+/);
                const title = lines[0] || '';
                const salary = lines[1] || '';

                // Extract city from city element
                const city = cityEl?.textContent?.trim() || '';

                return { title, company: (companyEl?.textContent || '').trim(),
                         salary, city, url: link, jobId };
            })
        """)
        result = []
        for j in jobs:
            if not j.get("title"):
                continue
            key = f"{j['title']}|{j.get('company','')}|{self.name}"
            jid = hashlib.md5(key.encode()).hexdigest()[:12]
            result.append(Job(
                job_id=jid, title=j["title"],
                company=j.get("company", ""),
                salary=j.get("salary", ""),
                city=j.get("city", ""),
                url=j.get("url", ""),
                platform=self.name,
            ))
        return result

    def apply(self, page, job: Job) -> ApplyResult:
        """Navigate to job detail and click apply/deliver button."""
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
                        if (t === '投递' || t === '投递简历' || t === '立即投递'
                            || t === '申请' || t === '申请职位' || t === '沟通投递') {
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
            elif result == "not_found":
                logger.info(f"未找到投递按钮: {job.title}")
                return ApplyResult(message="未找到投递按钮")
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
        # "8000-12000元"
        m = re.search(r"(\d{4,})\s*[-~到]\s*(\d{4,})", text or "")
        if m:
            return int(m.group(1))
        nums = re.findall(r"\d+", text or "")
        return int(nums[0]) if nums else 0

    def city_code(self, city: str) -> str:
        codes = {"北京": "530", "上海": "538", "广州": "635", "深圳": "765",
                 "杭州": "653", "成都": "801", "南京": "531", "武汉": "736",
                 "西安": "854", "长沙": "749", "重庆": "551", "苏州": "544"}
        return codes.get(city, "530")
