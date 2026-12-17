import os
import smtplib
from email.mime.text import MIMEText
from typing import Iterable

import requests

try:
    from python.logger import setup_logger
except ImportError:
    from logger import setup_logger

logger = setup_logger("alert_notifier")


def _post_webhook(
    channel: str,
    webhook_url: str | None,
    payload: dict,
    timeout: int = 5,
) -> bool:
    """Send a JSON payload to a webhook endpoint and return True on 2xx response."""
    if not webhook_url:
        logger.warning("%s Webhook URL not provided. Skipping alert.", channel)
        return False

    try:
        response = requests.post(webhook_url, json=payload, timeout=timeout)
        if response.ok:
            logger.info("%s alert sent successfully.", channel)
            return True
        logger.error(
            "Failed to send %s alert: %s - %s",
            channel,
            response.status_code,
            response.text,
        )
        return False
    except requests.RequestException as exc:
        logger.error("Error sending %s alert: %s", channel, exc)
        return False


def send_slack_message(webhook_url: str | None, message: str, timeout: int = 5) -> bool:
    """Send a message to a Slack channel via Incoming Webhook."""
    return _post_webhook("Slack", webhook_url, {"text": message}, timeout=timeout)


def send_teams_message(webhook_url: str | None, message: str, timeout: int = 5) -> bool:
    """Send a message to Microsoft Teams via Webhook."""
    return _post_webhook("Teams", webhook_url, {"text": message}, timeout=timeout)


def send_email(
    smtp_server: str | None,
    port: int,
    sender: str | None,
    recipients: str | Iterable[str] | None,
    subject: str,
    body: str,
    password: str | None = None,
    use_tls: bool = True,
    use_ssl: bool = False,
    timeout: int = 10,
) -> bool:
    """Send an email alert via SMTP and return True on success."""
    if not recipients:
        logger.warning("Email recipients missing. Skipping email alert.")
        return False

    recipient_list = [recipients] if isinstance(recipients, str) else list(recipients)
    recipient_list = [r.strip() for r in recipient_list if r and r.strip()]

    if not smtp_server or not sender or not recipient_list:
        logger.warning("SMTP config, sender, or recipients missing. Skipping email alert.")
        return False

    msg = MIMEText(body, "plain", "utf-8")
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = ", ".join(recipient_list)

    try:
        smtp_cls = smtplib.SMTP_SSL if use_ssl else smtplib.SMTP
        with smtp_cls(smtp_server, int(port), timeout=timeout) as server:
            server.ehlo()
            if use_tls and not use_ssl:
                server.starttls()
                server.ehlo()
            if password:
                server.login(sender, password)
            server.sendmail(sender, recipient_list, msg.as_string())
        logger.info("Email alert sent successfully.")
        return True
    except Exception as exc:
        logger.error("Error sending email alert: %s", exc)
        return False


def send_alert(title: str, message: str, config: dict | None = None) -> dict[str, bool]:
    """Dispatch an alert to all configured channels (Slack, Teams, Email)."""
    cfg = config or {}
    full_message = f"[{title}]\n{message}" if title else message
    results: dict[str, bool] = {}

    slack_url = cfg.get("slack_webhook_url") or os.getenv("SLACK_WEBHOOK_URL")
    if slack_url:
        results["slack"] = send_slack_message(slack_url, full_message)

    teams_url = cfg.get("teams_webhook_url") or os.getenv("TEAMS_WEBHOOK_URL")
    if teams_url:
        results["teams"] = send_teams_message(teams_url, full_message)

    smtp_server = cfg.get("smtp_server") or os.getenv("SMTP_SERVER")
    smtp_port = int(cfg.get("smtp_port") or os.getenv("SMTP_PORT", "587"))
    smtp_sender = cfg.get("smtp_sender") or os.getenv("SMTP_SENDER")
    smtp_recipients_raw = cfg.get("smtp_recipients") or os.getenv("SMTP_RECIPIENTS")
    smtp_password = cfg.get("smtp_password") or os.getenv("SMTP_PASSWORD")
    use_ssl = str(cfg.get("smtp_use_ssl") or os.getenv("SMTP_USE_SSL", "")).lower() in (
        "1",
        "true",
        "yes",
    )

    if smtp_server and smtp_sender and smtp_recipients_raw:
        recipients = (
            smtp_recipients_raw.split(",")
            if isinstance(smtp_recipients_raw, str)
            else smtp_recipients_raw
        )
        results["email"] = send_email(
            smtp_server=smtp_server,
            port=smtp_port,
            sender=smtp_sender,
            recipients=recipients,
            subject=title or "Prod Support Alert",
            body=message,
            password=smtp_password,
            use_ssl=use_ssl,
        )

    if not results:
        logger.debug("No alert channels configured; skipping external notifications.")

    return results
