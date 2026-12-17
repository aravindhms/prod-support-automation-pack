import datetime
import socket
import threading
from collections import namedtuple
from unittest.mock import MagicMock, patch

import requests

from python import (
    api_status_checker,
    connectivity_checker,
    disk_alert,
    disk_space_monitor,
    service_checker,
    ssl_expiry_checker,
    system_monitor,
)
from python.utils import EXIT_CRITICAL, EXIT_ERROR, EXIT_OK, EXIT_WARNING


@patch("python.api_status_checker.requests.get")
def test_api_status_checker_ok_and_500(mock_get, tmp_path):
    cfg = tmp_path / "urls.yaml"
    cfg.write_text(
        "urls:\n  - name: ok\n    url: https://ok.test\n",
        encoding="utf-8",
    )
    ok_resp = MagicMock(status_code=200)
    ok_resp.elapsed = datetime.timedelta(milliseconds=50)
    mock_get.return_value = ok_resp
    assert api_status_checker.check_api_status(str(cfg)) == EXIT_OK

    err_resp = MagicMock(status_code=500)
    err_resp.elapsed = datetime.timedelta(milliseconds=50)
    mock_get.return_value = err_resp
    assert api_status_checker.check_api_status(str(cfg)) == EXIT_CRITICAL

    mock_get.side_effect = requests.Timeout("timed out")
    assert api_status_checker.check_api_status(str(cfg)) == EXIT_CRITICAL


@patch("python.api_status_checker.requests.get")
def test_api_status_checker_latency_warning(mock_get, tmp_path):
    cfg = tmp_path / "urls.yaml"
    cfg.write_text(
        "urls:\n  - name: slow\n    url: https://slow.test\n    max_latency_ms: 100\n",
        encoding="utf-8",
    )
    slow_resp = MagicMock(status_code=200)
    slow_resp.elapsed = datetime.timedelta(milliseconds=250)
    mock_get.return_value = slow_resp
    assert api_status_checker.check_api_status(str(cfg)) == EXIT_WARNING


def test_connectivity_checker_real_socket(tmp_path):
    srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]

    def accept_once():
        try:
            conn, _ = srv.accept()
            conn.close()
        except OSError:
            pass

    t = threading.Thread(target=accept_once, daemon=True)
    t.start()

    cfg = tmp_path / "conn.yaml"
    cfg.write_text(
        f"targets:\n  - name: local\n    host: 127.0.0.1\n    port: {port}\n",
        encoding="utf-8",
    )
    try:
        assert connectivity_checker.check_connectivity(str(cfg), timeout=1.0) == EXIT_OK
    finally:
        srv.close()

    # Now port is closed -> should return EXIT_CRITICAL
    assert connectivity_checker.check_connectivity(str(cfg), timeout=0.5) == EXIT_CRITICAL


@patch("python.ssl_expiry_checker.get_ssl_expiry_date")
def test_ssl_expiry_checker_thresholds(mock_expiry, tmp_path):
    cfg = tmp_path / "ssl.yaml"
    cfg.write_text("domains:\n  - host: example.com\n    port: 443\n", encoding="utf-8")

    now = datetime.datetime.now(datetime.timezone.utc)
    mock_expiry.return_value = now + datetime.timedelta(days=60)
    assert ssl_expiry_checker.check_ssl_domains(str(cfg), warn_days=30, crit_days=7) == EXIT_OK

    mock_expiry.return_value = now + datetime.timedelta(days=15)
    assert ssl_expiry_checker.check_ssl_domains(str(cfg), warn_days=30, crit_days=7) == EXIT_WARNING

    mock_expiry.return_value = now + datetime.timedelta(days=3)
    assert ssl_expiry_checker.check_ssl_domains(str(cfg), warn_days=30, crit_days=7) == EXIT_CRITICAL

    mock_expiry.return_value = now - datetime.timedelta(days=1)
    assert ssl_expiry_checker.check_ssl_domains(str(cfg), warn_days=30, crit_days=7) == EXIT_CRITICAL


@patch("shutil.disk_usage")
def test_disk_monitors(mock_du, tmp_path):
    DiskUsage = namedtuple("DiskUsage", ["total", "used", "free"])
    mock_du.return_value = DiskUsage(100, 90, 10)
    assert disk_alert.check_disk_alert("/", threshold=80) == EXIT_CRITICAL

    mock_du.return_value = DiskUsage(100, 50, 50)
    assert disk_alert.check_disk_alert("/", threshold=80) == EXIT_OK

    cfg = tmp_path / "disk.yaml"
    cfg.write_text("path: /\nthreshold_percent: 80\n", encoding="utf-8")
    mock_du.return_value = DiskUsage(100, 85, 15)
    assert disk_space_monitor.check_disk_space(str(cfg)) == EXIT_CRITICAL


@patch("python.system_monitor.psutil.virtual_memory")
@patch("python.system_monitor.psutil.cpu_percent")
def test_system_monitor(mock_cpu, mock_mem):
    mock_mem.return_value = MagicMock(percent=40.0)
    mock_cpu.return_value = 30.0
    assert system_monitor.check_system_stats({"cpu_threshold": 80, "ram_threshold": 85}) == EXIT_OK

    mock_cpu.return_value = 95.0
    assert system_monitor.check_system_stats({"cpu_threshold": 80, "ram_threshold": 85}) == EXIT_CRITICAL


@patch("python.service_checker.subprocess.run")
def test_service_checker(mock_run):
    mock_run.return_value = MagicMock(returncode=0, stdout="active\n", stderr="")
    assert service_checker.check_services(["nginx"]) == EXIT_OK

    mock_run.return_value = MagicMock(returncode=3, stdout="inactive\n", stderr="")
    assert service_checker.check_services(["nginx"]) == EXIT_CRITICAL

    mock_run.side_effect = FileNotFoundError()
    assert service_checker.check_services(["nginx"]) == EXIT_ERROR
