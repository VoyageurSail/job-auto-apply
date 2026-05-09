from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker

Base = declarative_base()


class ApplicationStatus:
    """Job application status constants."""
    GREETED = "GREETED"
    WAITING_ATTACHMENT = "WAITING_ATTACHMENT"
    ATTACHMENT_SENT = "ATTACHMENT_SENT"
    FAILED = "FAILED"
    SKIPPED = "SKIPPED"


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(String(100), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    company = Column(String(200), nullable=False)
    salary = Column(String(100), default="")
    city = Column(String(50), default="")
    url = Column(String(500), default="")
    status = Column(String(20), default=ApplicationStatus.GREETED)
    greeted_at = Column(DateTime, default=datetime.now)
    replied_at = Column(DateTime, nullable=True)
    attachment_sent = Column(Boolean, default=False)
    reply_content = Column(Text, default="")
    notes = Column(Text, default="")
    created_at = Column(DateTime, default=datetime.now)


class Database:
    """SQLite database manager using SQLAlchemy ORM."""

    def __init__(self, db_path: str = "data/applications.db"):
        db_file = Path(db_path)
        db_file.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(
            f"sqlite:///{db_file}", echo=False, connect_args={"check_same_thread": False}
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine)

    def get_session(self):
        return self.Session()

    def add_application(
        self,
        job_id: str,
        title: str,
        company: str,
        salary: str = "",
        city: str = "",
        url: str = "",
        status: str = ApplicationStatus.GREETED,
    ) -> Optional[Application]:
        """Insert a new application record. Returns None if duplicate job_id."""
        session = self.get_session()
        try:
            existing = session.query(Application).filter_by(job_id=job_id).first()
            if existing:
                return existing

            app = Application(
                job_id=job_id,
                title=title,
                company=company,
                salary=salary,
                city=city,
                url=url,
                status=status,
            )
            session.add(app)
            session.commit()
            session.expunge(app)
            return app
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def update_status(self, job_id: str, status: str, **kwargs) -> Optional[Application]:
        """Update application status and extra fields."""
        session = self.get_session()
        try:
            app = session.query(Application).filter_by(job_id=job_id).first()
            if app:
                app.status = status
                for k, v in kwargs.items():
                    setattr(app, k, v)
                session.commit()
            if app:
                session.expunge(app)
            return app
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def get_today_count(self) -> int:
        """Count applications made today."""
        session = self.get_session()
        try:
            today = datetime.now().date()
            return (
                session.query(Application)
                .filter(
                    Application.greeted_at >= str(today),
                    Application.status.in_([
                        ApplicationStatus.GREETED,
                        ApplicationStatus.WAITING_ATTACHMENT,
                        ApplicationStatus.ATTACHMENT_SENT,
                    ]),
                )
                .count()
            )
        finally:
            session.close()

    def get_hourly_count(self) -> int:
        """Count applications in the current hour."""
        session = self.get_session()
        try:
            now = datetime.now()
            hour_start = now.replace(minute=0, second=0, microsecond=0)
            return (
                session.query(Application)
                .filter(
                    Application.greeted_at >= hour_start,
                    Application.status.in_([
                        ApplicationStatus.GREETED,
                        ApplicationStatus.WAITING_ATTACHMENT,
                        ApplicationStatus.ATTACHMENT_SENT,
                    ]),
                )
                .count()
            )
        finally:
            session.close()

    def get_by_status(self, status: str):
        """Get all applications with a given status."""
        session = self.get_session()
        try:
            return session.query(Application).filter_by(status=status).all()
        finally:
            session.close()

    def get_by_job_id(self, job_id: str) -> Optional[Application]:
        """Get application by job_id."""
        session = self.get_session()
        try:
            return session.query(Application).filter_by(job_id=job_id).first()
        finally:
            session.close()

    def get_all_today(self):
        """Get all today's application records."""
        session = self.get_session()
        try:
            today = datetime.now().date()
            return (
                session.query(Application)
                .filter(Application.greeted_at >= str(today))
                .order_by(Application.greeted_at.desc())
                .all()
            )
        finally:
            session.close()
