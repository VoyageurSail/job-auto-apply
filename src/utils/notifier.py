import smtplib
from email.mime.base import MIMEBase
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email import encoders
from pathlib import Path
from typing import Optional

import requests
from loguru import logger


class Notifier:
    """Send notifications via email and/or WeChat webhook."""

    def __init__(self, config: dict):
        notification_cfg = config.get("notification", {})
        self.email_cfg = notification_cfg.get("email", {})
        self.wechat_cfg = notification_cfg.get("wechat_webhook", {})

    def send_email(
        self, subject: str, body: str, attachment: Optional[str] = None
    ) -> bool:
        """Send email notification with optional attachment."""
        if not self.email_cfg.get("enabled"):
            logger.info(f"[邮件] 未启用，跳过: {subject}")
            return False

        try:
            msg = MIMEMultipart()
            msg["Subject"] = subject
            msg["From"] = self.email_cfg["from_addr"]
            msg["To"] = self.email_cfg["to_addr"]
            msg.attach(MIMEText(body, "plain", "utf-8"))

            if attachment and Path(attachment).exists():
                with open(attachment, "rb") as f:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename={Path(attachment).name}",
                    )
                    msg.attach(part)

            with smtplib.SMTP_SSL(
                self.email_cfg["smtp_host"], self.email_cfg["smtp_port"]
            ) as server:
                server.login(self.email_cfg["smtp_user"], self.email_cfg["smtp_pass"])
                server.send_message(msg)

            logger.info(f"[邮件] 发送成功: {subject}")
            return True
        except Exception as e:
            logger.error(f"[邮件] 发送失败: {e}")
            return False

    def send_wechat(self, content: str) -> bool:
        """Send markdown message via WeChat webhook."""
        if not self.wechat_cfg.get("enabled"):
            logger.info("[企业微信] 未启用，跳过")
            return False

        try:
            payload = {
                "msgtype": "markdown",
                "markdown": {"content": content},
            }
            resp = requests.post(
                self.wechat_cfg["url"], json=payload, timeout=10
            )
            resp.raise_for_status()
            logger.info("[企业微信] 发送成功")
            return True
        except Exception as e:
            logger.error(f"[企业微信] 发送失败: {e}")
            return False

    def notify(self, subject: str, body: str, attachment: Optional[str] = None):
        """Send notification through all enabled channels."""
        self.send_email(subject, body, attachment)
        self.send_wechat(f"## {subject}\n\n{body}")
