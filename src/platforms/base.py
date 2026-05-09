"""Platform base class - each recruitment site implements this."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Job:
    """Uniform job representation across platforms."""
    job_id: str = ""
    title: str = ""
    company: str = ""
    salary: str = ""
    city: str = ""
    url: str = ""
    platform: str = ""


@dataclass
class ApplyResult:
    """Result of an apply attempt."""
    success: bool = False
    message: str = ""
    already_applied: bool = False
    daily_limit: bool = False


class Platform(ABC):
    """Base class for recruitment platform adapters."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Platform short name: '51job', 'zhaopin', etc."""
        ...

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Display name: '前程无忧', '智联招聘', etc."""
        ...

    def search_url(self, keyword: str, city_code: str = "") -> str:
        """Build search URL from keyword and city code."""
        ...

    def parse_jobs(self, page) -> list[Job]:
        """
        Parse job listings from current search results page.
        Uses page.evaluate() to extract job data via JavaScript.
        """
        ...

    def parse_salary(self, text: str) -> int:
        """Parse salary text to monthly minimum in RMB."""
        ...

    def check_applied(self, page) -> bool:
        """Check if already applied to this job (on detail page)."""
        ...

    def apply(self, page, job: Job) -> ApplyResult:
        """Apply/submit resume for a job. Navigates to detail page first, clicks apply."""
        ...

    def city_code(self, city_name: str) -> str:
        """Convert city name to platform-specific code."""
        return city_name
