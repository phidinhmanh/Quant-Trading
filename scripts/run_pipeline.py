"""Full Pipeline Runner (Extract ➔ Transform ➔ Load ➔ Signal).

Executes the entire ETL+S pipeline end-to-end.
Designed to be run daily via GitHub Actions or local cron.

Usage:
    uv run python scripts/run_pipeline.py
"""

import logging
import subprocess
import sys
from pathlib import Path

# Ensure project src is importable when running as a script
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from vquant.config import VN30_SYMBOLS

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("pipeline")


def run_script(script_name: str, step_name: str) -> bool:
    """Run a python script synchronously and stream its output."""
    script_path = Path(__file__).resolve().parent / script_name

    if not script_path.exists():
        logger.error(f"[{step_name}] Script not found: {script_path}")
        return False

    logger.info(f"\n{'='*60}\n▶ STARTING {step_name.upper()}\n{'='*60}")

    try:
        # Use sys.executable to ensure we use the same Python env
        result = subprocess.run(
            [sys.executable, str(script_path)],
            check=True,
            text=True,
            capture_output=False,  # Let stdout/stderr flow to terminal
        )
        logger.info(f"✔ {step_name.upper()} COMPLETED SUCCESSFULLY\n")
        return True
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ {step_name.upper()} FAILED with exit code {e.returncode}\n")
        return False


def main() -> None:
    logger.info(f"Starting V-Quant Pipeline for {len(VN30_SYMBOLS)} symbols")

    steps = [
        ("01_extract.py", "Extract Layer (Bronze)"),
        ("02_transform.py", "Transform Layer (Silver)"),
        ("03_load.py", "Load Layer (PostgreSQL)"),
        ("04_signal.py", "Signal Generation (Gold)"),
    ]

    for script, name in steps:
        success = run_script(script, name)
        if not success:
            logger.error("Pipeline HALTED due to failure.")
            sys.exit(1)

    logger.info("🎉 FULL PIPELINE COMPLETED SUCCESSFULLY.")


if __name__ == "__main__":
    main()
