import argparse
import re
import shlex
import sys
from pathlib import Path

try:
    from python.logger import setup_logger
    from python.utils import EXIT_ERROR, EXIT_OK, REPO_ROOT, load_yaml_config
except ImportError:
    from logger import setup_logger
    from utils import EXIT_ERROR, EXIT_OK, REPO_ROOT, load_yaml_config

logger = setup_logger("cron_generator")


def _slugify(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.lower()).strip("_") or "job"


def build_cron_entries(
    config: dict,
    repo_root: Path = REPO_ROOT,
    python_path: str = sys.executable,
    log_dir: str | None = None,
) -> list[str]:
    """Generate crontab lines from a YAML job definition."""
    lines: list[str] = [
        "### Generated Crontab Entries ###",
        "# Copy and paste these into your crontab (crontab -e)",
        "",
    ]

    for job in config.get("jobs", []):
        name = job.get("name", "Unnamed Job")
        schedule = job.get("schedule", "0 * * * *")
        script = job.get("script")
        args = str(job.get("args", "") or "").strip()

        if not script:
            logger.warning("Skipping job '%s' - No script specified.", name)
            continue

        script_path = Path(script)
        if not script_path.is_absolute():
            script_path = (repo_root / script_path).resolve()

        quoted_script = shlex.quote(str(script_path))
        quoted_python = shlex.quote(python_path)
        quoted_root = shlex.quote(str(repo_root))

        if str(script).endswith(".py"):
            exec_cmd = f"{quoted_python} {quoted_script}"
        elif str(script).endswith(".sh"):
            exec_cmd = f"bash {quoted_script}"
        else:
            exec_cmd = quoted_script

        if args:
            exec_cmd = f"{exec_cmd} {args}"

        full_cmd = f"cd {quoted_root} && {exec_cmd}"
        if log_dir:
            trimmed_dir = log_dir.rstrip("/\\")
            log_file = shlex.quote(f"{trimmed_dir}/{_slugify(name)}.log")
            full_cmd = f"{full_cmd} >> {log_file} 2>&1"

        lines.append(f"# {name}")
        lines.append(f"{schedule} {full_cmd}")
        lines.append("")

    return lines


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Generate crontab entries from YAML config")
    parser.add_argument(
        "--config",
        default="config/cron_jobs.yaml",
        help="Path to cron jobs YAML config (default: config/cron_jobs.yaml)",
    )
    parser.add_argument(
        "--log-dir",
        help="Optional directory to redirect job stdout/stderr logs",
    )
    parser.add_argument(
        "--output",
        help="Optional file path to write generated crontab entries",
    )
    args = parser.parse_args(argv)

    try:
        config = load_yaml_config(args.config)
    except Exception as exc:
        logger.error("Error loading configuration: %s", exc)
        return EXIT_ERROR

    entries = build_cron_entries(config, log_dir=args.log_dir)
    rendered = "\n".join(entries)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(rendered + "\n", encoding="utf-8")
        logger.info("Wrote crontab entries to %s", out_path)
    else:
        print(rendered)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
