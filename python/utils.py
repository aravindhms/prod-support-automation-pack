import argparse
import json
import os
from pathlib import Path
from typing import Any

import yaml

try:
    from python.alert_notifier import send_alert
except ImportError:
    from alert_notifier import send_alert

EXIT_OK = 0
EXIT_WARNING = 1
EXIT_CRITICAL = 2
EXIT_ERROR = 3

REPO_ROOT = Path(__file__).resolve().parent.parent


def resolve_path(path_str: str | Path) -> Path:
    """Resolve a path against CWD first, falling back to REPO_ROOT if relative."""
    candidate = Path(path_str)
    if candidate.is_absolute() or candidate.exists():
        return candidate
    repo_candidate = REPO_ROOT / candidate
    if repo_candidate.exists():
        return repo_candidate
    return candidate


def load_yaml_config(config_path: str | Path) -> dict[str, Any]:
    """Load and parse a YAML configuration file safely."""
    resolved = resolve_path(config_path)
    if not resolved.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with resolved.open("r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle)

    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"Configuration root must be a YAML mapping: {resolved}")
    return data


def build_arg_parser(
    description: str,
    default_config: str | None = None,
) -> argparse.ArgumentParser:
    """Create a standard CLI parser with common monitoring options."""
    parser = argparse.ArgumentParser(description=description)
    if default_config is not None:
        parser.add_argument(
            "--config",
            default=default_config,
            help=f"Path to configuration YAML file (default: {default_config})",
        )
    parser.add_argument(
        "--notify",
        action="store_true",
        help="Send alerts via configured Slack/Teams/Email channels on failure",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Emit machine-readable JSON summary to stdout",
    )
    return parser


def notify_if_needed(
    title: str,
    message: str,
    notify: bool = False,
    config: dict[str, Any] | None = None,
) -> dict[str, bool]:
    """Trigger external notifications if requested via CLI or ALERT_NOTIFY env var."""
    env_notify = os.getenv("ALERT_NOTIFY", "").lower() in ("1", "true", "yes")
    if not (notify or env_notify):
        return {}
    return send_alert(title=title, message=message, config=config)


def emit_json(payload: dict[str, Any]) -> None:
    """Print a JSON-formatted report to stdout."""
    print(json.dumps(payload, indent=2, default=str))
