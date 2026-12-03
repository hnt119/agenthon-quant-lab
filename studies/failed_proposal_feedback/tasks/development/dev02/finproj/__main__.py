import json
import sys
from dataclasses import asdict
from . import realized_gain

def main():
    print(json.dumps(asdict(realized_gain(**json.load(sys.stdin))),allow_nan=False,sort_keys=True))

if __name__ == "__main__":
    main()
