"""
Edge CDP browser automation.
Launches Edge with debugging port, connects via Playwright CDP.
"""
import os
import random
import subprocess
import time
from pathlib import Path

from loguru import logger
from playwright.sync_api import sync_playwright

EDGE_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"


class Page:
    """Thin wrapper around Playwright page for basic operations."""

    def __init__(self, page):
        self._page = page

    @property
    def url(self):
        return self._page.url

    def goto(self, url, timeout=30000):
        self._page.goto(url, timeout=timeout)

    def evaluate(self, js, *args):
        if args:
            return self._page.evaluate(js, args[0])
        return self._page.evaluate(js)

    def content(self):
        return self._page.content()

    def title(self):
        return self._page.title()

    def screenshot(self, path=None):
        return self._page.screenshot(path=path)

    def reload(self):
        self._page.reload()

    def wait_for_selector(self, sel, timeout=30000):
        self._page.wait_for_selector(sel, timeout=timeout)

    def wait_for_timeout(self, ms):
        self._page.wait_for_timeout(ms)

    def wait_for_security_check(self, timeout=120):
        """Wait for user to complete Geetest/slider captcha (Boss 直聘)."""
        for i in range(timeout):
            try:
                url = self._page.url
                html = self._page.content()
                if "_security_check=" in url or "geetest" in html or "yidun" in html:
                    if i == 0:
                        logger.warning("请在浏览器中手动完成安全验证...")
                    time.sleep(1)
                else:
                    if i > 0:
                        logger.info("安全验证已通过")
                    return True
            except Exception:
                time.sleep(1)
        logger.error("安全验证超时")
        return False


class BrowserFactory:
    """Launches Edge with CDP and provides Page access."""

    def __init__(self, port=None, user_data_dir=None):
        self.port = port or random.randint(9222, 9299)
        self.user_data_dir = user_data_dir or os.path.abspath("data/edge_profile")
        self._playwright = None
        self._browser = None
        self._proc = None

    def __enter__(self):
        # Kill stale Edge from previous runs only (not user's Edge)
        self._cleanup_port()

        self._playwright = sync_playwright().start()

        os.makedirs(self.user_data_dir, exist_ok=True)
        self._proc = subprocess.Popen(
            [
                EDGE_PATH,
                f"--user-data-dir={self.user_data_dir}",
                f"--remote-debugging-port={self.port}",
                "--no-first-run", "--no-default-browser-check",
            ],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

        # Wait for CDP endpoint (longer timeout for parallel launches)
        import urllib.request
        for i in range(25):
            time.sleep(1)
            try:
                r = urllib.request.urlopen(
                    f"http://127.0.0.1:{self.port}/json/version", timeout=3
                )
                if r.status == 200:
                    break
            except Exception:
                if self._proc.poll() is not None:
                    raise RuntimeError("Edge crashed on startup")
        else:
            raise RuntimeError("Edge start timeout")

        self._browser = self._playwright.chromium.connect_over_cdp(
            f"http://127.0.0.1:{self.port}"
        )
        ctx = self._browser.contexts[0] if self._browser.contexts else self._browser.new_context()

        # Inject anti-detection script into all pages
        anti_detect = """
        // Prevent anti-bot page refreshes
        const originalReload = window.location.reload;
        Object.defineProperty(window.location, 'reload', { value: () => {} });
        // Prevent replace/assign that goes to about:blank
        const originalReplace = window.location.replace;
        window.location.replace = function(url) {
            if (url && url !== 'about:blank' && !url.startsWith('data:')) {
                originalReplace.call(window.location, url);
            }
        };
        """
        try:
            ctx.add_init_script(anti_detect)
        except Exception:
            pass
        for p in ctx.pages:
            try:
                p.add_init_script(anti_detect)
            except Exception:
                pass

        p = ctx.new_page() if not ctx.pages else ctx.pages[0]
        self._page = Page(p)
        return self

    def __exit__(self, *args):
        try:
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        if self._proc:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=5)
            except Exception:
                self._proc.kill()

    def get_page(self):
        return self._page

    def _cleanup_port(self):
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command",
                 f"Get-NetTCPConnection -LocalPort {self.port} -ErrorAction SilentlyContinue "
                 "| Select -ExpandProperty OwningProcess"],
                capture_output=True, text=True, timeout=5,
            )
            if result.stdout.strip():
                for pid in result.stdout.strip().split():
                    subprocess.run(["taskkill", "/F", "/PID", pid], capture_output=True, timeout=3)
        except Exception:
            pass
