"""Reproduce the registered error-injection study from a source checkout."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

if __name__ == "__main__":
    from studies.backtest_errors.run import run

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path, help="A new writable directory")
    parser.add_argument("--check", type=Path, help="Compare every case-table field with the saved CSV")
    args = parser.parse_args()
    run(args.out, args.check)
