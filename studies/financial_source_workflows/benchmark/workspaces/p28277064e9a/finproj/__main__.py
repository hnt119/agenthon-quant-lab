import json
import sys
from dataclasses import asdict
from . import price_option

def main():
    payload = json.load(sys.stdin)
    result = price_option(**payload)
    print(json.dumps(asdict(result), allow_nan=False, sort_keys=True))

if __name__ == "__main__":
    main()
