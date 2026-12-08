"""Rebuild the public ledger-review demonstrations and check their frozen bytes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/"src"))
from studies.ledger_review.demonstrate import build


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="Fresh output directory")
    args = parser.parse_args(argv)
    try:
        build(args.output)
        expected = json.loads((ROOT/"reports/ledger-review-v1/manifest.json").read_bytes())["files_sha256"]
        observed = {p.name: sha256(p.read_bytes()).hexdigest() for p in args.output.iterdir() if p.is_file()}
        changed = sorted(name for name in set(expected)|set(observed) if expected.get(name) != observed.get(name))
        print(json.dumps(dict(status="matched" if not changed else "different", artifacts=len(observed), different=changed), sort_keys=True))
        return 1 if changed else 0
    except (ValueError, OSError, TypeError) as error:
        print(json.dumps(dict(status="failed", error=str(error))), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
