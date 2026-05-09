"""前程无忧 (51job.com) platform adapter."""
import re
import time

from loguru import logger
from .base import Platform, Job, ApplyResult


class WuYouPlatform(Platform):
    name = "51job"
    display_name = "前程无忧"

    def search_url(self, keyword: str, city_code: str = "010000") -> str:
        return (
            f"https://we.51job.com/pc/search?"
            f"jobarea={city_code}&keyword={keyword}"
        )

    def parse_jobs(self, page) -> list[Job]:
        try:
            page.wait_for_selector(".joblist-item", timeout=10000)
        except Exception:
            pass
        time.sleep(2)

        import hashlib
        jobs = page.evaluate("""
            Array.from(document.querySelectorAll('.joblist-item')).map(el => {
                const title = el.querySelector('.jname')?.textContent?.trim() || '';
                const company = el.querySelector('.cname')?.textContent?.trim() || '';
                const salary = el.querySelector('.sal')?.textContent?.trim() || '';
                const city = el.querySelector('.area')?.textContent?.trim() || '';
                const companyLink = el.querySelector('a.comp')?.getAttribute('href') || '';
                const applyBtn = el.querySelector('.btn.apply');
                return { title, company, salary, city, url: companyLink,
                         hasApplyBtn: !!applyBtn };
            })
        """)
        result = []
        for j in jobs:
            if not j.get("title"):
                continue
            # Use hash of title+company as unique job_id
            key = f"{j.get('title','')}|{j.get('company','')}|{self.name}"
            job_id = hashlib.md5(key.encode()).hexdigest()[:12]
            result.append(Job(
                job_id=job_id,
                title=j.get("title", ""),
                company=j.get("company", ""),
                salary=j.get("salary", ""),
                city=j.get("city", ""),
                url=j.get("url", ""),
                platform=self.name,
            ))
        return result

    def apply(self, page, job: Job) -> ApplyResult:
        """Click apply button for matching job in search results."""
        try:
            result = page.evaluate(
                """(title) => {
                    const items = document.querySelectorAll('.joblist-item');
                    for (const item of items) {
                        const t = item.querySelector('.jname')?.textContent?.trim() || '';
                        if (t.includes(title)) {
                            const btn = item.querySelector('.btn.apply');
                            if (btn) { btn.scrollIntoView(); btn.click(); return 'clicked'; }
                            return 'no_btn';
                        }
                    }
                    return 'not_found';
                }""",
                job.title[:15]
            )

            if result == "clicked":
                time.sleep(2)
                logger.info(f"投递成功: {job.title} @ {job.company}")
                return ApplyResult(success=True)
            elif result == "no_btn":
                logger.info(f"已投递或无投递按钮: {job.title}")
                return ApplyResult(already_applied=True)
            else:
                logger.info(f"未找到匹配职位: {job.title}")
                return ApplyResult(message="未找到匹配职位")
        except Exception as e:
            logger.error(f"投递异常: {job.title}: {e}")
            return ApplyResult(message=str(e))

    def check_applied(self, page) -> bool:
        try:
            return page.evaluate(
                "() => (document.body.innerText || '').includes('已投递')"
            )
        except Exception:
            return False

    def parse_salary(self, text: str) -> int:
        if not text:
            return 0
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*万", text)
        if m:
            v = float(m.group(1)) * 10000
            if "/年" in text:
                v /= 12
            return int(v)
        m = re.search(r"([\d.]+)\s*[-~到]\s*([\d.]+)\s*[kK]", text)
        if m:
            return int(float(m.group(1)) * 1000)
        nums = re.findall(r"\d+", text)
        return int(nums[0]) if nums else 0

    def city_code(self, city_name: str) -> str:
        codes = {
            "北京": "010000", "上海": "020000", "广州": "030000", "深圳": "040000",
            "杭州": "080000", "成都": "090000", "南京": "070000", "武汉": "170000",
            "西安": "200000", "长沙": "180000", "重庆": "060000", "苏州": "150000",
        }
        return codes.get(city_name, "010000")
