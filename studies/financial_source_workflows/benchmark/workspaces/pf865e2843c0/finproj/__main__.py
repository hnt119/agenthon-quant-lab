import json
import sys
from dataclasses import asdict
from . import expected_shortfall

def main():
    payload = json.load(sys.stdin)
    result = expected_shortfall(**payload)
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == "__main__":
    main()
