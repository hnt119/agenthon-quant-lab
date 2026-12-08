"""Verify a user-supplied JSON ledger offline; no candidate code is executed."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from studies.ledger_review.checker import review


def read_json(path):
    raw = path.read_bytes()
    def pairs(values):
        result = {}
        for key, value in values:
            if key in result:
                raise ValueError("Duplicate JSON object key: " + key)
            result[key] = value
        return result
    def invalid_constant(value):
        raise ValueError("Nonfinite JSON constant: " + value)
    return json.loads(raw, object_pairs_hook=pairs, parse_constant=invalid_constant), sha256(raw).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", type=Path, required=True)
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--output", type=Path, help="Optional fresh receipt path; refuses overwrite")
    args = parser.parse_args(argv)
    try:
        contract, contract_hash = read_json(args.contract)
        ledger, ledger_hash = read_json(args.ledger)
        result = review(contract, ledger)
        result["source_files"] = dict(contract_sha256=contract_hash, ledger_sha256=ledger_hash,
                                     entry_point_sha256=sha256(Path(__file__).read_bytes()).hexdigest())
        text = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
        if args.output:
            with args.output.open("x") as stream:
                stream.write(text)
        else:
            print(text, end="")
        return 0 if result["verdict"] == "passed" else 1
    except (ValueError, TypeError, KeyError, OSError, ArithmeticError) as error:
        print(json.dumps(dict(verdict="invalid_input", error=str(error), financial_conclusion=dict(status="abstained", leaders=None, reason="Input or output request could not be checked"))), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
