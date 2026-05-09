"""猎聘 (liepin.com) platform adapter."""
import hashlib
import re
import time

from loguru import logger
from .base import Platform, Job, ApplyResult


class LiePinPlatform(Platform):
    name = "liepin"
    display_name = "猎聘"

    def search_url(self, keyword: str, city_code: str = "010") -> str:
        return f"https://www.liepin.com/zhaopin/?key={keyword}&dq={city_code}"

    def parse_jobs(self, page) -> list[Job]:
        try:
            page.wait_for_selector(".job-card-pc-container", timeout=10000)
        except Exception:
            pass
        time.sleep(2)

        raw = page.evaluate("""
            Array.from(document.querySelectorAll('.job-card-pc-container')).map(card => {
                const link = card.querySelector('a[href*=\".shtml\"]');
                const href = link?.getAttribute('href') || '';
                const urlMatch = href.match(/(\\d+)\\.shtml/);
                const jobId = urlMatch ? urlMatch[1] : '';
                const linkText = (link?.textContent || '').replace(/[\\s]+/g, ' ').trim();
                const fullText = (card.textContent || '').replace(/[\\s]+/g, ' ').trim();
                return { href, jobId, linkText, fullText };
            })
        """)
        result = []
        for item in raw:
            if not item.get("linkText") or not item.get("href"):
                continue
            text = item["linkText"]
            href = item["href"]

            # Parse title: everything before salary pattern (digit + K/k or 万/年)
            m = re.search(r"(\d+[\d.]*\s*[-~到]\s*\d+[\d.]*\s*[kK万])", text)
            if m:
                title = text[:m.start()].strip()
                title = re.sub(r"招聘$", "", title).strip()
                title = re.sub(r"[\s]+\d+", "", title).strip()
                salary = m.group(1).strip()
            else:
                title = text
                salary = ""

            # Parse company from full text: text after education/experience keywords
            full = item["fullText"]
            # Try to find company after education-level keyword
            edu_match = re.search(r"(本科|硕士|博士|大专|中专)\s*(.{2,30}?(?:有限公司|股份|集团|责任公司|合伙|厂))", full)
            company = edu_match.group(2).strip() if edu_match else ""

            key = f"{title}|{company}|{self.name}"
            jid = hashlib.md5(key.encode()).hexdigest()[:12]
            result.append(Job(
                job_id=jid, title=title, company=company,
                salary=salary, city="",
                url=href if href.startswith("http") else f"https://www.liepin.com{href}",
                platform=self.name,
            ))
        return result

    def apply(self, page, job: Job) -> ApplyResult:
        """Click the job card to open detail panel, then click apply button."""
        try:
            # First navigate to search page with job list
            # If already on the list page, click the matching job card
            result = page.evaluate("""
                () => {
                    const cards = document.querySelectorAll('.job-card-pc-container');
                    for (const card of cards) {
                        const link = card.querySelector('a[href*=\".shtml\"]');
                        if (!link) continue;
                        // Click the card to open detail panel
                        card.click();
                        return 'clicked_card';
                    }
                    return 'no_card';
                }
            """)
            if result != "clicked_card":
                return ApplyResult(message="未找到职位卡片")

            import time
            time.sleep(3)

            # Now look for apply/chat button in the detail panel or page
            result = page.evaluate("""
                () => {
                    // Check the job detail box first, then full page
                    const panels = document.querySelectorAll('.job-detail-box, ._40108RMa4s');
                    const container = panels.length > 0 ? panels[0] : document;
                    const btns = container.querySelectorAll('a, button, span, div[class*=\"btn\"], div[class*=\"operate\"]');
                    let found = [];
                    for (const btn of btns) {
                        const t = (btn.textContent || '').trim().replace(/[\\s]+/g, ' ');
                        found.push(t);
                        if (t.includes('投递') || t.includes('申请') || t.includes('沟通')
                            || t.includes('聊一聊') || t.includes('立即沟通')) {
                            btn.click(); return 'clicked:' + t;
                        }
                    }
                    return 'not_found: ' + found.join('|');
                }
            """)
            if result and result.startswith("clicked"):
                time.sleep(2)
                logger.info(f"已点击按钮: {job.title}")
                return ApplyResult(success=True)
            else:
                logger.info(f"未找到投递按钮: {result}")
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
        m = re.search(r"(\d+)\s*[-~到]\s*(\d+)\s*[kKk]", text or "")
        if m:
            return int(m.group(1)) * 1000
        m = re.search(r"(\d+)\s*[-~到]\s*(\d+)\s*万", text or "")
        if m:
            return int(float(m.group(1)) * 10000)
        nums = re.findall(r"\d+", text or "")
        return int(nums[0]) if nums else 0

    def city_code(self, city: str) -> str:
        codes = {"北京": "010", "上海": "020", "广州": "030", "深圳": "040",
                 "杭州": "080", "成都": "090", "南京": "070", "武汉": "170",
                 "西安": "200", "长沙": "180", "重庆": "060", "苏州": "150"}
        return codes.get(city, "010")
