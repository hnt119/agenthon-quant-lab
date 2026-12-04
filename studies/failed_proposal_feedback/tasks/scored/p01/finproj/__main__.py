import json
import sys
from dataclasses import asdict
from . import settle_fills

def main():
    print(json.dumps(asdict(settle_fills(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
