import logging
from unittest.mock import MagicMock, patch

import pytest
import requests

from python import alert_notifier, logger, utils


def test_setup_logger_creates_rotating_handler(tmp_path):
    log_path = tmp_path / "nested" / "app.log"
    log = logger.setup_logger("test_rotating_logger", log_file=str(log_path))
    log.info("hello world")
    for h in list(log.handlers):
        h.flush()
        h.close()
        log.removeHandler(h)

    assert log_path.exists()
    assert "hello world" in log_path.read_text(encoding="utf-8")


def test_load_yaml_config_handles_empty_and_missing(tmp_path):
    empty_cfg = tmp_path / "empty.yaml"
    empty_cfg.write_text("", encoding="utf-8")
    assert utils.load_yaml_config(empty_cfg) == {}

    with pytest.raises(FileNotFoundError):
        utils.load_yaml_config(tmp_path / "does_not_exist.yaml")


def test_resolve_path_falls_back_to_repo_root():
    resolved = utils.resolve_path("config/disk_config.yaml")
    assert resolved.exists()


@patch("python.alert_notifier.requests.post")
def test_webhook_accepts_2xx_and_handles_errors(mock_post):
    resp_ok = MagicMock(ok=True, status_code=202, text="accepted")
    mock_post.return_value = resp_ok
    assert alert_notifier.send_teams_message("https://example.test/hook", "hi") is True

    resp_fail = MagicMock(ok=False, status_code=500, text="server error")
    mock_post.return_value = resp_fail
    assert alert_notifier.send_slack_message("https://example.test/hook", "hi") is False

    mock_post.side_effect = requests.ConnectionError("boom")
    assert alert_notifier.send_slack_message("https://example.test/hook", "hi") is False
    assert alert_notifier.send_slack_message(None, "hi") is False


@patch("python.alert_notifier.smtplib.SMTP")
def test_send_email_supports_string_and_list_recipients(mock_smtp):
    server = MagicMock()
    mock_smtp.return_value.__enter__.return_value = server

    ok = alert_notifier.send_email(
        smtp_server="smtp.example.com",
        port=587,
        sender="ops@example.com",
        recipients="oncall@example.com, lead@example.com".split(","),
        subject="Alert",
        body="Body",
        password="secret",
    )
    assert ok is True
    server.starttls.assert_called_once()
    server.login.assert_called_once_with("ops@example.com", "secret")
    server.sendmail.assert_called_once()


@patch("python.alert_notifier.send_slack_message", return_value=True)
def test_send_alert_reads_env_vars(mock_slack, monkeypatch):
    monkeypatch.setenv("SLACK_WEBHOOK_URL", "https://hooks.slack.test/123")
    monkeypatch.setenv("ALERT_NOTIFY", "1")
    results = utils.notify_if_needed("Title", "Message", notify=False)
    assert results == {"slack": True}
    mock_slack.assert_called_once()


def test_resolve_log_level():
    assert logger._resolve_log_level(logging.WARNING) == logging.WARNING
    assert logger._resolve_log_level("debug") == logging.DEBUG
