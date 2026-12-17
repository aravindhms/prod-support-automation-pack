import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from python import (
    cron_generator,
    db_health,
    duplicate_finder,
    file_watcher,
    log_error_analyzer,
    log_monitor,
    sql_validator,
    ticket_summary,
)
from python.utils import EXIT_CRITICAL, EXIT_ERROR, EXIT_OK, REPO_ROOT


def test_log_error_analyzer_does_not_create_missing_file(tmp_path):
    missing_log = tmp_path / "nonexistent.log"
    cfg = tmp_path / "log_cfg.yaml"
    cfg.write_text(f"log_file: {missing_log}\nkeywords:\n  - ERROR\n", encoding="utf-8")

    code = log_error_analyzer.analyze_logs(config_path=str(cfg))
    assert code == EXIT_ERROR
    assert not missing_log.exists()


def test_log_error_analyzer_finds_matches(tmp_path):
    log_file = tmp_path / "app.log"
    log_file.write_text("INFO ok\nERROR database down\n", encoding="utf-8")
    assert (
        log_error_analyzer.analyze_logs(
            log_file_override=str(log_file),
            keywords_override=["ERROR"],
        )
        == EXIT_CRITICAL
    )
    assert (
        log_error_analyzer.analyze_logs(
            log_file_override=str(log_file),
            keywords_override=["FATAL"],
        )
        == EXIT_OK
    )


def test_log_monitor_once_and_patterns(tmp_path):
    log_file = tmp_path / "app.log"
    log_file.write_text("INFO started\nORA-12154: TNS could not resolve\n", encoding="utf-8")
    cfg = tmp_path / "patterns.yaml"
    cfg.write_text(
        f"log_file: {log_file}\npatterns:\n  - name: db\n    pattern: 'ORA-|SQLSTATE'\n",
        encoding="utf-8",
    )

    rc = log_monitor.main(["--config", str(cfg), "--from-start", "--once"])
    assert rc == EXIT_CRITICAL


def test_duplicate_finder_groups_duplicates(tmp_path):
    (tmp_path / "a.txt").write_bytes(b"duplicate-content")
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "b.txt").write_bytes(b"duplicate-content")
    (tmp_path / "unique.txt").write_bytes(b"different-size-content")

    groups = duplicate_finder.find_duplicates(tmp_path, algorithm="sha256")
    assert len(groups) == 1
    assert len(groups[0]) == 2


def test_file_watcher_once_with_state_file(tmp_path):
    watch_dir = tmp_path / "incoming"
    watch_dir.mkdir()
    state_file = tmp_path / "state.json"

    (watch_dir / "batch1.csv").write_text("a,b\n", encoding="utf-8")
    rc = file_watcher.watch_directory(watch_dir, once=True, state_file=state_file)
    assert rc == EXIT_OK
    assert state_file.exists()


def test_db_health_ok_and_invalid_query(tmp_path):
    db_file = tmp_path / "test.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE health (id INTEGER);")

    assert db_health.check_db_health(str(db_file)) == EXIT_OK
    assert db_health.check_db_health(str(db_file), query="SELECT * FROM missing_table;") == EXIT_CRITICAL


def test_sql_validator_format():
    formatted = sql_validator.format_sql("select id, name from users where active = 1")
    assert "SELECT" in formatted
    assert "FROM users" in formatted
    assert sql_validator.validate_sql_nonempty("   ") is False


def test_cron_generator_quotes_paths_and_adds_cd():
    cfg = {
        "jobs": [
            {
                "name": "API Check",
                "schedule": "*/5 * * * *",
                "script": "python/api_status_checker.py",
                "args": "--json",
            }
        ]
    }
    lines = cron_generator.build_cron_entries(cfg, log_dir="/var/log/ops")
    joined = "\n".join(lines)
    assert "*/5 * * * * cd " in joined
    assert "api_status_checker.py" in joined
    assert "/var/log/ops/api_check.log" in joined


def test_ticket_summary_generates_markdown(tmp_path):
    log_file = tmp_path / "automation.log"
    log_file.write_text(
        "2026-12-17 - mod - INFO - All good\n"
        "2026-12-17 - mod - ERROR - Timeout connecting to API\n"
        "2026-12-17 - mod - ERROR - Timeout connecting to API\n"
        "2026-12-17 - mod - CRITICAL - Disk 95%\n",
        encoding="utf-8",
    )
    summary = ticket_summary.summarize_log(log_file)
    assert summary["total_incidents"] == 3
    assert summary["by_severity"]["ERROR"] == 2
    assert summary["by_severity"]["CRITICAL"] == 1
    md = ticket_summary.format_summary_markdown(summary)
    assert "Timeout connecting to API" in md


def _find_bash() -> str | None:
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    if git_bash.exists():
        return str(git_bash)
    return shutil.which("bash")


def test_shell_scripts_syntax_with_bash():
    bash = _find_bash()
    if not bash:
        pytest.skip("bash not available on host")

    scripts = [REPO_ROOT / "dashboard.sh", *sorted((REPO_ROOT / "shell").glob("*.sh"))]
    for script in scripts:
        # Ensure LF line endings
        raw = script.read_bytes()
        assert b"\r\n" not in raw, f"{script} contains CRLF line endings"
        res = subprocess.run([bash, "-n", str(script)], capture_output=True, text=True)
        assert res.returncode == 0, f"bash -n failed for {script}: {res.stderr}"


def test_python_cli_scripts_help_direct_invocation():
    cli_scripts = [
        p
        for p in sorted((REPO_ROOT / "python").glob("*.py"))
        if p.name not in {"__init__.py", "logger.py", "utils.py", "alert_notifier.py"}
    ]
    for script in cli_scripts:
        res = subprocess.run(
            [sys.executable, str(script), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        assert res.returncode == 0, f"{script.name} --help failed: {res.stderr}"
