import json
import sys
from dataclasses import asdict
from . import value_portfolio

def main():
    payload = json.load(sys.stdin)
    result = value_portfolio(**payload)
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == "__main__":
    main()
